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


SCENES: dict[str, Callable[[], dict[str, str]]] = {"apiary": apiary}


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
