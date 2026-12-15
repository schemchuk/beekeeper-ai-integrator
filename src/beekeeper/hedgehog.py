"""Колючка about the place (his word 2026-12-15, T59).

Our scripts do not keep the winter, so the hedgehog does not sleep. In the open places (the
apiary, the veranda, the fair) he is in the frame almost always: in the background when he has
no line, the director's staging where he has one. Indoors (the hut, the workshop, the
queen-rearing lab, the wintering cellar) he turns up rarely: at most one shot of a reel, and
only in a reel that has not shown him outdoors. When he comes near, a light snorting and
rustling is heard (the effect `hedgehog`, `beekeeper.sfx`).

The director plans the shots; this step runs on its plan before the assets are written. It
only adds: a shot that already frames him keeps the director's choice, a shot with a sound
keeps it, and a second run changes nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

WHO = "koliuchka"
OPEN = ("apiary", "veranda", "fair")
CLOSED = ("hut", "workshop", "queen-lab", "wintering-cellar")
TOO_CLOSE = ("close", "extreme_close", "insert")  # no room behind the speaker
NEAR = ("left", "center", "right", "foreground")  # where he is close to the camera
COMES = ("walk",)  # a move that brings him somewhere
SOUND = "hedgehog"


def _framed(shot: dict[str, Any]) -> list[dict[str, Any]]:
    return [f for f in shot.get("frame", []) if f.get("who") == WHO]


def _room(shot: dict[str, Any]) -> bool:
    return shot.get("size") not in TOO_CLOSE


def stage(plan: dict[str, Any]) -> list[str]:
    """Put Колючка into the plan's shots; returns one line per change."""
    shots = plan.get("shots", [])
    done: list[str] = []
    for shot in shots:
        if shot.get("place") in OPEN and _room(shot) and not _framed(shot):
            shot.setdefault("frame", []).append({"who": WHO, "where": "background"})
            done.append(f"{shot['id']}: Колючка in the background ({shot['place']})")
    if not any(_framed(s) for s in shots):
        indoors = [s for s in shots if s.get("place") in CLOSED and _room(s)]
        if indoors:
            shot = indoors[-1]
            shot.setdefault("frame", []).append({"who": WHO, "where": "background"})
            done.append(f"{shot['id']}: Колючка peeks in ({shot['place']})")
    near_before = False
    for shot in shots:
        near = any(f.get("where") in NEAR for f in _framed(shot)) or any(
            m.get("who") == WHO and m.get("move") in COMES for m in shot.get("moves", [])
        )
        if near and not near_before and "sound" not in shot:
            shot["sound"] = SOUND
            done.append(f"{shot['id']}: Колючка comes near, sound {SOUND}")
        near_before = near
    return done


def stage_file(path: Path) -> list[str]:
    """`stage` on `plan-<lang>.json`, written back only when something changed."""
    plan = json.loads(path.read_text(encoding="utf-8"))
    done = stage(plan)
    if done:
        path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return done
