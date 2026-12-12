"""The drawn rig: `characters/drawn/rig.drawn.yaml` and the hero SVGs it names (spec F8, ADR 013,
docs/art/drawn-style.md; T45). `load` fails by name on a missing joint; `problems` lists what a
drawn build cannot use (a missing file, part id, face part, movement). Upright heroes (T45) and
the flyer (T46, `flies: true`: wings beating on their own loop, `fly` instead of `walk`, a ground
shadow, no legs) and the quadruped (T47 Колючка, `kind: quadruped`: four legs, `a` the near pair,
`b` the far one, a walk that turns every leg). A hero may list its own `parts` back to front
(Сірий's tail and postbag, T47); a part in `points` may turn on its own loop (`own`: a tail, a
wing) or follow another (`parent`: the bag in the hand).
"""

import re
from pathlib import Path

import yaml

from beekeeper.style import DRAWN_RIG

PARTS = ("leg-back", "arm-back", "body", "head", "leg-front", "arm-front")
SHINS = ("shin-back", "shin-front")
FACE = ("eyes-open", "eyes-closed", "mouth-closed", "mouth-open", "mouth-wide")
LEGS = ("leg-front", "leg-back")
FLYER_PARTS = ("wing-back", "wing-front", "arm-back", "body", "head", "arm-front")
WINGS = ("wing-front", "wing-back")
QUAD_LEGS = ("leg-front-a", "leg-front-b", "leg-back-a", "leg-back-b")
QUAD_PARTS = ("leg-front-b", "leg-back-b", "body", "leg-front-a", "leg-back-a", "head")


def _quadruped(data: dict) -> bool:
    return data.get("kind") == "quadruped"


def _default_parts(data: dict) -> tuple:
    if data.get("flies"):
        return FLYER_PARTS
    return QUAD_PARTS if _quadruped(data) else PARTS


class RigError(Exception):
    pass


def _point(where: str, value) -> None:
    ok = isinstance(value, list) and len(value) == 2
    if not ok or not all(isinstance(v, int | float) for v in value):
        raise RigError(f"{where} is not a point [x, y]")


def _joints(where: str, view: dict, flies: bool = False, legs_of: tuple = LEGS) -> None:
    for name in ("neck", "front", "back"):
        if name not in view:
            raise RigError(f"{where}.{name} is missing")
        _point(f"{where}.{name}", view[name])
    if flies:
        if "legs" in view:
            raise RigError(f"{where}.legs: a flyer has no legs")
        points = view.get("points")
        for wing in WINGS:
            if not isinstance(points, dict) or "pivot" not in (points.get(wing) or {}):
                raise RigError(f"{where}.points.{wing}.pivot is missing")
            _point(f"{where}.points.{wing}.pivot", points[wing]["pivot"])
        return
    legs = view.get("legs")
    if not isinstance(legs, dict):
        raise RigError(f"{where}.legs is missing")
    for leg in legs_of:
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
        flies = bool(data.get("flies"))
        legs = QUAD_LEGS if _quadruped(data) else LEGS
        _joints(hero, data, flies, legs)
        for name, view in (data.get("views") or {}).items():
            _joints(f"{hero}.views.{name}", view, flies, legs)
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
        flies = bool(data.get("flies"))
        if flies:
            found += _flyer_problems(hero, data)
        if _quadruped(data):
            found += _quadruped_problems(hero, data)
        parts = tuple(data.get("parts") or _default_parts(data))
        found += _point_problems(hero, data, parts)
        for name, view in views(data).items():
            svg_path = root / view["svg"]
            if not svg_path.exists():
                found.append(f"{hero} ({name}): {view['svg']} is missing")
                continue
            svg = svg_path.read_text(encoding="utf-8")
            ids = _ids(svg)
            need = parts + (SHINS if data.get("knees") else ()) + (("shadow",) if flies else ())
            lacking = [p for p in need if p not in ids]
            if lacking:
                found.append(f"{hero} ({name}): {view['svg']} lacks part ids {', '.join(lacking)}")
            order = [i for i in ids if i in parts]
            if not lacking and order != list(parts):
                found.append(f"{hero} ({name}): parts are not back to front ({', '.join(order)})")
            legs = [i for i in ids if i.startswith(("leg", "shin"))]
            if flies and legs:
                found.append(f"{hero} ({name}): a flyer has no legs ({', '.join(legs)})")
            head = re.search(r'<g id="head".*?(?=<g id="(?:leg|shin|arm)-front"|</svg>)', svg, re.S)
            face = FACE if name != "back" else ()
            missing_face = [p for p in face if not head or f'id="{p}"' not in head.group(0)]
            if missing_face:
                found.append(f"{hero} ({name}): head lacks {', '.join(missing_face)}")
    return found


def _point_problems(hero: str, data: dict, parts: tuple) -> list[str]:
    """Each part in `points` is one of the hero's parts; an `own` movement is a cycle that turns
    that part, in every view; a `parent` is one of the parts."""
    found = []
    for name, view in views(data).items():
        cycles = {**(data.get("cycles") or {}), **(view.get("cycles") or {})}
        for part, point in (view.get("points") or {}).items():
            if part not in parts:
                found.append(f"{hero} ({name}): point {part} is not one of its parts")
            own, parent = point.get("own"), point.get("parent")
            if own is not None and own not in cycles:
                found.append(f"{hero} ({name}): {part} moves with {own}, which is not a cycle")
            elif own is not None and not any(part in p for p in cycles[own].get("phases") or []):
                found.append(f"{hero} ({name}): {own} does not turn {part}")
            if parent is not None and parent not in parts:
                found.append(f"{hero} ({name}): {part} follows {parent}, which is not a part")
    return found


def _quadruped_problems(hero: str, data: dict) -> list[str]:
    """A quadruped walks in every view, and its walk turns each of the four legs (assembly names
    a leg left still)."""
    found = []
    for name, view in views(data).items():
        walk = view.get("walk", data.get("walk"))
        if not walk:
            found.append(f"{hero} ({name}): a quadruped needs a walk")
            continue
        for leg in QUAD_LEGS:
            if not any(phase.get(leg) for phase in walk.get("phases") or []):
                found.append(f"{hero} ({name}): the walk leaves {leg} still")
    return found


def _flyer_problems(hero: str, data: dict) -> list[str]:
    """A flyer (A-fly) lists `fly` and never `walk`; each wing beats on its own looped movement,
    in every view, and that movement turns the wing."""
    found = []
    moves = data.get("moves") or []
    if "fly" not in moves or "fly" not in (data.get("cycles") or {}):
        found.append(f"{hero}: a flyer lists the movement fly and its cycle")
    if "walk" in moves or "walk" in data or "walk" in (data.get("cycles") or {}):
        found.append(f"{hero}: a flyer has no walk; it flies (move fly)")
    for name, view in views(data).items():  # the beat's cycle is checked with every own point
        for wing in WINGS:
            if ((view.get("points") or {}).get(wing) or {}).get("own") is None:
                found.append(f"{hero} ({name}): {wing} has no own movement (its wing beat)")
    return found


# ---- the hero as assembly reads it (assets/v1.5) ----------------------------------------------

POSES = ("idle", "talking", "point", "shrug", "laugh")  # what remotion-2d draws as a pose


def _parts(data: dict) -> list[str]:
    """The hero's parts back to front, each shin right after its leg when the legs have knees."""
    parts = list(data.get("parts") or _default_parts(data))
    if not data.get("knees"):
        return parts
    out = []
    for part in parts:
        out.append(part)
        if part in LEGS:
            out.append(part.replace("leg", "shin"))
    return out


def _asset_rig(rig: dict, data: dict, view: dict) -> dict:
    out = {
        "viewbox": rig["viewbox"],
        "neck": view["neck"],
        "front": view["front"],
        "back": view["back"],
    }
    head_width = view.get("head_width", data.get("head_width"))
    if head_width:
        out["head_width"] = head_width
    points = {part: dict(joints) for part, joints in (view.get("points") or {}).items()}
    for leg, joints in (view.get("legs") or {}).items():
        points[leg] = {"pivot": joints["hip"], "knee": joints["knee"]}
        if data.get("knees"):
            points[leg.replace("leg", "shin")] = {"parent": leg, "pivot": joints["knee"]}
    if points:
        out["points"] = points
    return out


def _moves(data: dict, view: dict) -> dict:
    moves = {
        name: {"cycle": c["cycle"], "phases": c["phases"]}
        for name, c in (data.get("cycles") or {}).items()
    }
    moves.update(
        {
            name: {"cycle": c["cycle"], "phases": c["phases"]}
            for name, c in (view.get("cycles") or {}).items()
        }
    )
    walk = view.get("walk", data.get("walk"))
    if walk:
        moves["walk"] = {"cycle": walk["cycle"], "phases": walk["phases"]}
    return moves


def asset_hero(rig: dict, hero_id: str, svg_of=lambda path: path) -> dict:
    """One hero of the drawn rig as an `assets/v1.5` hero for assembly: its parts, points (a
    leg's hip and knee, a shin following its leg, a wing's root and its own beat), movements and
    views. `svg_of` maps the rig's SVG paths to the paths the assets file names."""
    data = rig["heroes"][hero_id]
    hero = {
        "id": hero_id,
        "svg": svg_of(data["svg"]),
        "rig": {**_asset_rig(rig, data, data), "blink": data.get("blink", 0)},
        "parts": _parts(data),
        "moves": _moves(data, data),
        "poses": [m for m in data.get("moves") or [] if m in POSES],
        "source": rig["rights"]["source"],
        "licence": rig["rights"]["licence"],
        "commercial": rig["rights"]["commercial"],
        "ai_generated": rig["rights"]["ai_generated"],
    }
    if data.get("views"):
        hero["facing"] = "front"
        hero["views"] = {
            name: {
                "svg": svg_of(view["svg"]),
                "rig": _asset_rig(rig, data, view),
                "parts": _parts(data),
                "moves": _moves(data, view),
            }
            for name, view in data["views"].items()
        }
    return hero
