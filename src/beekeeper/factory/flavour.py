"""Flavoured lines: his words and the folk library in heroes' lines (brain T17).

A flavoured line is a saying, a turn, a joke or лайка; a plain line is not. Each flavoured
line of a script names its one source in `flavour`: `his` (built on his own words from his
brain) or `folk:<id>` (one item of the brain's folk library, `folk/<kind>/<id>.md` in the
data clone, read-only like his words in `speech`). The rules, settled with him 2026-11-29:

- shares on flavoured lines only, numbers in `factory/flavour.yaml`: his hero (Pylyp)
  60% his / 40% library, other heroes 30% his / 70% library; a share may miss its target
  by `slack` lines, because a script has only a handful of flavoured lines;
- never мат: no `rude: mat` item, and no obscene root in any Ukrainian text;
- at most `edge_max` items of лайка on the edge of a foul (`rude: edge`) per episode;
- `rights: quoted` items (Глазовий; Вишня until 2027-01-01) are samples of manner only:
  never marked as a source and never in the script verbatim.

`check` runs after every generated script and every edit (`script.problems`); a broken rule
sends the script back to the brain like any other problem.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from beekeeper.episode import Episode

from .speech import data_path

CONFIG = Path("factory/flavour.yaml")
KINDS = ("word", "saying", "humour")
HIS = "his"
FOLK = "folk:"
WINDOW = 6  # words: a longer quoted item is caught by any 6 words of it in a row
SHORTEST = 3  # words: shorter quoted items are common turns, not a quote

# Obscene roots at a word start, the same as the brain's swear guard (`brain.extract`).
# Folk words on the edge of a foul (срака, всрався, курва …) are not мат and do not match.
MAT = re.compile(
    r"\b(?:за|на|по|від|ви|роз|при|до|об|пере|з|с|у|недо|ні|ни|ох|а)?"
    r"(?:хуй|хуя|хує|хуї|хуе|хер[аоу]?\b|пизд|пізд|бля(?:\b|д|т)|муда[кч]|залуп|"
    r"[єеїё]ба|[єеїё]бу|[єеїё]бл|йоба|дроч|підор|пидор|гандон|fuck|shit|bitch|cunt)",
    re.IGNORECASE,
)
WORD = re.compile(r"[\w'’ʼ]+")


@dataclass(frozen=True)
class Item:
    id: str
    kind: str
    text: str
    rude: str  # none / edge / mat
    rights: str  # public-domain / quoted


@dataclass(frozen=True)
class Rules:
    hero: str = "pylyp"
    hero_his: float = 0.6
    others_his: float = 0.3
    slack: int = 1
    edge_max: int = 2


def load_rules(path: Path = CONFIG) -> Rules:
    """The numbers from `factory/flavour.yaml`; the settled defaults if the file is missing."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return Rules()
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping")
    known = Rules.__dataclass_fields__
    unknown = sorted(set(data) - set(known))
    if unknown:
        raise ValueError(f"{path}: unknown keys {unknown}")
    rules = Rules(**data)
    if not (0 <= rules.hero_his <= 1 and 0 <= rules.others_his <= 1):
        raise ValueError(f"{path}: shares must be between 0 and 1")
    return rules


def _item(path: Path) -> Item | None:
    try:
        _, head, _ = path.read_text(encoding="utf-8").split("---", 2)
        meta = yaml.safe_load(head)
    except (OSError, ValueError, yaml.YAMLError):
        return None
    if not isinstance(meta, dict) or not isinstance(meta.get("text"), str):
        return None
    return Item(
        id=str(meta.get("id", path.stem)),
        kind=str(meta.get("kind", path.parent.name)),
        text=meta["text"].strip(),
        rude=str(meta.get("rude", "none")),
        rights=str(meta.get("rights", "public-domain")),
    )


def load_folk(data: Path | None = None) -> dict[str, Item] | None:
    """The folk library of the brain's data clone by id; None if it is not on this machine."""
    root = (data if data is not None else data_path()) / "folk"
    if not root.is_dir():
        return None
    items = {}
    for kind in KINDS:
        for path in sorted((root / kind).glob("*.md")):
            item = _item(path)
            if item is not None:
                items[item.id] = item
    return items


def folk_block(data: Path | None = None) -> str:
    """The folk library as a block for the prompt: free items with ids, quoted as manner."""
    items = load_folk(data)
    if not items:
        return "(the folk library is not on this machine; flavour lines with his words only)"
    free, manner = [], []
    for item in items.values():
        text = item.text.replace("\n", " / ")
        if item.rude == "mat":
            continue  # never in a script, so never in the prompt
        if item.rights == "quoted":
            manner.append(f"- «{text}»")
        else:
            free.append(f"- {item.id} | {item.kind} | {item.rude} | {text}")
    return "\n".join(
        [
            "Folk library from his brain (`folk/`). Free items, one per line as "
            "`id | kind | rude | text`; mark a line built on one of them `flavour: folk:<id>`:",
            *free,
            "",
            "Samples of manner only (rights: quoted). Learn the manner, never use the words, "
            "never mark them:",
            *manner,
        ]
    )


def _words(text: str) -> list[str]:
    return [w.replace("’", "'").replace("ʼ", "'") for w in WORD.findall(text.lower())]


def _contains(hay: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return any(hay[i : i + n] == needle for i in range(len(hay) - n + 1))


def _verbatim(text: str, item: Item) -> bool:
    words = _words(item.text)
    if len(words) < SHORTEST:
        return False
    hay = _words(text)
    if len(words) <= WINDOW:
        return _contains(hay, words)
    return any(_contains(hay, words[i : i + WINDOW]) for i in range(len(words) - WINDOW + 1))


def _ua_texts(episode: Episode) -> list[tuple[str, str]]:
    """(where, text) of every Ukrainian text of the episode."""
    out = [("title.ua", episode.title.get("ua", ""))]
    for n, line in enumerate(episode.lines, 1):
        if line.text.get("ua"):
            out.append((f"lines[{n}].ua", line.text["ua"]))
        for shown in line.onscreen.get("ua", []):
            out.append((f"lines[{n}].onscreen.ua", shown))
    if episode.end_card.get("ua"):
        out.append(("end_card.ua", episode.end_card["ua"]))
    if episode.cover:
        out.append(("cover.monitor.ua", episode.cover.monitor.get("ua", "")))
    if episode.post:
        for part, texts in episode.post.parts.items():
            out.append((f"post.{part}.ua", texts.get("ua", "")))
    return out


def _target(share: float, n: int) -> int:
    return int(share * n + 0.5)  # half up, not Python's banker's rounding


def check(
    episode: Episode,
    folk: dict[str, Item] | None,
    rules: Rules = Rules(),
    require: bool = False,
) -> list[str]:
    """Every broken flavour rule; `require` (a new script) also needs both marks present."""
    found: list[str] = []
    counts = {"hero": [0, 0], "others": [0, 0]}  # [his, flavoured]
    marks = set()
    edge = 0
    for n, line in enumerate(episode.lines, 1):
        mark = line.flavour
        if mark is None:
            continue
        where = f"lines[{n}].flavour"
        group = counts["hero" if line.who == rules.hero else "others"]
        group[1] += 1
        if mark == HIS:
            group[0] += 1
            marks.add(HIS)
            continue
        marks.add(FOLK)
        key = mark[len(FOLK) :]
        if folk is None:
            found.append(f"{where}: {mark}, but the folk library is not on this machine")
            continue
        item = folk.get(key)
        if item is None:
            found.append(f"{where}: {mark} is not in the folk library")
        elif item.rude == "mat":
            found.append(f"{where}: {mark} is мат (rude: mat), never in a script")
        elif item.rights == "quoted":
            found.append(f"{where}: {mark} is rights: quoted, a sample of manner only")
        elif item.rude == "edge":
            edge += 1
    if edge > rules.edge_max:
        found.append(f"flavour: {edge} lines of edge лайка, at most {rules.edge_max}")
    if require:
        if HIS not in marks:
            found.append("flavour: no line marked 'his'; build his hero on his words")
        if FOLK not in marks:
            found.append("flavour: no line marked 'folk:<id>'; take sayings from the library")
    for name, share, label in (
        ("hero", rules.hero_his, f"{rules.hero} (his hero)"),
        ("others", rules.others_his, "the other heroes"),
    ):
        his, total = counts[name]
        if not total:
            continue
        want = _target(share, total)
        if abs(his - want) > rules.slack:
            found.append(
                f"flavour: {label} have {his} of {total} flavoured lines from his words, "
                f"want {want} ({share:.0%} his, {1 - share:.0%} library, ±{rules.slack})"
            )
    for where, text in _ua_texts(episode):
        if MAT.search(text):
            found.append(f"{where}: мат, never in a script")
        for item in (folk or {}).values():
            if item.rights == "quoted" and _verbatim(text, item):
                found.append(f"{where}: verbatim from a rights: quoted item {item.id}")
    return found


def summary(episode: Episode, rules: Rules = Rules()) -> str:
    """One line for a person: how the flavoured lines are shared."""
    hero = [ln for ln in episode.lines if ln.flavour and ln.who == rules.hero]
    others = [ln for ln in episode.lines if ln.flavour and ln.who != rules.hero]

    def his(lines: list) -> int:
        return sum(1 for ln in lines if ln.flavour == HIS)

    return (
        f"{rules.hero}: {his(hero)} his / {len(hero) - his(hero)} folk; "
        f"others: {his(others)} his / {len(others) - his(others)} folk"
    )
