"""The drawn build of one language (spec F8, ADR 013; T53).

`beekeeper build` in the `drawn` style runs, after the shared voices and timing:

1. `beekeeper beats` and `beekeeper screens`: `script-<lang>.json`, `places-<lang>.yaml`;
2. `director direct --places --moves --sounds --avoid` -> `plan-<lang>.json`. The director
   hears only the movements assembly plays and the heroes have, only our sound ids, and is
   kept off every size, angle, camera move and transition assembly does not render;
3. `beekeeper assets` -> `assets-<lang>.yaml`, then `assembly check`;
4. `assembly render` -> `reel_<lang>.mp4` and its render record `reel_<lang>.mp4.render.json`
   (the plan id the stats read, T56);
5. a reel over the output contract's size (assembly encodes at a fixed CRF 18, and the drawn
   look weighs more than the classic) is encoded again at `SHRINK_CRF`, its sound copied;
   the render record keeps the plan id and the hash of assembly's own file;
6. the cover `cover_<lang>.png`: the reel's frame 0.

The director's answer takes minutes and the render is slow, so each is skipped when nothing
it reads changed: a fingerprint sits beside the plan and the reel (`.hash`), as in the classic
render. Any failure raises `DrawnError`; the build then renders that language classic and
leaves a message for him (`render.FALLBACK_FILE`), which the factory sends to the chat.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from beekeeper import assets, beats, drawn_rig, hedgehog, screens, sfx
from beekeeper.check import MAX_BYTES
from beekeeper.episode import Episode
from beekeeper.render import cover_path, reel_path

DIRECTOR = Path(os.environ.get("DIRECTOR_ROOT", Path.home() / ".local/share/director"))
RECORD_SUFFIX = ".render.json"
SHRINK_CRF = "23"  # about half the bytes of CRF 18, no change one sees on a phone
DRAWN_MARK = "drawn:"  # a drawn reel's fingerprint, never equal to a classic one

Run = Callable[[list[str]], subprocess.CompletedProcess]


class DrawnError(Exception):
    pass


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    sys.stdout.flush()
    return subprocess.run(cmd, capture_output=True, text=True)


def _tail(done: subprocess.CompletedProcess) -> str:
    lines = ((done.stderr or "") + (done.stdout or "")).strip().splitlines()
    return lines[-1][:300] if lines else f"exit {done.returncode}"


def record_path(reel: Path) -> Path:
    return reel.with_name(reel.name + RECORD_SUFFIX)


def _head(clone: Path) -> str:
    """The clone's commit, so a new director or assembly redoes the work."""
    done = subprocess.run(
        ["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True
    )
    return done.stdout.strip() if done.returncode == 0 else "unknown"


def _digest(parts: list[tuple[str, bytes]]) -> str:
    h = hashlib.sha256()
    for name, data in parts:
        h.update(name.encode() + b"\0" + data + b"\0")
    return h.hexdigest()


def _bytes(path: Path) -> bytes:
    return path.read_bytes() if path.is_file() else b"<missing>"


def _fresh(out: Path, digest: str) -> bool:
    stamp = out.with_name(out.name + ".hash")
    return out.is_file() and stamp.is_file() and stamp.read_text().strip() == digest


def _stamp(out: Path, digest: str | None) -> None:
    stamp = out.with_name(out.name + ".hash")
    if digest is None:
        stamp.unlink(missing_ok=True)
    else:
        stamp.write_text(digest + "\n")


# assembly's capability list -> the director's shot field (`--avoid field:values`)
AVOID_FIELDS = {"sizes": "size", "angles": "angle", "moves": "move", "transitions": "transition"}


def capabilities(assembly: Path = assets.ASSEMBLY, run: Run = _run) -> dict[str, list[str]]:
    """What assembly's adapter renders (`assembly capabilities --json`)."""
    done = run(
        ["uv", "run", "-q", "--project", str(assembly), "assembly", "capabilities", "--json"]
    )
    if done.returncode != 0:
        raise DrawnError(f"assembly capabilities: {_tail(done)}")
    return json.loads(done.stdout)


def director_avoid(caps: dict[str, list[str]], director: Path = DIRECTOR) -> list[str]:
    """`field:values` for each value of the director's shot plan assembly cannot render."""
    schema = json.loads((director / "schema/shotplan.v1.json").read_text(encoding="utf-8"))
    shot = schema["$defs"]["shot"]["properties"]
    avoid = []
    for key, field in AVOID_FIELDS.items():
        left = [v for v in shot[field]["enum"] if v not in set(caps.get(key, []))]
        if left:
            avoid.append(f"{field}:{','.join(left)}")
    return avoid


def director_moves(plays: set[str], root: Path = assets.ROOT) -> list[str]:
    """The movements a drawn hero has and assembly plays: all the director may ask for."""
    rig = drawn_rig.load(root)
    has: set[str] = set()
    for hero in rig["heroes"]:
        has |= set(drawn_rig.asset_hero(rig, hero)["moves"])
    moves = has & plays
    moves |= {assets.SWAP[m] for m in moves if m in assets.SWAP}  # a walk asked of the bee
    return sorted(moves)


def direct(
    ep_dir: Path,
    lang: str,
    moves: list[str],
    director: Path = DIRECTOR,
    run: Run = _run,
    avoid: list[str] = (),
) -> tuple[Path, bool]:
    """`plan-<lang>.json` from the script; returns the path and whether the director ran."""
    script = ep_dir / f"script-{lang}.json"
    places = ep_dir / f"places-{lang}.yaml"
    plan = ep_dir / f"plan-{lang}.json"
    sounds = sorted(sfx.LIBRARY)
    digest = _digest(
        [
            ("script", _bytes(script)),
            ("places", _bytes(places)),
            ("moves", ",".join(moves).encode()),
            ("sounds", ",".join(sounds).encode()),
            ("avoid", " ".join(avoid).encode()),
            ("director", _head(director).encode()),
        ]
    )
    if _fresh(plan, digest):
        return plan, False
    _stamp(plan, None)
    plan.unlink(missing_ok=True)
    cmd = ["uv", "run", "--project", str(director), "--quiet", "director", "direct"]
    cmd += [str(script.resolve()), "--places", str(places.resolve())]
    cmd += ["--moves", ",".join(moves), "--sounds", ",".join(sounds)]
    for item in avoid:
        cmd += ["--avoid", item]
    cmd += ["--out", str(plan.resolve())]
    done = run(cmd)
    if done.returncode != 0 or not plan.is_file():
        raise DrawnError(f"director direct ({lang}): {_tail(done)}")
    _stamp(plan, digest)
    return plan, True


def _files(node: Any, ep_dir: Path) -> set[str]:
    """Every string in the assets document naming a file in the episode folder."""
    found: set[str] = set()
    if isinstance(node, dict):
        for value in node.values():
            found |= _files(value, ep_dir)
    elif isinstance(node, list):
        for item in node:
            found |= _files(item, ep_dir)
    elif isinstance(node, str) and "/" in node and (ep_dir / node).is_file():
        found.add(node)
    return found


def render_fingerprint(ep_dir: Path, lang: str, assembly: Path) -> str:
    plan = ep_dir / f"plan-{lang}.json"
    doc = ep_dir / f"assets-{lang}.yaml"
    parts = [("plan", _bytes(plan)), ("assets", _bytes(doc))]
    data = yaml.safe_load(doc.read_text(encoding="utf-8")) if doc.is_file() else {}
    for name in sorted(_files(data, ep_dir)):
        parts.append((f"file:{name}", (ep_dir / name).read_bytes()))
    parts.append(("assembly", _head(assembly).encode()))
    parts.append(("shrink", f"{SHRINK_CRF}:{MAX_BYTES}".encode()))  # our steps after assembly
    return DRAWN_MARK + _digest(parts)


def render(
    ep_dir: Path, lang: str, assembly: Path = assets.ASSEMBLY, force: bool = False, run: Run = _run
) -> tuple[Path, bool]:
    """`assembly check` and `assembly render` -> `reel_<lang>.mp4` with its record."""
    plan = ep_dir / f"plan-{lang}.json"
    doc = ep_dir / f"assets-{lang}.yaml"
    reel = reel_path(ep_dir, lang)
    digest = render_fingerprint(ep_dir, lang, assembly)
    if not force and _fresh(reel, digest) and record_path(reel).is_file():
        return reel, False
    _stamp(reel, None)
    base = ["uv", "run", "-q", "--project", str(assembly), "assembly"]
    done = run([*base, "check", str(plan.resolve()), str(doc.resolve())])
    if done.returncode != 0:
        raise DrawnError(f"assembly check ({lang}): {_tail(done)}")
    reel.unlink(missing_ok=True)
    record_path(reel).unlink(missing_ok=True)
    done = run(
        [*base, "render", str(plan.resolve()), str(doc.resolve()), "-o", str(reel.resolve())]
    )
    if done.returncode != 0 or not reel.is_file():
        raise DrawnError(f"assembly render ({lang}): {_tail(done)}")
    shrink(reel, run)
    _stamp(reel, digest)
    return reel, True


def shrink(reel: Path, run: Run = _run) -> bool:
    """Encode the video again when the reel is over the output contract's size."""
    if reel.stat().st_size < MAX_BYTES:
        return False
    smaller = reel.with_name(reel.stem + ".shrink.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(reel), "-c:v", "libx264", "-crf", SHRINK_CRF]
    cmd += ["-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(smaller)]
    done = run(cmd)
    if done.returncode != 0 or not smaller.is_file():
        smaller.unlink(missing_ok=True)
        raise DrawnError(f"shrink {reel.name}: {_tail(done)}")
    smaller.replace(reel)
    return True


def cover(ep_dir: Path, lang: str, run: Run = _run) -> Path:
    """The cover still: the drawn reel's frame 0 (its hook shot), 1080x1920."""
    reel, out = reel_path(ep_dir, lang), cover_path(ep_dir, lang)
    _stamp(out, None)  # not the classic cover's fingerprint any more
    done = run(["ffmpeg", "-y", "-v", "error", "-i", str(reel), "-frames:v", "1", str(out)])
    if done.returncode != 0 or not out.is_file():
        raise DrawnError(f"cover ({lang}): frame 0 of {reel.name}: {_tail(done)}")
    return out


def build(
    ep: Episode,
    ep_dir: Path,
    lang: str,
    assembly: Path = assets.ASSEMBLY,
    director: Path = DIRECTOR,
    force: bool = False,
    run: Run = _run,
) -> list[str]:
    """One language in the drawn look; returns what was done, one line each."""
    try:
        done = [f"script {beats.write(ep, ep_dir, lang).name}"]
        screens.write(ep, ep_dir, lang)
        caps = capabilities(assembly, run)
        plays = set(caps["movements"])
        avoid = director_avoid(caps, director)
        plan, directed = direct(ep_dir, lang, director_moves(plays), director, run, avoid)
        done.append(f"plan {'directed' if directed else 'unchanged'} -> {plan.name}")
        done += hedgehog.stage_file(plan)
        built = assets.write(ep_dir, lang, plays)
        done += [f"note: {note}" for note in built.notes]
        reel, rendered = render(ep_dir, lang, assembly, force, run)
        done.append(f"{'rendered' if rendered else 'unchanged'} -> {reel}")
        done.append(f"cover -> {cover(ep_dir, lang, run)}")
    except (beats.BeatsError, assets.AssetsError) as e:
        raise DrawnError("; ".join(e.problems)) from e
    except (OSError, ValueError, KeyError) as e:
        raise DrawnError(f"{type(e).__name__}: {e}") from e
    return done


def plan_id(reel: Path) -> str | None:
    """The director's plan a reel was rendered from, read from its render record."""
    path = record_path(reel)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))["plan"]["id"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return value if isinstance(value, str) else None
