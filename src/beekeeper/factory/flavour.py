"""Flavoured lines: his words and the folk library in heroes' lines (brain T17, T18).

A flavoured line is a saying, a turn, a joke or лайка; a plain line is not. Each flavoured
line of a script names its one source in `flavour`: `his` (built on his own words from his
brain) or `folk:<id>` (one item of the brain's folk library in the data clone). The rules,
settled with him 2026-11-29, live in the brain (`brain.flavour`, one copy for every
project); the factory keeps only its numbers in `factory/flavour.yaml`:

- shares on flavoured lines only: his hero (Pylyp) 60% his / 40% library, other heroes
  30% his / 70% library, each within `slack` lines;
- never мат; at most `edge_max` items of лайка on the edge of a foul per episode;
- `rights: quoted` items are samples of manner only, never in the script verbatim.

The prompt gets about 80 items picked for the task, not the whole library (brain T18).
`check` runs after every generated script and every edit (`script.problems`), against the
whole library; a broken rule sends the script back to the brain like any other problem.
"""

from __future__ import annotations

import re
from pathlib import Path

from brain.flavour import Folk, Line, Rules

from beekeeper.episode import Episode
from brain import flavour as core

from .speech import data_path

CONFIG = Path("factory/flavour.yaml")
DEFAULTS = Rules(hero="pylyp")
_USED = re.compile(r"folk:([0-9A-HJKMNP-TV-Z]{26})")

__all__ = ["CONFIG", "DEFAULTS", "Rules", "check", "folk_block", "load_folk", "load_rules"]


def load_rules(path: Path = CONFIG) -> Rules:
    """The numbers from `factory/flavour.yaml`; the settled defaults if the file is missing."""
    return core.load_rules(path, DEFAULTS)


def load_folk(data: Path | None = None) -> dict | None:
    """The folk library of the brain's data clone by id; None if it is not on this machine."""
    return core.load(data if data is not None else data_path())


def folk_block(task: str, data: Path | None = None) -> str:
    """The prompt part for one job: items picked for `task`, those it already uses kept.

    The task text is the topic and the seed, so one task always gets the same items."""
    items = load_folk(data)
    if not items:
        return core.block(None)
    return core.block(core.pick(items, task, task, _USED.findall(task)))


def _lines(episode: Episode) -> list[Line]:
    return [Line(line.who, line.flavour) for line in episode.lines]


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


def check(
    episode: Episode, folk: Folk | None, rules: Rules = DEFAULTS, require: bool = False
) -> list[str]:
    """Every broken flavour rule; `require` (a new script) also needs both marks present."""
    return core.check(_lines(episode), _ua_texts(episode), folk, rules, require)


def summary(episode: Episode, rules: Rules = DEFAULTS) -> str:
    """One line for a person: how the flavoured lines are shared."""
    return core.summary(_lines(episode), rules)
