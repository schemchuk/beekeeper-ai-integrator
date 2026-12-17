"""A new YouTube title and description of a released Short (T41, the producer's T25).

The producer orders the change with a brief (an aim, never words); the rest happens here:

1. `beekeeper repack <episode> --brief ... --reason ...` only writes a request to
   `work/edits/` (local, ignored).
2. The factory's worker (a clock handler) runs the `repack` brain job: a new German title and
   description in his manner, checked in code (one line <= 100, <= 5,000 bytes with the AI
   label, hashtags from `growth.yaml`, no мат).
3. He sees old and new in the factory chat and taps approve or reject.
4. On approval the factory publishes the postpilot release `edit/<episode>-<n>` (contract
   "Edit a published YouTube video"); postpilot changes the Short on YouTube.

`--undo N` (the producer's undo) releases what edit N replaced, kept with it, without a job
and without a tap: these are words he already approved. The cover stays as it is. The GitHub
releases are the record of every edit.
"""

from __future__ import annotations

import json
import logging
import re
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path

import yaml
from brain.extract import swears

from beekeeper import growth

from .ask import check, rows
from .brain import Brain, BrainAuthError, BrainError, Job
from .handoff import AI_LABEL, REPO, Run, run_gh
from .slots import SLOTS_FILE, State, load_slots

log = logging.getLogger("beekeeper.factory.repack")

EDITS = Path("work/edits")
OUT = Path("out")
EPISODES = Path("episodes")
JOB = Job("repack", timeout=10 * 60, voice=True)
TRIES = 3
MAX_BRIEF = 300
MAX_TITLE = 100
MAX_DESCRIPTION_BYTES = 5000  # YouTube, with the AI label postpilot adds
ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SENTENCE_END = re.compile(r"""[.!?…]+["'”’»“‘)\]]*(?=\s|$)""")
HASHTAG = re.compile(r"(?<!\w)#\w+")
PREFIX = "e"  # button data: e:ok:<key>, e:no:<key>

Send = Callable[..., list[int]]


class RepackError(RuntimeError):
    """The edit cannot be asked for, written or released safely."""


@dataclass
class Edit:
    episode: str
    n: int
    reason: str
    brief: str = ""
    undoes: int = 0
    state: str = "asked"  # asked, pending, approved, released, rejected, failed
    title: str = ""
    description: str = ""
    old_title: str = ""
    old_description: str = ""
    message_id: int | None = None
    tag: str = ""
    problem: str = ""

    @property
    def key(self) -> str:
        return f"{self.episode}-{self.n}"

    @property
    def release_tag(self) -> str:
        return f"edit/{self.key}"


def default_title(post: str) -> str:
    """The title postpilot gave the Short: the post's first line, else its first sentence."""
    text = post.strip()
    line = text.splitlines()[0].strip() if text else ""
    if len(line) > MAX_TITLE:
        end = SENTENCE_END.search(text)
        line = text[: end.end()] if end else text
    return line if len(line) <= MAX_TITLE else ""


# --- the request files ------------------------------------------------------------------


def _path(root: Path, key: str) -> Path:
    return root / EDITS / f"{key}.yaml"


def load(path: Path) -> Edit:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    known = {f.name for f in fields(Edit)}
    return Edit(**{k: v for k, v in data.items() if k in known})


def save(root: Path, edit: Edit) -> Path:
    path = _path(root, edit.key)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(yaml.safe_dump(asdict(edit), allow_unicode=True, sort_keys=False), "utf-8")
    temp.replace(path)
    return path


def all_edits(root: Path) -> list[Edit]:
    found = [load(p) for p in sorted((root / EDITS).glob("*.yaml"))]
    return sorted(found, key=lambda e: (e.episode, e.n))


def _post(root: Path, episode: str) -> str:
    path = root / OUT / episode / "post_de.txt"
    if not path.is_file():
        raise RepackError(f"{episode}: no out/{episode}/post_de.txt, never built")
    return path.read_text(encoding="utf-8").strip()


def _released(root: Path, episode: str) -> None:
    slots = load_slots(root / SLOTS_FILE)
    if not any(s.episode == episode and s.state == State.RELEASED for s in slots.items):
        raise RepackError(f"{episode}: not released yet; only a released Short is edited")


def current(root: Path, episode: str) -> tuple[str, str]:
    """(title, description) on YouTube now: the newest released edit, else the built post
    and the title postpilot made of it."""
    released = [e for e in all_edits(root) if e.episode == episode and e.state == "released"]
    if released:
        return released[-1].title, released[-1].description
    post = _post(root, episode)
    return default_title(post) or episode, post


def ask(root: Path, episode: str, *, brief: str, reason: str) -> Edit:
    """Write the request; the worker does the rest. Returns the edit with its future tag."""
    brief = " ".join(brief.split())
    if not brief:
        raise RepackError("a brief is needed: what the new title and description aim at")
    if len(brief) > MAX_BRIEF:
        raise RepackError(f"the brief is {len(brief)} characters, at most {MAX_BRIEF}")
    return _new(root, episode, reason, brief=brief)


def undo(root: Path, episode: str, n: int, *, reason: str) -> Edit:
    """Ask to put back what released edit `n` replaced (the producer's undo)."""
    return _new(root, episode, reason, undoes=n)


def _new(root: Path, episode: str, reason: str, *, brief: str = "", undoes: int = 0) -> Edit:
    _post(root, episode)
    _released(root, episode)
    if not reason.strip():
        raise RepackError("a reason is needed: the numbers the change rests on")
    mine = [e for e in all_edits(root) if e.episode == episode]
    if any(e.state in ("asked", "pending", "approved") for e in mine):
        raise RepackError(f"{episode}: an edit is still open; wait for it first")
    if undoes and not any(e.n == undoes and e.state == "released" for e in mine):
        raise RepackError(f"{episode}-{undoes}: no such released edit to undo")
    n = max((e.n for e in mine), default=0) + 1
    edit = Edit(episode, n, " ".join(reason.split()), brief=brief, undoes=undoes)
    if not (ID_RE.fullmatch(edit.key) and len(edit.key) <= 80):
        raise RepackError(f"{edit.key}: not a valid postpilot release id")
    save(root, edit)
    return edit


# --- the job ----------------------------------------------------------------------------


def problems(title: str, description: str, hashtags: tuple[int, int]) -> list[str]:
    """Everything wrong with a new title and description, counted in code."""
    found = []
    if not title.strip() or "\n" in title.strip() or "\0" in title:
        found.append("title: one line of text")
    elif len(title.strip()) > MAX_TITLE:
        found.append(f"title: {len(title.strip())} characters, at most {MAX_TITLE}")
    if not description.strip() or "\0" in description:
        found.append("description: some text, no NUL")
    size = len((description.strip() + AI_LABEL).encode("utf-8"))
    if size > MAX_DESCRIPTION_BYTES:
        found.append(f"description: {size} bytes with the AI label, at most 5000")
    for where, text in (("title", title), ("description", description)):
        if swears(text):
            found.append(f"{where}: мат, never")
    lo, hi = hashtags
    count = len(HASHTAG.findall(description))
    if not lo <= count <= hi:
        found.append(f"description has {count} hashtags, want {lo}-{hi} (growth.yaml)")
    return found


def write(brain: Brain, root: Path, edit: Edit) -> Edit:
    """Run the `repack` job for an asked edit (up to three tries); it becomes pending."""
    levers = growth.load(root)
    old_title, old_description = current(root, edit.episode)
    episode = root / EPISODES / edit.episode / "episode.yaml"
    script = episode.read_text(encoding="utf-8") if episode.is_file() else "(not on disk)"
    lo, hi = levers.hashtags
    task = "\n\n---\n\n".join(
        [
            f"The released episode:\n{script}",
            f"On YouTube now:\ntitle: {old_title}\ndescription:\n{old_description}",
            f"Hashtags at the end of the description: {lo}-{hi}.",
            f"What the new title and description aim at (the producer's brief):\n{edit.brief}",
        ]
    )
    said: list[str] = []
    for _ in range(TRIES):
        prompt = task
        if said:
            listed = "\n".join(f"- {p}" for p in said)
            prompt += f"\n\nThe previous answer was rejected. Fix these and answer again:\n{listed}"
        try:
            answer = brain.ask(JOB, prompt)
        except BrainAuthError:
            raise
        except BrainError as e:
            said = [str(e)]
            continue
        said = problems(str(answer["title"]), str(answer["description"]), levers.hashtags)
        if not said:
            edit.title = str(answer["title"]).strip()
            edit.description = str(answer["description"]).strip()
            edit.old_title, edit.old_description = old_title, old_description
            edit.state = "pending"
            save(root, edit)
            return edit
    raise RepackError("; ".join(said)[:300])


# --- the release ------------------------------------------------------------------------


def publish(edit: Edit, *, now: datetime, run: Run = run_gh) -> str:
    """Create the `edit/<episode>-<n>` release; an existing tag counts as done."""
    tag = edit.release_tag
    if run(["release", "view", tag, "--repo", REPO], None).returncode == 0:
        return tag
    manifest = {
        "v": 2,
        "kind": "edit",
        "id": edit.key,
        "release_at": now.astimezone(UTC).replace(microsecond=0).isoformat(),
        "ai": True,
        "target": f"reel/{edit.episode}",
    }
    files = {
        "manifest.json": json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
        "title.txt": edit.title,
        "description.txt": edit.description,
    }
    what = f"undo of edit {edit.undoes}" if edit.undoes else f"brief: {edit.brief}"
    with tempfile.TemporaryDirectory(prefix="beekeeper-edit-") as temp_name:
        assets = Path(temp_name)
        for name, text in files.items():
            (assets / name).write_text(text, encoding="utf-8")
        done = run(
            [
                "release", "create", tag, *(str(assets / name) for name in files),
                "--repo", REPO, "--title", f"Edit {edit.key}",
                "--notes", f"New YouTube title and description for reel/{edit.episode} "
                f"({what}). Why: {edit.reason}",
            ],
            None,
        )  # fmt: skip
    if done.returncode != 0:
        raise RepackError(f"GitHub release creation failed (gh exit {done.returncode})")
    return tag


# --- the worker -------------------------------------------------------------------------


class Repack:
    """A clock handler and the edit buttons in his chat."""

    def __init__(
        self,
        brain: Brain,
        send: Send,
        root: Path = Path("."),
        run: Run = run_gh,
    ) -> None:
        self.brain, self.send, self.root, self.run = brain, send, root, run

    def _preview(self, edit: Edit) -> None:
        text = (
            f"✏️ Продюсер хоче оновити назву й опис {edit.episode} на YouTube.\n"
            f"Чому: {edit.reason}\nБриф: {edit.brief}\n\n"
            f"Було:\n{edit.old_title}\n{edit.old_description}\n\n"
            f"Стане:\n{edit.title}\n{edit.description}"
        )
        answers = [
            ("✅ Погодити", f"{PREFIX}:ok:{edit.key}"),
            ("↩️ Відхилити", f"{PREFIX}:no:{edit.key}"),
        ]
        text = f"{text[:3900]}\n\nОновлюємо назву й опис {edit.episode}?"
        check(text, answers)
        edit.message_id = self.send(text, rows(answers))[-1]
        save(self.root, edit)

    def _release(self, edit: Edit, now: datetime) -> None:
        try:
            edit.tag = publish(edit, now=now, run=self.run)
        except (OSError, RepackError) as e:
            edit.state, edit.problem = "failed", str(e)
            save(self.root, edit)
            self.send(f"⚠️ {edit.key}: правку не випущено ({e}).")
            return
        edit.state = "released"
        save(self.root, edit)
        self.send(f"🚀 {edit.key}: правку передано у postpilot.")

    def tick(self, now: datetime) -> None:
        """Advance every open edit by one step; a failure stays with that edit."""
        for edit in all_edits(self.root):
            if edit.state == "asked" and edit.undoes:
                undone = load(_path(self.root, f"{edit.episode}-{edit.undoes}"))
                edit.title, edit.description = undone.old_title, undone.old_description
                edit.old_title, edit.old_description = current(self.root, edit.episode)
                self._release(edit, now)
            elif edit.state == "asked":
                try:
                    write(self.brain, self.root, edit)
                except BrainAuthError:
                    raise
                except (BrainError, RepackError, OSError, KeyError) as e:
                    edit.state, edit.problem = "failed", str(e)[:300]
                    save(self.root, edit)
                    self.send(f"⚠️ {edit.key}: нову назву не написано ({edit.problem}).")
                    continue
                self._preview(edit)
            elif edit.state == "pending" and not edit.message_id:
                self._preview(edit)
            elif edit.state == "approved":
                self._release(edit, now)

    def press(self, data: str, message_id: int | None, now: datetime) -> str:
        """His tap on an edit preview; the answer for the button."""
        _, action, key = (data.split(":", 2) + ["", ""])[:3]
        path = _path(self.root, key)
        edit = load(path) if action in ("ok", "no") and path.is_file() else None
        if edit is None or edit.state != "pending" or edit.message_id != message_id:
            return "Ця кнопка вже не активна."
        if action == "ok":
            edit.state = "approved"
            save(self.root, edit)
            self._release(edit, now)
            return "Правку погоджено."
        edit.state = "rejected"
        save(self.root, edit)
        self.send(f"↩️ {edit.key}: відхилено, на YouTube без змін.")
        return "Правку відхилено."
