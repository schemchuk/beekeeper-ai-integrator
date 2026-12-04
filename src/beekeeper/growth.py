"""Growth levers (T40, the producer's ADR 013): `growth.yaml`, read on every run.

The values that move promotion live in one plain file at the repo root, so the producer can
change one of them by a small PR and undo it by a revert: the release rhythm, the spoken
length the script job aims at, how long the cover and the end card stay, the hashtag count,
and short briefs to the script and edit jobs. A brief says what to aim at; the lines, titles
and posts stay the jobs' own. `problems` checks every range; `beekeeper growth` reports them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from typing import Any, TypeGuard

import yaml

from beekeeper.timing import target_range

FILE = Path("growth.yaml")
BRIEFS = ("hook", "structure", "ending", "loop", "title", "cover", "description")
BRIEF_MAX = 300

RELEASE = (time(6), time(22))
LENGTH = (15.0, 60.0)
COVER = (0.0, 1.0)
END_CARD = (2.0, 6.0)
HASHTAGS = (3, 5)  # the episode file's own bounds (`episode.HASHTAGS`)
TIME = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

# Today's numbers, the ones the prompts and docs were written for.
TODAY_LENGTH = (35.0, 50.0)
TODAY_HASHTAGS = (3, 5)


class GrowthError(ValueError):
    """`growth.yaml` is missing or has values out of range; one message per problem."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


@dataclass(frozen=True)
class Growth:
    weekdays: tuple[int, ...]
    release: time
    min_s: float
    max_s: float
    cover_s: float
    end_card_s: float
    hashtags: tuple[int, int]
    briefs: dict[str, str] = field(default_factory=dict)

    def script_note(self) -> str:
        """The block for the script and edit jobs; empty when nothing differs from today."""
        rows = []
        if (self.min_s, self.max_s) != TODAY_LENGTH:
            rows.append(
                f"- Length: {self.min_s:g}-{self.max_s:g} seconds; this replaces the seconds "
                "given in the prompt, and `target_length` must sit inside it."
            )
        if self.hashtags != TODAY_HASHTAGS:
            lo, hi = self.hashtags
            rows.append(f"- `post.hashtags`: {lo}-{hi}; this replaces 3-5 in the prompt.")
        rows += [
            f"- {k.capitalize()}: {self.briefs[k].strip()}"
            for k in BRIEFS
            if self.briefs.get(k, "").strip()
        ]
        if not rows:
            return ""
        return "Aims for now (growth.yaml; they set the aim, the words stay yours):\n" + "\n".join(
            rows
        )

    def episode_problems(self, target_length: object, hashtags: int) -> list[str]:
        """A new or edited script against the levers: its `target_length` and hashtags."""
        out = []
        target = target_range(target_length)
        if target is None:
            out.append(f"target_length must be like '35-45 s', got {target_length!r}")
        elif not (self.min_s <= target[0] and target[1] <= self.max_s):
            out.append(
                f"target_length {target_length} must sit inside "
                f"{self.min_s:g}-{self.max_s:g} s (growth.yaml)"
            )
        lo, hi = self.hashtags
        if not lo <= hashtags <= hi:
            out.append(f"post has {hashtags} hashtags, want {lo}-{hi} (growth.yaml)")
        return out


def _map(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _seconds(out: list[str], name: str, value: Any, bounds: tuple[float, float]) -> None:
    if not _number(value) or not bounds[0] <= value <= bounds[1]:
        out.append(f"{name} must be a number of seconds in {bounds[0]:g}-{bounds[1]:g}")


def problems(data: Any) -> list[str]:
    """Every range broken by the parsed `growth.yaml`."""
    if not isinstance(data, dict):
        return ["growth.yaml must be a mapping"]
    out: list[str] = []
    known = {"release", "length", "cover_hold_s", "end_card_s", "hashtags", "briefs"}
    out += [f"unknown key {k!r}" for k in sorted(set(data) - known, key=str)]

    release = _map(data.get("release"))
    days = release.get("weekdays")
    if (
        not isinstance(days, list)
        or not days
        or not all(_int(d) and 0 <= d <= 6 for d in days)
        or len(set(days)) != len(days)
    ):
        out.append("release.weekdays must list 1-7 different days, 0 (Monday) to 6")
    at = release.get("time")
    match = TIME.match(at) if isinstance(at, str) else None
    if match is None:
        out.append("release.time must be HH:MM")
    elif not RELEASE[0] <= time(int(match[1]), int(match[2])) <= RELEASE[1]:
        out.append(f"release.time {at} is outside 06:00-22:00")

    length = _map(data.get("length"))
    low, high = length.get("min_s"), length.get("max_s")
    _seconds(out, "length.min_s", low, LENGTH)
    _seconds(out, "length.max_s", high, LENGTH)
    if _number(low) and _number(high) and low >= high:
        out.append("length.min_s must be below length.max_s")

    _seconds(out, "cover_hold_s", data.get("cover_hold_s"), COVER)
    _seconds(out, "end_card_s", data.get("end_card_s"), END_CARD)

    tags = _map(data.get("hashtags"))
    lo, hi = tags.get("min"), tags.get("max")
    for name, value in (("min", lo), ("max", hi)):
        if not _int(value) or not HASHTAGS[0] <= value <= HASHTAGS[1]:
            out.append(f"hashtags.{name} must be a whole number in 3-5")
    if _int(lo) and _int(hi) and lo > hi:
        out.append("hashtags.min must not be above hashtags.max")

    briefs = data.get("briefs")
    if not isinstance(briefs, dict):
        out.append("briefs must be a mapping")
    else:
        out += [f"briefs.{k}: unknown brief" for k in sorted(set(briefs) - set(BRIEFS), key=str)]
        out += [f"briefs.{k} is missing" for k in BRIEFS if k not in briefs]
        for key in BRIEFS:
            if key not in briefs:
                continue
            text = briefs[key]
            if not isinstance(text, str):
                out.append(f"briefs.{key} must be text")
            elif len(text) > BRIEF_MAX:
                out.append(f"briefs.{key} is {len(text)} characters, at most {BRIEF_MAX}")
            elif "\n" in text.strip():
                out.append(f"briefs.{key} must be one paragraph")
    return out


def read(root: Path) -> Any:
    path = root / FILE
    if not path.is_file():
        raise GrowthError([f"{FILE}: no such file"])
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise GrowthError([f"{FILE}: not valid YAML ({exc})"]) from None


def check(root: Path) -> list[str]:
    """`problems` of the repo's `growth.yaml`, each prefixed with the file name."""
    try:
        data = read(root)
    except GrowthError as exc:
        return exc.problems
    return [f"{FILE}: {p}" for p in problems(data)]


def load(root: Path) -> Growth:
    """The repo's levers; raises `GrowthError` when any value is out of range."""
    data = read(root)
    found = problems(data)
    if found:
        raise GrowthError([f"{FILE}: {p}" for p in found])
    hour, minute = map(int, data["release"]["time"].split(":"))
    return Growth(
        weekdays=tuple(sorted(data["release"]["weekdays"])),
        release=time(hour, minute),
        min_s=float(data["length"]["min_s"]),
        max_s=float(data["length"]["max_s"]),
        cover_s=float(data["cover_hold_s"]),
        end_card_s=float(data["end_card_s"]),
        hashtags=(int(data["hashtags"]["min"]), int(data["hashtags"]["max"])),
        briefs={k: str(data["briefs"][k]) for k in BRIEFS},
    )
