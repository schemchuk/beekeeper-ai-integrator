"""The drawn rig: `characters/drawn/rig.drawn.yaml` and the hero SVGs it names (spec F8, ADR 013,
docs/art/drawn-style.md; T45). `load` fails by name on a missing joint; `problems` lists what a
drawn build cannot use (a missing file, part id, face part, movement). Upright heroes only so
far; the flyer (T46) and the quadruped (T47) add their own parts when they are drawn.
"""

import re
from pathlib import Path

import yaml

from beekeeper.style import DRAWN_RIG

PARTS = ("leg-back", "arm-back", "body", "head", "leg-front", "arm-front")
SHINS = ("shin-back", "shin-front")
FACE = ("eyes-open", "eyes-closed", "mouth-closed", "mouth-open", "mouth-wide")
LEGS = ("leg-front", "leg-back")


class RigError(Exception):
    pass


def _point(where: str, value) -> None:
    ok = isinstance(value, list) and len(value) == 2
    if not ok or not all(isinstance(v, int | float) for v in value):
        raise RigError(f"{where} is not a point [x, y]")


def _joints(where: str, view: dict) -> None:
    for name in ("neck", "front", "back"):
        if name not in view:
            raise RigError(f"{where}.{name} is missing")
        _point(f"{where}.{name}", view[name])
    legs = view.get("legs")
    if not isinstance(legs, dict):
        raise RigError(f"{where}.legs is missing")
    for leg in LEGS:
        if leg not in legs:
            raise RigError(f"{where}.legs.{leg} is missing")
        for joint in ("hip", "knee"):
            if joint not in legs[leg]:
                raise RigError(f"{where}.legs.{leg}.{joint} is missing")
            _point(f"{where}.legs.{leg}.{joint}", legs[leg][joint])


def load(root: Path) -> dict:
    """The rig, every joint of every hero's view checked; a missing one fails by name."""
    path = root / DRAWN_RIG
    rig = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(rig, dict) or not isinstance(rig.get("heroes"), dict):
        raise RigError(f"{DRAWN_RIG}: needs `heroes`")
    for hero, data in rig["heroes"].items():
        _joints(hero, data)
        for name, view in (data.get("views") or {}).items():
            _joints(f"{hero}.views.{name}", view)
    return rig


def views(hero: dict) -> dict[str, dict]:
    """`front` (the hero itself) and each of its other views, by name."""
    return {"front": hero, **(hero.get("views") or {})}


def _ids(svg: str) -> list[str]:
    return re.findall(r'<g id="([^"]+)"', svg)


def problems(root: Path) -> list[str]:
    """What a drawn build could not use, each named; an empty list means ready."""
    rig = load(root)
    draws = set(rig.get("draws") or [])
    found = []
    for hero, data in rig["heroes"].items():
        for move in data.get("moves") or []:
            if move not in draws:
                found.append(f"{hero}: move {move} is not one the adapter draws")
        for name, cycle in (data.get("cycles") or {}).items():
            keys = [set(p) for p in cycle.get("phases") or []]
            if not keys or any(k != keys[0] for k in keys):
                found.append(f"{hero}: cycle {name} needs phases with the same fields")
        for name, view in views(data).items():
            svg_path = root / view["svg"]
            if not svg_path.exists():
                found.append(f"{hero} ({name}): {view['svg']} is missing")
                continue
            svg = svg_path.read_text(encoding="utf-8")
            ids = _ids(svg)
            need = PARTS + (SHINS if data.get("knees") else ())
            lacking = [p for p in need if p not in ids]
            if lacking:
                found.append(f"{hero} ({name}): {view['svg']} lacks part ids {', '.join(lacking)}")
            order = [i for i in ids if i in PARTS]
            if not lacking and order != list(PARTS):
                found.append(f"{hero} ({name}): parts are not back to front ({', '.join(order)})")
            head = re.search(r'<g id="head".*?(?=<g id="(?:leg|shin|arm)-front")', svg, re.S)
            face = FACE if name != "back" else ()
            missing_face = [p for p in face if not head or f'id="{p}"' not in head.group(0)]
            if missing_face:
                found.append(f"{hero} ({name}): head lacks {', '.join(missing_face)}")
    return found
