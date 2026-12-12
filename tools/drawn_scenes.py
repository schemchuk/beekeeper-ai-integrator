"""The drawn locations (spec F8.3, ADR 013, docs/art/drawn-style.md; T48, T49 adds the rest).

    uv run --with cairosvg python tools/drawn_scenes.py [apiary ...]  # art/drawn/scenes/<id>/

Each location is drawn here in code as flat vector shapes: layers far to near, each its own
SVG on the full 1080 x 1920 canvas (assembly moves them for parallax), and a flattened
`still.png` (cairosvg, which draws the outlines as a browser does). The line and palette are the heroes': one warm brown
outline, flat fills with one shade tone each. The action sits in the middle two thirds; the
heroes' feet stand near y = 1360-1460 (Hivewood's band), where the ground is kept open.
Same code, same files: no randomness without a fixed seed.
"""

from __future__ import annotations

import random
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art/drawn/scenes"
W, H = 1080, 1920

INK = "#3a2a1e"  # the outline of every hero and scene, never pure black
LINE = 6  # outline near the viewer; far things thinner
CYAN = "#3fd0e0"  # monitor glow, LEDs (today's marks)
AMBER = "#e8a33a"  # honey
PINK = "#e86aa6"  # the monocle's pink
SCREEN = "#1d3440"
SCREEN_SHADE = "#152731"
STEEL = "#4a4f57"
STEEL_SHADE = "#363a40"

SKY = "#a8dcef"
SKY_LIGHT = "#d4eef6"
CLOUD = "#ffffff"
CLOUD_SHADE = "#dcebf2"
SUN = "#ffe49a"
HILL_FAR = "#a9cf93"
HILL_FAR_SHADE = "#96c07f"
TREE = "#5e9c55"
TREE_SHADE = "#4b8445"
TRUNK = "#7a5a3e"
MEADOW = "#93c66c"
MEADOW_SHADE = "#80b45a"
GRASS = "#7bb552"
GRASS_SHADE = "#67a043"
PATH = "#dcbd8e"
PATH_SHADE = "#c9a676"
WALL = "#f4efe2"
WALL_SHADE = "#ddd5c2"
ROOF = "#b86b4b"
ROOF_SHADE = "#9c573a"
LID = "#c7cdd3"  # galvanised hive roof
LID_SHADE = "#a7afb7"
WOOD = "#8a6646"
WOOD_SHADE = "#71523a"
HIVES = ["#f2d27a", "#8fc8e6", "#b8d98e", "#f2a98d", "#f6e7b0", "#a9b8ea"]
FLOWERS = ["#ffffff", "#f6d24a", PINK, "#b48be0", "#f39a5d"]


def _f(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def shape(tag: str, fill: str, line: float = LINE, **attrs: object) -> str:
    """One closed flat shape with the outline (`line` 0: no outline)."""
    stroke = (
        f' stroke="{INK}" stroke-width="{_f(line)}" stroke-linejoin="round" stroke-linecap="round"'
        if line
        else ""
    )
    rest = " ".join(f'{k.replace("_", "-")}="{_f(v) if isinstance(v, float) else v}"'
                    for k, v in attrs.items())  # fmt: skip
    return f'<{tag} {rest} fill="{fill}"{stroke}/>'


def rect(
    x: float, y: float, w: float, h: float, fill: str, line: float = LINE, r: float = 0
) -> str:
    return shape("rect", fill, line, x=float(x), y=float(y), width=float(w), height=float(h),
                 rx=float(r))  # fmt: skip


def shade(x: float, y: float, w: float, h: float) -> str:
    """The shade side of a box: the outline brown, see-through, over any colour."""
    return (
        f'<rect x="{_f(x)}" y="{_f(y)}" width="{_f(w)}" height="{_f(h)}"'
        f' fill="{INK}" fill-opacity="0.14"/>'
    )


def path(d: str, fill: str, line: float = LINE) -> str:
    return shape("path", fill, line, d=d)


def ellipse(cx: float, cy: float, rx: float, ry: float, fill: str, line: float = LINE) -> str:
    return shape("ellipse", fill, line, cx=float(cx), cy=float(cy), rx=float(rx), ry=float(ry))


def stroke(d: str, width: float = LINE / 2, colour: str = INK) -> str:
    """An open detail line (grass blades, boards, code lines)."""
    return (
        f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{_f(width)}"'
        ' stroke-linecap="round" stroke-linejoin="round"/>'
    )


def svg(title: str, body: list[str]) -> str:
    inner = "\n".join(f"  {part}" for part in body)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">\n'
        f"  <title>{title}</title>\n{inner}\n</svg>\n"
    )


# --- parts ------------------------------------------------------------------------------


def cloud(x: float, y: float, s: float) -> list[str]:
    bumps = [(-60, 0, 55), (0, -25, 70), (70, -5, 55), (120, 15, 40), (-105, 18, 38)]
    d = " ".join(
        f"M{_f(x + dx * s - r * s)},{_f(y + dy * s)} a{_f(r * s)},{_f(r * s)} 0 1,1 "
        f"{_f(2 * r * s)},0 a{_f(r * s)},{_f(r * s)} 0 1,1 {_f(-2 * r * s)},0"
        for dx, dy, r in bumps
    )
    base = (x - 140 * s, y + 5 * s, 290 * s, 50 * s)
    # outlined first and filled again over it, so only the outer edge keeps its line
    return [
        path(d, CLOUD, 8),
        rect(*base, CLOUD, 8, 25 * s),
        path(d, CLOUD, 0),
        rect(*base, CLOUD, 0, 25 * s),
        rect(x - 125 * s, y + 32 * s, 260 * s, 18 * s, CLOUD_SHADE, 0, 9 * s),
    ]


def tree(x: float, ground: float, s: float) -> list[str]:
    """A round linden: trunk and a crown of three bumps with one shade."""
    line = max(3.0, LINE * s)
    crown = (
        f"M{_f(x - 95 * s)},{_f(ground - 150 * s)} "
        f"a{_f(70 * s)},{_f(70 * s)} 0 0,1 {_f(40 * s)},{_f(-120 * s)} "
        f"a{_f(80 * s)},{_f(80 * s)} 0 0,1 {_f(120 * s)},{_f(-10 * s)} "
        f"a{_f(70 * s)},{_f(70 * s)} 0 0,1 {_f(30 * s)},{_f(130 * s)} "
        f"a{_f(50 * s)},{_f(50 * s)} 0 0,1 {_f(-60 * s)},{_f(60 * s)} "
        f"l{_f(-80 * s)},0 a{_f(50 * s)},{_f(50 * s)} 0 0,1 {_f(-50 * s)},{_f(-60 * s)} Z"
    )
    shade = (
        f"M{_f(x - 60 * s)},{_f(ground - 120 * s)} q{_f(70 * s)},{_f(30 * s)} "
        f"{_f(150 * s)},{_f(-30 * s)} q{_f(-10 * s)},{_f(45 * s)} {_f(-50 * s)},{_f(50 * s)} "
        f"l{_f(-70 * s)},0 q{_f(-25 * s)},{_f(-5 * s)} {_f(-30 * s)},{_f(-20 * s)} Z"
    )
    return [
        rect(x - 14 * s, ground - 120 * s, 28 * s, 120 * s, TRUNK, line),
        path(crown, TREE, line),
        path(shade, TREE_SHADE, 0),
    ]


def hive(x: float, ground: float, s: float, colour: str, bodies: int = 2) -> list[str]:
    """A Паливода hive seen from the front: a stand, `bodies` boxes, a flat overhanging
    galvanised lid, the entrance slot with its landing board. `x` is the centre."""
    line = max(2.5, LINE * s)
    w, bh = 150 * s, 62 * s
    left = x - w / 2
    leg = 34 * s
    top = ground - leg - bodies * bh
    out = [
        rect(left + 12 * s, ground - leg, 14 * s, leg, WOOD, line),
        rect(left + w - 26 * s, ground - leg, 14 * s, leg, WOOD, line),
        rect(left - 6 * s, ground - leg - 8 * s, w + 12 * s, 10 * s, WOOD_SHADE, line),
    ]
    for b in range(bodies):
        y = ground - leg - 8 * s - (b + 1) * bh
        out.append(rect(left, y, w, bh, colour, line))
        out.append(shade(left + w * 0.82, y, w * 0.18, bh))
        out.append(rect(x - 22 * s, y + bh * 0.3, 44 * s, 9 * s, WOOD_SHADE, line * 0.6, 4 * s))
    top = ground - leg - 8 * s - bodies * bh
    out.append(rect(left - 10 * s, top - 16 * s, w + 20 * s, 18 * s, LID, line))
    out.append(rect(left - 10 * s, top - 4 * s, w + 20 * s, 6 * s, LID_SHADE, 0))
    slot_y = ground - leg - 8 * s - 12 * s
    out.append(rect(x - 40 * s, slot_y, 80 * s, 8 * s, INK, 0, 3 * s))
    out.append(path(
        f"M{_f(x - 50 * s)},{_f(slot_y + 8 * s)} h{_f(100 * s)} l{_f(12 * s)},{_f(10 * s)} "
        f"h{_f(-124 * s)} Z", WOOD, line * 0.8))  # fmt: skip
    return out


def bees(rng: random.Random, x: float, y: float, n: int, spread: float) -> list[str]:
    out = []
    for _ in range(n):
        bx, by = x + rng.uniform(-spread, spread), y + rng.uniform(-spread / 2, spread / 3)
        out.append(ellipse(bx, by, 5, 3.5, AMBER, 1.5))
        out.append(ellipse(bx - 1, by - 4, 3, 2, "#ffffff", 1))
    return out


def monitor_post(x: float, ground: float, s: float, rng: random.Random) -> list[str]:
    """A monitor on a post among the hives: a small solar panel on top, a screen with the
    hive's weight chart in cyan, a status LED."""
    line = max(2.5, LINE * s)
    pw, sw, sh = 14 * s, 130 * s, 90 * s
    sy = ground - 270 * s
    out = [
        rect(x - pw / 2, sy + sh - 4 * s, pw, ground - sy - sh + 4 * s, STEEL, line),
        path(
            f"M{_f(x - 70 * s)},{_f(sy - 40 * s)} l{_f(140 * s)},0 l{_f(-15 * s)},"
            f"{_f(-28 * s)} l{_f(-110 * s)},0 Z",
            "#3b5c8c",
            line,
        ),  # fmt: skip
        stroke(
            f"M{_f(x - 30 * s)},{_f(sy - 40 * s)} l{_f(5 * s)},{_f(-28 * s)} "
            f"M{_f(x + 30 * s)},{_f(sy - 40 * s)} l{_f(-5 * s)},{_f(-28 * s)}",
            line * 0.5,
            "#8fb0d8",
        ),  # fmt: skip
        rect(x - 3 * s, sy - 40 * s, 6 * s, 40 * s, STEEL, line * 0.6),
        rect(x - sw / 2, sy, sw, sh, STEEL, line, 6 * s),
        rect(x - sw / 2 + 9 * s, sy + 9 * s, sw - 18 * s, sh - 18 * s, SCREEN, 0, 3 * s),
    ]
    pts, cx0, cw = [], x - sw / 2 + 16 * s, sw - 32 * s
    for i in range(7):
        pts.append(f"{_f(cx0 + cw * i / 6)},{_f(sy + sh - 22 * s - rng.uniform(5, 45) * s)}")
    out.append(stroke("M" + " L".join(pts), 3.5 * s, CYAN))
    out.append(ellipse(x + sw / 2 - 16 * s, sy + sh + 14 * s, 5 * s, 5 * s, CYAN, line * 0.5))
    out.append(f'<rect x="{_f(x - sw / 2 + 9 * s)}" y="{_f(sy + 9 * s)}" width="{_f(sw - 18 * s)}"'
               f' height="{_f(sh - 18 * s)}" fill="{CYAN}" fill-opacity="0.12"/>')  # fmt: skip
    return out


def laptop_stand(x: float, ground: float) -> list[str]:
    """A laptop on a standing desk among the hives, a hero can stand in front of it; on the
    screen code lines and a hive's honey gauge."""
    top = ground - 300
    out = [
        rect(x - 10, top + 20, 20, ground - top - 30, STEEL, LINE),
        path(f"M{x - 70},{ground} l140,0 l-20,-18 l-100,0 Z", STEEL_SHADE, LINE),
        path(f"M{x - 110},{top + 30} l220,0 l-14,-26 l-192,0 Z", WOOD, LINE),
        # the open laptop: lid with the screen, base on the desk
        path(f"M{x - 80},{top + 4} l160,0 l-8,-118 l-144,0 Z", STEEL, LINE),
        path(f"M{x - 68},{top - 8} l136,0 l-6,-96 l-124,0 Z", SCREEN, 0),
        path(f"M{x - 96},{top + 4} l192,0 l-10,16 l-172,0 Z", "#9aa3ab", LINE),
    ]
    for i, (dx, ln, colour) in enumerate(
        [(0, 70, CYAN), (14, 50, "#ffffff"), (14, 82, CYAN), (0, 40, PINK), (14, 60, CYAN)]
    ):
        y = top - 96 + i * 15
        out.append(stroke(f"M{x - 56 + dx},{y} h{ln}", 4, colour))
    out.append(rect(x + 34, top - 92, 22, 60, SCREEN_SHADE, 2, 3))
    out.append(rect(x + 37, top - 60, 16, 25, AMBER, 0, 2))
    out.append(f'<rect x="{x - 68}" y="{top - 104}" width="136" height="96" fill="{CYAN}"'
               ' fill-opacity="0.10"/>')  # fmt: skip
    return out


Keep = Callable[[float, float], bool]


def _spots(
    rng: random.Random, y0: float, y1: float, n: int, keep: Keep
) -> list[tuple[float, float]]:
    """`n` points in the band, only where `keep` lets (off the path)."""
    found: list[tuple[float, float]] = []
    while len(found) < n:
        x, y = rng.uniform(-20, W + 20), rng.uniform(y0, y1)
        if keep(x, y):
            found.append((x, y))
    return found


def flowers(rng: random.Random, y0: float, y1: float, n: int, size: float, keep: Keep) -> list[str]:
    out = []
    for x, y in _spots(rng, y0, y1, n, keep):
        r = size * (0.6 + (y - y0) / max(1.0, y1 - y0) * 0.6)
        colour = rng.choice(FLOWERS)
        out.append(stroke(f"M{_f(x)},{_f(y)} q{_f(-3 * r)},{_f(2 * r)} 0,{_f(5 * r)}",
                          max(1.5, r * 0.5), GRASS_SHADE))  # fmt: skip
        for k in range(5):
            dx, dy = [(0, -1), (0.95, -0.3), (0.6, 0.8), (-0.6, 0.8), (-0.95, -0.3)][k]
            out.append(
                ellipse(x + dx * r, y + dy * r, r * 0.75, r * 0.75, colour, max(1.0, r * 0.35))
            )
        out.append(ellipse(x, y, r * 0.55, r * 0.55, AMBER, max(1.0, r * 0.3)))
    return out


def tufts(rng: random.Random, y0: float, y1: float, n: int, size: float, keep: Keep) -> list[str]:
    out = []
    for x, y in _spots(rng, y0, y1, n, keep):
        h = size * (0.6 + (y - y0) / max(1.0, y1 - y0) * 0.8)
        out.append(stroke(f"M{_f(x - h * 0.5)},{_f(y)} q{_f(h * 0.1)},{_f(-h * 0.6)} "
                          f"{_f(-h * 0.2)},{_f(-h)} M{_f(x)},{_f(y)} l{_f(h * 0.05)},{_f(-h * 1.2)} "
                          f"M{_f(x + h * 0.5)},{_f(y)} q{_f(-h * 0.1)},{_f(-h * 0.6)} "
                          f"{_f(h * 0.25)},{_f(-h * 0.9)}", max(2.0, h * 0.12), GRASS_SHADE))  # fmt: skip
    return out


# --- the apiary (T48) ---------------------------------------------------------------------


def apiary() -> dict[str, str]:
    rng = random.Random(48)
    horizon = 880

    def off_path(x: float, y: float) -> bool:
        """Grass and flowers grow beside the path to the house, never on it."""
        t = max(0.0, (y - horizon) / (H - horizon))
        return abs(x - (540 + 10 * t)) > 25 + 300 * t**1.2 + 30

    sky = [
        rect(0, 0, W, H, SKY, 0),
        ellipse(W / 2, horizon, 900, 330, SKY_LIGHT, 0),
        ellipse(860, 260, 85, 85, SUN, 5),
        *cloud(250, 330, 1.0),
        *cloud(820, 560, 0.7),
        *cloud(120, 650, 0.45),
    ]
    far = [
        path(
            f"M-20,{horizon} C180,{horizon - 120} 360,{horizon - 110} 560,{horizon - 30} "
            f"C700,{horizon - 120} 930,{horizon - 140} 1100,{horizon - 40} L1100,{H} L-20,{H} Z",
            HILL_FAR,
            4,
        ),  # fmt: skip
        path(
            f"M-20,{horizon + 20} C240,{horizon - 40} 480,{horizon - 20} 640,{horizon + 30} "
            f"L640,{horizon + 120} L-20,{horizon + 120} Z",
            HILL_FAR_SHADE,
            0,
        ),  # fmt: skip
        # the house with a red roof far over the meadow, the veranda side to the hives
        rect(700, horizon - 92, 170, 92, WALL, 4),
        rect(820, horizon - 92, 50, 92, WALL_SHADE, 0),
        path(f"M684,{horizon - 88} l101,-72 l101,72 Z", ROOF, 4),
        path(f"M785,{horizon - 160} l101,72 l-40,0 Z", ROOF_SHADE, 0),
        rect(722, horizon - 64, 34, 30, "#9fd3e6", 3),
        rect(800, horizon - 64, 34, 30, "#9fd3e6", 3),
        rect(760, horizon - 52, 30, 52, WOOD, 3),
        *tree(110, horizon + 10, 0.85),
        *tree(330, horizon - 10, 0.6),
        *tree(990, horizon + 20, 0.75),
        *tree(610, horizon - 5, 0.45),
    ]
    # the meadow with the path to the house, hives in two rows, monitors on posts among them
    apiary_layer = [
        path(
            f"M-20,{horizon + 40} C300,{horizon + 10} 700,{horizon + 20} 1100,{horizon}"
            f" L1100,{H} L-20,{H} Z",
            MEADOW,
            4,
        ),  # fmt: skip
        path(
            f"M-20,{horizon + 200} C320,{horizon + 170} 720,{horizon + 190} 1100,{horizon + 160}"
            f" L1100,{H} L-20,{H} Z",
            MEADOW_SHADE,
            0,
        ),  # fmt: skip
        path(
            f"M520,{horizon + 28} C500,{horizon + 300} 360,1500 250,{H} L830,{H} "
            f"C720,1500 600,{horizon + 300} 560,{horizon + 28} Z",
            PATH,
            4,
        ),  # fmt: skip
        path(
            f"M560,{horizon + 28} C600,{horizon + 300} 720,1500 830,{H} L760,{H} "
            f"C660,1500 580,{horizon + 300} 548,{horizon + 28} Z",
            PATH_SHADE,
            0,
        ),  # fmt: skip
        *tufts(rng, horizon + 60, 1300, 26, 18, off_path),
    ]
    back_row = [(70, "0"), (200, "1"), (330, "2"), (750, "3"), (880, "4"), (1010, "5")]
    for x, k in back_row:
        apiary_layer += hive(x, horizon + 120, 0.55, HIVES[int(k)], 2)
    apiary_layer += monitor_post(445, horizon + 125, 0.6, rng)
    apiary_layer += bees(rng, 330, horizon + 40, 5, 40)
    mid_row = [(95, 2, 3), (300, 0, 2), (790, 4, 3), (1000, 1, 2)]
    for x, k, bodies in mid_row:
        apiary_layer += hive(x, horizon + 300, 0.85, HIVES[k], bodies)
    apiary_layer += monitor_post(650, horizon + 290, 0.85, rng)
    apiary_layer += bees(rng, 790, horizon + 80, 6, 60)
    apiary_layer += bees(rng, 300, horizon + 130, 4, 50)
    near = [
        *tufts(rng, 1500, 1910, 40, 46, off_path),
        *flowers(rng, 1470, 1900, 26, 11, off_path),
        *hive(990, 1660, 1.35, HIVES[3], 2),
        *laptop_stand(175, 1600),
        *bees(rng, 1000, 1240, 5, 70),
    ]
    return {
        "layer-1-sky": svg("apiary: sky", sky),
        "layer-2-far": svg("apiary: hills, trees, the house", far),
        "layer-3-apiary": svg("apiary: meadow, path, hive rows, monitors", apiary_layer),
        "layer-4-near": svg("apiary: front hive, laptop stand, flowers", near),
    }


# --- rooms (T49) --------------------------------------------------------------------------

FLOOR_Y = 1180  # where the back wall meets the floor; the heroes stand below it


def room(wall: str, wall_shade: str, floor: str, floor_shade: str) -> list[str]:
    """Back wall, skirting board and floor, edge to edge."""
    return [
        rect(0, 0, W, FLOOR_Y, wall, 0),
        rect(0, 0, W, 120, wall_shade, 0),
        rect(-10, FLOOR_Y, W + 20, H - FLOOR_Y + 10, floor, LINE),
        rect(-10, FLOOR_Y + 260, W + 20, H - FLOOR_Y, floor_shade, 0),
        rect(-10, FLOOR_Y - 26, W + 20, 26, WOOD_SHADE, LINE),
    ]


def window(x: float, y: float, w: float, h: float) -> list[str]:
    """A window onto the apiary: sky, a hill, two hives, the frame and its cross."""
    return [
        rect(x - 14, y - 14, w + 28, h + 28, WOOD, LINE),
        rect(x, y, w, h, SKY, LINE),
        path(
            f"M{x},{y + h * 0.62} Q{x + w * 0.5},{y + h * 0.45} {x + w},{y + h * 0.6} "
            f"L{x + w},{y + h} L{x},{y + h} Z",
            HILL_FAR,
            0,
        ),  # fmt: skip
        *hive(x + w * 0.28, y + h * 0.9, 0.3, HIVES[0], 2),
        *hive(x + w * 0.7, y + h * 0.88, 0.28, HIVES[1], 2),
        rect(x + w / 2 - 6, y, 12, h, WOOD, LINE * 0.7),
        rect(x, y + h * 0.42 - 6, w, 12, WOOD, LINE * 0.7),
        rect(x - 24, y + h + 8, w + 48, 18, WOOD_SHADE, LINE),
    ]


def screen(x: float, y: float, w: float, h: float, show: str, rng: random.Random) -> list[str]:
    """A monitor's face: the steel frame, the dark screen, its glow and what it shows:
    `chart` (a line), `table` (rows, one picked out in pink), `code` (indented lines),
    `gauge` (temperature and humidity bars), `cam` (the apiary seen by a camera)."""
    pad = max(8.0, w * 0.06)
    ix, iy, iw, ih = x + pad, y + pad, w - 2 * pad, h - 2 * pad
    out = [rect(x, y, w, h, STEEL, LINE, 8), rect(ix, iy, iw, ih, SCREEN, 0, 4)]
    if show == "chart":
        pts = [f"{_f(ix + iw * i / 7)},{_f(iy + ih * rng.uniform(0.25, 0.8))}" for i in range(8)]
        out.append(stroke("M" + " L".join(pts), max(3.0, w * 0.025), CYAN))
    elif show == "table":
        rows = 6
        for r in range(rows):
            ry = iy + ih * (r + 0.6) / rows
            colour = PINK if r == 2 else (CYAN if r == 0 else "#ffffff")
            out.append(stroke(f"M{_f(ix + iw * 0.06)},{_f(ry)} h{_f(iw * 0.18)}", 4, colour))
            out.append(stroke(f"M{_f(ix + iw * 0.32)},{_f(ry)} h{_f(iw * rng.uniform(0.3, 0.6))}",
                              4, colour))  # fmt: skip
    elif show == "code":
        for r in range(7):
            ry = iy + ih * (r + 0.7) / 7.5
            indent = [0, 1, 1, 2, 2, 1, 0][r] * iw * 0.08
            colour = [CYAN, "#ffffff", CYAN, PINK, "#ffffff", CYAN, "#ffffff"][r]
            out.append(stroke(f"M{_f(ix + iw * 0.06 + indent)},{_f(ry)} "
                              f"h{_f(iw * rng.uniform(0.25, 0.55))}", 4, colour))  # fmt: skip
    elif show == "gauge":
        for k, (level, colour) in enumerate([(0.35, CYAN), (0.75, "#ffffff")]):
            bx = ix + iw * (0.18 + k * 0.42)
            out.append(rect(bx, iy + ih * 0.15, iw * 0.22, ih * 0.7, SCREEN_SHADE, 3, 4))
            fill_h = ih * 0.7 * level
            out.append(rect(bx, iy + ih * 0.85 - fill_h, iw * 0.22, fill_h, colour, 0, 4))
    elif show == "cam":
        out.append(rect(ix, iy, iw, ih, "#6fae6a", 0, 4))
        out.append(rect(ix, iy, iw, ih * 0.45, SKY, 0, 4))
        for k in range(3):
            out += hive(ix + iw * (0.22 + k * 0.28), iy + ih * 0.9, iw / 560, HIVES[k], 2)
        out.append(ellipse(ix + iw * 0.9, iy + ih * 0.12, 6, 6, "#e54b4b", 0))
    out.append(f'<rect x="{_f(ix)}" y="{_f(iy)}" width="{_f(iw)}" height="{_f(ih)}"'
               f' fill="{CYAN}" fill-opacity="0.10"/>')  # fmt: skip
    return out


def desk(x: float, top: float, w: float, floor: float, colour: str = WOOD) -> list[str]:
    """A table seen from the front: a thick top and two legs to the floor."""
    return [
        rect(x + 20, top + 20, 22, floor - top - 20, WOOD_SHADE, LINE),
        rect(x + w - 42, top + 20, 22, floor - top - 20, WOOD_SHADE, LINE),
        rect(x, top, w, 30, colour, LINE, 4),
    ]


def jar(x: float, bottom: float, s: float = 1.0) -> list[str]:
    """A jar of honey with a lid."""
    return [
        rect(x - 20 * s, bottom - 48 * s, 40 * s, 48 * s, AMBER, LINE * 0.6, 8 * s),
        rect(x - 22 * s, bottom - 58 * s, 44 * s, 12 * s, "#c7cdd3", LINE * 0.6, 3 * s),
        rect(x - 12 * s, bottom - 38 * s, 7 * s, 24 * s, "#f6cf7a", 0, 3 * s),
    ]


def shelf(x: float, y: float, w: float) -> list[str]:
    return [
        rect(x, y, w, 16, WOOD, LINE),
        path(f"M{x + 20},{y + 16} l0,30 l30,-30 Z", WOOD_SHADE, LINE * 0.6),
        path(f"M{x + w - 20},{y + 16} l0,30 l-30,-30 Z", WOOD_SHADE, LINE * 0.6),
    ]


def lamp(x: float, y: float) -> list[str]:
    """A bulb on a cord from the ceiling, its warm light."""
    return [
        stroke(f"M{x},0 V{y - 30}", 4),
        f'<circle cx="{x}" cy="{y}" r="120" fill="#ffe9a8" fill-opacity="0.18"/>',
        rect(x - 16, y - 34, 32, 16, STEEL, 3, 3),
        ellipse(x, y, 22, 24, "#ffe9a8", 4),
    ]


def queen_lab() -> dict[str, str]:
    """Лабораторія матковивідника: insemination stand under a microscope, incubators with
    displays, a monitor with queen records."""
    rng = random.Random(491)
    lab_wall, lab_shade = "#e3efe8", "#d0e2d8"
    back = [
        *room(lab_wall, lab_shade, "#d3d9d6", "#c3cac7"),
        *[
            stroke(f"M{x},{FLOOR_Y + 4} L{x * 1.9 - 513},{H}", 3, "#b6bdb9")
            for x in range(60, 1080, 160)
        ],  # fmt: skip
        *window(70, 300, 300, 330),
        *screen(470, 300, 520, 330, "table", rng),
        *shelf(470, 690, 520),
    ]
    for k in range(6):  # queen cages on the shelf: small boxes with a mesh
        bx = 500 + k * 80
        back += [rect(bx, 646, 56, 44, "#e6c28f", 4, 3), rect(bx + 10, 656, 36, 24, "#f7f1e1", 2)]
    furniture = [
        *desk(40, 1000, 1000, FLOOR_Y + 40, "#f2f4f3"),
        # the incubator: a white cabinet, a glass door with queen cells, a display
        rect(760, 700, 250, 300, "#f7f9f8", LINE, 10),
        shade(960, 712, 40, 276),
        rect(785, 730, 160, 210, "#cfe9ee", LINE * 0.7, 6),
        *screen(800, 950, 130, 46, "gauge", rng),
    ]
    for r in range(3):
        for c in range(4):
            cx, cy = 808 + c * 38, 760 + r * 62
            furniture.append(path(f"M{cx},{cy} q14,40 28,0 Z", AMBER, 3))
    # the insemination stand: a stereo microscope on its base, two holder arms, a lamp
    furniture += [
        rect(180, 960, 280, 40, STEEL, LINE, 6),
        rect(300, 760, 34, 200, STEEL, LINE, 6),
        path("M250,770 l130,-30 l20,40 l-130,30 Z", "#e9ecef", LINE),
        rect(262, 700, 26, 70, STEEL, LINE * 0.8, 6),
        rect(296, 692, 26, 70, STEEL, LINE * 0.8, 6),
        rect(270, 850, 40, 60, "#e9ecef", LINE * 0.8, 6),
        stroke("M200,930 q40,-60 90,-40", LINE, STEEL),
        stroke("M440,930 q-40,-70 -120,-50", LINE, STEEL),
        rect(316, 868, 8, 30, AMBER, 2),
        ellipse(560, 980, 40, 18, "#f7f1e1", LINE * 0.8),
        *jar(640, 1000, 0.9),
    ]
    near = [
        rect(820, 1500, 160, 26, "#f2f4f3", LINE, 8),
        rect(888, 1526, 24, 300, STEEL, LINE),
        path("M820,1840 l160,0 l-40,-30 l-80,0 Z", STEEL_SHADE, LINE),
        path("M60,1880 l120,0 l-20,-140 l-80,0 Z", "#c98e63", LINE),
        ellipse(120, 1700, 90, 70, TREE, LINE),
        path("M70,1700 q50,40 110,-10", TREE_SHADE, 0),
    ]
    return {
        "layer-1-room": svg("queen-lab: walls, window, records monitor", back),
        "layer-2-benches": svg("queen-lab: bench, microscope stand, incubator", furniture),
        "layer-3-near": svg("queen-lab: stool, a plant", near),
    }


def wintering_cellar() -> dict[str, str]:
    """Зимівник: a cellar, wintering hives on racks, ventilation ducts, a climate-control
    panel with a screen."""
    rng = random.Random(492)
    stone, stone_shade = "#9b9086", "#857b72"
    back = [*room(stone, stone_shade, "#8d7a62", "#7c6a54")]
    for row in range(14):  # brick courses
        y = 140 + row * 75
        back.append(stroke(f"M0,{y} H{W}", 3, stone_shade))
        for k in range(8):
            x = (k * 150 + (75 if row % 2 else 0)) % (W + 75)
            back.append(stroke(f"M{x},{y} v75", 3, stone_shade))
    back += [
        path(f"M0,0 H{W} V170 Q{W / 2},40 0,170 Z", "#6f655d", LINE),  # the vault
        # ventilation: a duct along the vault, down to a grille
        rect(-10, 210, 760, 70, "#b9c0c7", LINE, 30),
        rect(690, 210, 70, 330, "#b9c0c7", LINE, 30),
        rect(670, 540, 110, 80, "#a7afb7", LINE, 8),
        *[stroke(f"M684,{556 + k * 16} h82", 3) for k in range(4)],
        # the climate-control panel with its screen
        rect(830, 560, 200, 300, "#d9dde1", LINE, 10),
        *screen(848, 580, 164, 150, "gauge", rng),
        ellipse(880, 790, 16, 16, CYAN, 4),
        ellipse(930, 790, 16, 16, "#7fd16b", 4),
        rect(960, 778, 50, 24, STEEL, 3, 4),
        *lamp(430, 470),
    ]
    racks = []
    for x0, colours in ((30, (0, 1, 2)), (470, (3, 4, 5))):
        for tier, base in enumerate((880, 1140)):
            racks += [rect(x0, base, 330, 24, WOOD, LINE)]
            for k in range(2):
                racks += hive(x0 + 85 + k * 165, base, 0.85, HIVES[colours[(k + tier) % 3]], 2)
        racks += [rect(x0 - 6, 600, 24, 600, WOOD_SHADE, LINE),
                  rect(x0 + 312, 600, 24, 600, WOOD_SHADE, LINE)]  # fmt: skip
    near = [
        # the cellar steps coming down at the front left
        path("M-10,1560 H260 V1640 H160 V1720 H60 V1800 H-10 Z", "#7a6650", LINE),
        stroke("M-10,1640 H160 M-10,1720 H60", LINE * 0.6),
        path("M820,1880 l150,0 l-20,-150 l-110,0 Z", STEEL, LINE),
        ellipse(895, 1730, 55, 12, "#b9c0c7", LINE * 0.8),
    ]
    return {
        "layer-1-room": svg("wintering-cellar: walls, vault, duct, climate panel, lamp", back),
        "layer-2-racks": svg("wintering-cellar: racks with wintering hives", racks),
        "layer-3-near": svg("wintering-cellar: steps, a bucket", near),
    }


def workshop() -> dict[str, str]:
    """Пасічна майстерня: machines, new boxes and frames, a computer driving a machine."""
    rng = random.Random(493)
    planks, planks_shade = "#d9b48a", "#c79f74"
    back = [*room(planks, planks_shade, "#b8b2a8", "#a8a298")]
    back += [stroke(f"M{x},120 V{FLOOR_Y - 26}", 3, planks_shade) for x in range(90, W, 120)]
    back += [
        *window(660, 260, 320, 300),
        # pegboard with tools
        rect(60, 300, 500, 330, "#e8d3b0", LINE, 6),
        *[
            ellipse(90 + c * 40, 325 + r * 40, 3, 3, planks_shade, 0)
            for r in range(8)
            for c in range(12)
        ],  # fmt: skip
        path("M110,360 h130 l-20,60 h-110 Z", "#c7cdd3", LINE * 0.7),  # saw blade
        rect(100, 360, 40, 60, "#c0392b", LINE * 0.7, 8),
        rect(300, 350, 16, 120, WOOD, LINE * 0.7),  # hammer
        rect(270, 340, 76, 30, STEEL, LINE * 0.7, 4),
        rect(400, 350, 20, 140, AMBER, LINE * 0.7, 6),  # screwdriver
        rect(406, 490, 8, 70, "#c7cdd3", LINE * 0.5),
        ellipse(490, 420, 40, 40, "none", LINE),  # coil of cable
    ]
    raw = "#e6c28f"
    bench = [
        # the CNC router on its table: a gantry over a frame being cut, driven by the computer
        *desk(40, 960, 560, FLOOR_Y + 40),
        rect(80, 900, 480, 60, "#c7cdd3", LINE, 6),
        rect(110, 700, 30, 200, STEEL, LINE),
        rect(500, 700, 30, 200, STEEL, LINE),
        rect(100, 690, 440, 40, STEEL, LINE, 6),
        rect(300, 730, 50, 110, "#e9ecef", LINE, 6),
        rect(318, 840, 14, 40, "#c7cdd3", LINE * 0.7),
        rect(180, 880, 280, 24, raw, LINE * 0.8),
        stroke("M330,880 l-20,-12 M330,880 l25,-14 M330,880 l5,-22", 3, AMBER),
        stroke("M560,730 C620,760 640,880 700,880", 5, STEEL),
        # the computer on a desk at the right
        *desk(660, 960, 380, FLOOR_Y + 40),
        *screen(700, 700, 300, 210, "code", rng),
        rect(830, 910, 40, 50, STEEL, LINE),
        rect(720, 940, 220, 20, "#9aa3ab", LINE * 0.7, 4),
    ]
    near = []
    for k, y in enumerate((1560, 1460, 1360)):  # a stack of new hive boxes, bare wood
        near += [rect(780 - k * 6, y, 240, 100, raw, LINE), shade(984 - k * 6, y, 36, 100),
                 rect(870 - k * 6, y + 34, 60, 14, WOOD_SHADE, LINE * 0.6, 4)]  # fmt: skip
    for k in range(3):  # new frames leaning on the wall: a top bar, two sides, the gap
        fx = 70 + k * 70
        near += [
            path(f"M{fx},1880 l60,-280 l150,0 l-60,280 Z", raw, LINE * 0.8),
            path(f"M{fx + 22},1866 l52,-244 l110,0 l-52,244 Z", "#a8a298", LINE * 0.6),
        ]
    near += [
        rect(780, 1660, 240, 20, WOOD_SHADE, LINE),
        *[
            stroke(f"M{x},1890 q10,-14 20,0 q10,14 20,0", 3, AMBER) for x in (380, 470, 560, 640)
        ],  # fmt: skip
    ]
    return {
        "layer-1-room": svg("workshop: plank walls, window, pegboard with tools", back),
        "layer-2-machines": svg("workshop: CNC router, the computer that drives it", bench),
        "layer-3-near": svg("workshop: new hive boxes, frames, shavings", near),
    }


def teapot(x: float, bottom: float) -> list[str]:
    """A teapot of herbal tea (never coffee), a cup and a sprig of mint beside it."""
    return [
        ellipse(x, bottom - 45, 60, 45, "#f7f1e1", LINE),
        rect(x - 34, bottom - 100, 68, 18, "#f7f1e1", LINE, 8),
        ellipse(x, bottom - 108, 10, 8, AMBER, LINE * 0.6),
        stroke(f"M{x + 56},{bottom - 60} q40,-10 46,-40", LINE * 1.4),
        stroke(f"M{x - 56},{bottom - 70} q-34,10 -20,40", LINE * 1.2),
        path(f"M{x - 30},{bottom - 50} q30,20 60,0", "#7fb86a", 0),
        rect(x + 90, bottom - 40, 44, 40, "#f7f1e1", LINE, 6),
        rect(x + 94, bottom - 36, 36, 10, "#b9d98e", 0, 3),
        path(f"M{x + 150},{bottom} q10,-30 30,-34 q-4,20 -30,34 Z", "#7fb86a", LINE * 0.5),
    ]


def laptop(x: float, bottom: float, show: str, rng: random.Random) -> list[str]:
    """An open laptop standing on a table, its back half the screen."""
    return [
        *screen(x - 120, bottom - 190, 240, 170, show, rng),
        path(f"M{x - 150},{bottom} l300,0 l-24,-22 l-252,0 Z", "#9aa3ab", LINE),
    ]


def rushnyk(x: float, y: float, w: float, h: float) -> list[str]:
    """An embroidered towel: white linen, red and black bands of the cross-stitch."""
    out = [rect(x, y, w, h, "#fbf8f0", LINE * 0.7, 2)]
    for band in (0.12, 0.82):
        by = y + h * band
        out.append(rect(x + 4, by, w - 8, h * 0.06, "#c0392b", 0))
        out += [stroke(f"M{_f(x + 10 + k * 16)},{_f(by + h * 0.075)} l8,-8 l8,8", 2.5)
                for k in range(int((w - 20) / 16))]  # fmt: skip
    return out


def veranda() -> dict[str, str]:
    """Веранда біля хати: a view of the apiary, a table with herbal tea and honey, a laptop."""
    rng = random.Random(494)
    view = [
        rect(0, 0, W, H, SKY, 0),
        ellipse(W / 2, 900, 900, 300, SKY_LIGHT, 0),
        *cloud(300, 300, 0.8),
        path(f"M-20,900 C300,820 700,860 1100,800 L1100,{H} L-20,{H} Z", MEADOW, 4),
        *tree(140, 880, 0.7),
        *tree(960, 840, 0.6),
    ]
    for k, x in enumerate((260, 400, 540, 680, 820)):
        view += hive(x, 960, 0.5, HIVES[k], 2)
    view += monitor_post(620, 980, 0.5, rng)
    porch = [
        # the roof edge with its fringe of carved boards, two posts, the railing, the floor
        rect(-10, 0, W + 20, 140, ROOF, LINE),
        *[path(f"M{x},140 l30,40 l30,-40 Z", WOOD, LINE * 0.6) for x in range(0, W, 60)],
        rect(30, 140, 50, 1200, WOOD, LINE),
        rect(1000, 140, 50, 1200, WOOD, LINE),
        rect(-10, 1040, W + 20, 30, WOOD, LINE),
        *[rect(x, 1070, 24, 200, WOOD_SHADE, LINE * 0.7) for x in range(100, 1000, 70)],
        rect(-10, 1270, W + 20, H - 1270 + 10, "#c79f74", LINE),
        *[stroke(f"M-10,{y} H{W + 10}", 3, "#b08a60") for y in range(1330, H, 80)],
        *rushnyk(860, 180, 110, 300),
    ]
    table = [
        *desk(220, 1390, 640, 1760),
        rect(220, 1376, 640, 20, "#fbf8f0", LINE * 0.6, 4),  # a linen cloth
        *teapot(360, 1376),
        *jar(560, 1376, 1.1),
        *jar(620, 1376, 0.9),
        *laptop(740, 1376, "chart", rng),
    ]
    return {
        "layer-1-view": svg("veranda: sky, meadow, the apiary below", view),
        "layer-2-porch": svg("veranda: roof edge, posts, railing, floor, a towel", porch),
        "layer-3-table": svg("veranda: table with herbal tea, honey, a laptop", table),
    }


def fair() -> dict[str, str]:
    """Ярмарок: a honey stall, jars and handmade goods, a tablet as the till."""
    rng = random.Random(495)
    square = [
        rect(0, 0, W, H, SKY, 0),
        ellipse(W / 2, 900, 900, 300, SKY_LIGHT, 0),
        *cloud(780, 260, 0.8),
        path(f"M-20,980 L1100,980 L1100,{H} L-20,{H} Z", PATH, 4),
        rect(-20, 1300, W + 40, H, PATH_SHADE, 0),
        *tree(80, 960, 0.7),
        *tree(1000, 950, 0.65),
    ]
    for k, x in enumerate((240, 520, 800)):  # other stalls far off
        colour = ["#c0392b", "#5e9c55", "#3b5c8c"][k]
        square += [rect(x - 90, 860, 180, 120, "#e6c28f", 4),
                   path(f"M{x - 110},870 l220,0 l-30,-50 l-160,0 Z", colour, 4)]  # fmt: skip
    flags = " ".join(f"M{x},640 l30,0 l-15,36 Z" for x in range(-10, W, 60))
    square += [stroke(f"M-10,640 Q{W / 2},700 {W + 10},640", 3),
               path(flags, AMBER, 3)]  # fmt: skip
    stall = [
        # posts, the striped awning in honey and cyan, the counter with jars
        rect(60, 760, 34, 780, WOOD, LINE),
        rect(986, 760, 34, 780, WOOD, LINE),
        *[
            path(
                f"M{x},800 l135,0 l0,120 q-34,30 -68,0 q-34,30 -67,0 Z",
                AMBER if k % 2 == 0 else CYAN,
                LINE,
            )
            for k, x in enumerate(range(20, 1060, 135))
        ],  # fmt: skip
        rect(30, 760, 1020, 44, WOOD_SHADE, LINE),
        rect(90, 1240, 900, 300, "#e6c28f", LINE),
        shade(90, 1240, 900, 40),
        rect(70, 1210, 940, 34, WOOD, LINE),
        *rushnyk(150, 1260, 120, 260),
        *rushnyk(810, 1260, 120, 260),
        rect(380, 1300, 320, 160, "#fbf8f0", LINE * 0.6, 4),
    ]
    for row, (count, y) in enumerate(((6, 1210), (5, 1152), (4, 1094), (3, 1036))):
        for k in range(count):
            stall += jar(270 + row * 26 + k * 52, y, 1.0)
    stall += [
        # candles of wax and a wicker basket
        *[rect(x, 1150, 22, 60, "#f6e7b0", LINE * 0.6, 3) for x in (650, 682, 714)],
        *[stroke(f"M{x + 11},1150 v-12", 3) for x in (650, 682, 714)],
        ellipse(860, 1170, 90, 40, "#c79f74", LINE),
        *[stroke(f"M{x},1140 q10,30 0,60", 3, WOOD_SHADE) for x in range(790, 940, 22)],
        # the tablet till on its stand
        rect(560, 1080, 16, 130, STEEL, LINE),
        *screen(490, 940, 160, 140, "table", rng),
    ]
    return {
        "layer-1-square": svg("fair: sky, the square, stalls and flags far off", square),
        "layer-2-stall": svg(
            "fair: the honey stall, jars, towels, candles, the tablet till", stall
        ),
    }


def hut() -> dict[str, str]:
    """Хата (redrawn): whitewashed walls, the stove, a window, honey on the shelf, a table
    with a laptop and herbal tea."""
    rng = random.Random(496)
    back = [
        *room(WALL, WALL_SHADE, "#b48a5f", "#9f784f"),
        rect(-10, 0, W + 20, 70, WOOD, LINE),  # the ceiling beam
        *window(110, 300, 300, 360),
        *rushnyk(460, 280, 90, 380),
        *shelf(620, 520, 380),
        *jar(670, 520), *jar(730, 520), *jar(790, 520, 0.9),
        rect(850, 470, 50, 50, "#7fb86a", LINE * 0.6, 6),
        rect(920, 455, 50, 65, "#e8b88a", LINE * 0.6, 6),
        # the stove: a white piч with a blue trim and its fire door
        rect(640, 760, 400, 440, "#fbf8f0", LINE, 10),
        rect(640, 760, 400, 30, "#5b8fc9", LINE * 0.8),
        rect(760, 960, 150, 120, "#3a2a1e", LINE, 60),
        path("M790,1080 q30,-60 50,-40 q20,-50 40,40 Z", AMBER, 0),
    ]  # fmt: skip
    table = [
        *desk(80, 1400, 700, 1780),
        *laptop(300, 1400, "code", rng),
        *teapot(560, 1400),
        rect(-10, 1600, 160, 40, WOOD, LINE),  # the bench at the front
        rect(20, 1640, 24, 260, WOOD_SHADE, LINE),
    ]
    return {
        "layer-1-room": svg("hut: walls, window, towel, honey shelf, the stove", back),
        "layer-2-table": svg("hut: table with a laptop and herbal tea, a bench", table),
    }


def den() -> dict[str, str]:
    """Барліг Медунка (redrawn): a cave in the forest, a straw bed, honey jars, a tablet
    with the apiary camera he watches."""
    rng = random.Random(497)
    rock, rock_shade = "#8a7a6a", "#74665a"
    outside = [
        rect(0, 0, W, H, SKY, 0),
        path(f"M-20,900 C300,840 700,880 1100,820 L1100,{H} L-20,{H} Z", MEADOW, 4),
        *tree(300, 900, 0.9), *tree(650, 880, 1.0), *tree(900, 920, 0.8),
    ]  # fmt: skip
    cave = [
        # the cave walls round an opening onto the forest
        shape("path", rock, LINE, fill_rule="evenodd",
              d=f"M-10,-10 H{W + 10} V{H + 10} H-10 Z M220,1200 C200,700 380,420 600,420 "
              f"C820,420 960,700 930,1200 Z"),  # fmt: skip
        path(f"M-10,-10 H{W + 10} V180 Q{W / 2},60 -10,240 Z", rock_shade, 0),
        *[ellipse(x, y, r * 1.4, r, rock_shade, LINE * 0.5)
          for x, y, r in ((120, 500, 40), (980, 380, 50), (90, 1000, 30), (1010, 900, 36))],
        rect(-10, 1200, W + 20, H - 1190, "#7a6650", LINE),
        rect(-10, 1460, W + 20, H, "#6c5a46", 0),
        # a string of small cyan lights along the edge of the opening
        stroke("M260,1000 C250,640 420,480 600,470 C780,480 920,640 900,1000", 3),
        *[ellipse(x, y, 7, 7, CYAN, 2) for x, y in
          ((268, 880), (300, 720), (380, 590), (480, 510), (600, 476), (720, 510),
           (820, 590), (880, 720), (896, 880))],
    ]  # fmt: skip
    nest = [
        # the straw bed, a pillow, a pile of honey jars, the tablet on a stump
        ellipse(330, 1560, 300, 90, "#e9c46a", LINE),
        *[stroke(f"M{x},1530 l40,-20", 3, "#c9a04a") for x in range(80, 580, 45)],
        ellipse(160, 1500, 90, 50, "#3fd0e0", LINE),
        *jar(760, 1600, 1.4), *jar(830, 1600, 1.2), *jar(795, 1530, 1.2),
        rect(860, 1500, 160, 200, WOOD, LINE, 10),
        ellipse(940, 1500, 80, 22, "#c79f74", LINE),
        *screen(860, 1300, 170, 180, "cam", rng),
        rect(930, 1478, 30, 24, STEEL, LINE * 0.6),
    ]  # fmt: skip
    return {
        "layer-1-forest": svg("den: the forest seen through the opening", outside),
        "layer-2-cave": svg("den: cave walls, the floor, a string of lights", cave),
        "layer-3-nest": svg("den: straw bed, honey jars, the tablet with the apiary camera", nest),
    }


SCENES: dict[str, Callable[[], dict[str, str]]] = {
    "apiary": apiary,
    "queen-lab": queen_lab,
    "wintering-cellar": wintering_cellar,
    "workshop": workshop,
    "veranda": veranda,
    "fair": fair,
    "hut": hut,
    "den": den,
}


def flatten(folder: Path, layers: dict[str, str]) -> None:
    """`still.png`: the layers drawn over each other in one SVG, 1080 x 1920 (cairosvg)."""
    import cairosvg

    bodies = [text.split("\n", 1)[1].rsplit("</svg>", 1)[0] for text in layers.values()]
    whole = svg("flattened", bodies)
    cairosvg.svg2png(bytestring=whole.encode(), write_to=str(folder / "still.png"))


def write(scene: str) -> Path:
    folder = OUT / scene
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("layer-*.svg"):
        old.unlink()
    layers = SCENES[scene]()
    for name, text in layers.items():
        (folder / f"{name}.svg").write_text(text, encoding="utf-8")
    flatten(folder, layers)
    return folder


def main(argv: list[str]) -> int:
    for scene in argv or list(SCENES):
        print(f"{scene}: {write(scene)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
