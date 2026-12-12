# ruff: noqa: E501
"""The drawn heroes (spec F8, ADR 013, docs/art/drawn-style.md; T45 Пилип, T46 Бзинька, T47 the others).

    uv run --with cairosvg python tools/drawn_heroes.py           # characters/drawn/<id>[-side|-back].svg
    uv run --with cairosvg python tools/drawn_heroes.py --sheet   # also art/drawn/sheets/<id>.png

Drawn in code as flat vector shapes in Hivewood's manner (its `tools/drawn_humans.py`): the
canvas 300 x 400 with the feet on y = 398, the part ids back to front (leg-back, arm-back,
body, head, leg-front, arm-front), the legs cut at the knee into `shin-back` / `shin-front`
so a movement bends them (sit), one warm brown outline of 3 units, flat fills with one shade
tone. Pylyp keeps the marks of his classic SVG (straw hat with the red-black band, the cyan
veil, the pink cyber monocle, the grey sweater with the knitted front); his face is drawn from
his photo, which stays outside git (~/.local/share/beekeeper/reference/). Бзинька flies: no
legs, a ground shadow, both wings behind her body turning round their roots, her visor, LED
antennae and headset mic in `head`. Медунко, Сірий and Колючка (T47) keep the marks and colours
of their classic SVGs: the bear biggest with his nightcap and scarf, the wolf with his cap, his
tail on its own loop and the postbag in his back hand, the hedgehog on four legs (assembly's
quadruped) with honey-tipped spines and the cyan honeycomb badge. The joints here are the ones in
`characters/drawn/rig.drawn.yaml`; a test holds the two together. No randomness.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEROES = ROOT / "characters/drawn"
SHEETS = ROOT / "art/drawn/sheets"
LINE = "#3a2a1e"
ST = f'stroke="{LINE}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"'
SKIN, SKIN_SHADE = "#e8b88a", "#c98e63"
CYAN, PINK = "#3fd0e0", "#e86aa6"

# Pylyp's own colours, from characters/pylyp.svg; the moustache from his photo.
SWEATER, SWEATER_SHADE = "#8f939c", "#7f838c"
KNIT, KNIT_SHADE = "#4b4d55", "#5d6069"
COLLAR, COLLAR_SHADE = "#c7d0dc", "#aeb8c6"
TROUSERS, TROUSERS_SHADE = "#2d3142", "#23263a"
SHOE, SHOE_SHADE = "#4a3c34", "#33291f"
STRAW, STRAW_SHADE = "#e5d19a", "#cfb878"
BAND_RED, BAND_BLACK = "#c8202e", "#1a1a1e"
GREY, GREY_SHADE = "#d7d8d3", "#a9aaa5"  # his hair and moustache
COLOURS = {
    "sweater": SWEATER,
    "knit": KNIT,
    "collar": COLLAR,
    "trousers": TROUSERS,
    "shoes": SHOE,
    "straw": STRAW,
    "band": [BAND_RED, BAND_BLACK],
    "veil": CYAN,
    "monocle": PINK,
    "hair": GREY,
}

# Pylyp's skeleton, front view (canvas units): about 340 tall from the feet to the hat.
NECK = (150, 160)
SY, SW = 190, 40  # shoulder height, half distance of the shoulders
HY, HX = 282, 18  # hip height, half distance of the hips
KNEE, YA = 332, 372  # knee height, where the trousers end
ARM = 74
HEAD = (150, 116, 40, 44)  # centre x, y, radius x, y of the face
HAT_TOP = 56
SIDE_X = (159, 147)  # hip x of the front and the back leg in the side view
SIDE_SH = 150  # shoulder x in the side view


def f(n: float) -> str:
    return f"{n:g}"


def joints(view: str) -> dict:
    """The rig points of a view: `neck`, the shoulders `front` / `back`, each leg's hip and knee."""
    side = view == "side"
    fx, bx = (SIDE_SH, SIDE_SH) if side else (150 + SW, 150 - SW)
    lf, lb = SIDE_X if side else (150 + HX, 150 - HX)
    return {
        "neck": list(NECK),
        "front": [fx, SY],
        "back": [bx, SY],
        "legs": {
            "leg-front": {"hip": [lf, HY], "knee": [lf, KNEE]},
            "leg-back": {"hip": [lb, HY], "knee": [lb, KNEE]},
        },
    }


# ---- limbs, as Hivewood's walkers --------------------------------------------------------------


def shoe(x: float, toe: int) -> str:
    """A low shoe under a leg centred on x; `toe` is +1 (toe right), -1 (left), 0 (from behind)."""
    half, top = 12, YA - 20
    if toe == 0:
        path = (
            f"M{f(x - half)} {f(top)} L{f(x + half)} {f(top)} L{f(x + half + 3)} 392 "
            f"Q{f(x + half + 3)} 398 {f(x + half - 4)} 398 L{f(x - half + 4)} 398 "
            f"Q{f(x - half - 3)} 398 {f(x - half - 3)} 392 Z"
        )
    else:
        o = lambda dx: x + toe * dx  # noqa: E731
        path = (
            f"M{f(o(-half))} {f(top)} L{f(o(half))} {f(top)} L{f(o(half))} {f(YA)} "
            f"L{f(o(half + 14))} {f(YA + 9)} Q{f(o(half + 18))} 398 {f(o(half + 10))} 398 "
            f"L{f(o(-half - 2))} 398 Q{f(o(-half - 5))} 396 {f(o(-half - 3))} 388 L{f(o(-half - 1))} {f(YA)} Z"
        )
    return f'<path d="{path}" fill="{SHOE}"/><path d="M{f(x - half)} {f(top + 5)} L{f(x + half)} {f(top + 5)}" fill="none" stroke="{SHOE_SHADE}" stroke-width="1.5"/>'


def leg(x: float, toe: int, side: bool, cloth: str = TROUSERS) -> str:
    top = HY + 6  # under the sweater's hem, so the hem stays in front of both legs
    wt, wb = (24, 22) if side else (32, 26)
    return (
        f'<path d="M{f(x - wt / 2)} {f(top + 7)} Q{f(x - wt / 2)} {f(top)} {f(x - wt / 2 + 8)} {f(top)} '
        f"L{f(x + wt / 2 - 8)} {f(top)} Q{f(x + wt / 2)} {f(top)} {f(x + wt / 2)} {f(top + 7)} "
        f'L{f(x + wb / 2)} {f(YA)} L{f(x - wb / 2)} {f(YA)} Z" fill="{cloth}"/>'
        f'<path d="M{f(x + wt / 6)} {f(top + 2)} L{f(x + wb / 6)} {f(YA)}" fill="none" stroke="{TROUSERS_SHADE}" stroke-width="1.5"/>'
        + shoe(x, toe)
    )


def arm(which: str, view: str, sleeve: str, hand: str) -> str:
    """`which` is 'front' (the viewer's right) or 'back'. Side view: a straight hanging arm."""
    j = joints(view)
    sx, sy = j[which]
    ln, p = ARM, 4
    if view == "side":
        sx += 0 if which == "front" else 2
        path = (
            f"M{f(sx - 12)} {f(sy - 10)} Q{f(sx - 22 - p)} {f(sy + 4)} {f(sx - 20 - p)} {f(sy + 30)} "
            f"L{f(sx - 18)} {f(sy + ln)} L{f(sx + 4)} {f(sy + ln)} L{f(sx + 6 + p)} {f(sy + 32)} "
            f"Q{f(sx + 10 + p)} {f(sy + 6)} {f(sx + 6)} {f(sy - 10)} Z"
        )
        cuff = f'<rect x="{f(sx - 19)}" y="{f(sy + ln - 6)}" width="24" height="9" rx="3" fill="{SWEATER_SHADE}" stroke-width="1.5"/>'
        hp = (
            f'<path d="M{f(sx - 18)} {f(sy + ln + 3)} L{f(sx + 4)} {f(sy + ln + 3)} Q{f(sx + 10)} {f(sy + ln + 17)} '
            f'{f(sx)} {f(sy + ln + 25)} Q{f(sx - 14)} {f(sy + ln + 27)} {f(sx - 18)} {f(sy + ln + 13)} Z" fill="{hand}"/>'
        )
        return f'<path d="{path}" fill="{sleeve}"/>{cuff}{hp}'
    o = 1 if which == "front" else -1
    path = (
        f"M{f(sx - 8 * o)} {f(sy - 10)} Q{f(sx + (14 + p) * o)} {f(sy - 12)} {f(sx + (19 + p) * o)} {f(sy + 16)} "
        f"L{f(sx + (21 + p) * o)} {f(sy + ln)} L{f(sx + 3 * o)} {f(sy + ln + 2)} L{f(sx - 2 * o)} {f(sy + 34)} "
        f"Q{f(sx - 6 * o)} {f(sy + 12)} {f(sx - 16 * o)} {f(sy + 2)} Z"
    )
    x1, x2 = sorted((sx + o, sx + (22 + p) * o))
    cuff = f'<rect x="{f(x1)}" y="{f(sy + ln - 5)}" width="{f(x2 - x1)}" height="9" rx="3" fill="{SWEATER_SHADE}" stroke-width="1.5"/>'
    hp = (
        f'<path d="M{f(sx + o)} {f(sy + ln + 4)} L{f(sx + (21 + p) * o)} {f(sy + ln + 5)} '
        f"Q{f(sx + (26 + p) * o)} {f(sy + ln + 20)} {f(sx + (16 + p) * o)} {f(sy + ln + 26)} "
        f'Q{f(sx + 6 * o)} {f(sy + ln + 28)} {f(sx + o)} {f(sy + ln + 18)} Z" fill="{hand}"/>'
    )
    return f'<path d="{path}" fill="{sleeve}"/>{cuff}{hp}'


def group(gid: str, content: str) -> str:
    return f'<g id="{gid}" {ST}>\n  {content}\n</g>\n'


# ---- the face ---------------------------------------------------------------------------------


def eyes(cx: float, y: float, gap: float) -> str:
    lx, rx = cx - gap, cx + gap
    open_ = "".join(
        f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="7" ry="6" fill="#fff"/><circle cx="{f(x + 1)}" cy="{f(y + 1)}" r="3.4" fill="{LINE}" stroke="none"/>'
        for x in (lx, rx)
    )
    closed = "".join(f'<path d="M{f(x - 7)} {f(y + 1)} Q{f(x)} {f(y + 7)} {f(x + 7)} {f(y + 1)}"/>' for x in (lx, rx))
    return f'<g id="eyes-open">{open_}</g>\n  <g id="eyes-closed" style="display:none" fill="none" stroke-width="3">{closed}</g>'


def mouths(cx: float, y: float, w: float = 10) -> str:
    """The three mouth shapes; `w` is half the width (narrower in profile)."""
    return (
        f'<g id="mouth-closed"><path d="M{f(cx - w)} {f(y)} Q{f(cx)} {f(y + 4)} {f(cx + w)} {f(y)}" fill="none" stroke-width="3"/></g>\n  '
        f'<g id="mouth-open" style="display:none"><ellipse cx="{f(cx)}" cy="{f(y + 2)}" rx="{f(w - 1)}" ry="6" fill="#6b1f1f"/></g>\n  '
        f'<g id="mouth-wide" style="display:none"><path d="M{f(cx - w - 3)} {f(y - 2)} Q{f(cx)} {f(y + 1)} {f(cx + w + 3)} {f(y - 2)} '
        f'Q{f(cx + w + 1)} {f(y + 18)} {f(cx)} {f(y + 18)} Q{f(cx - w - 1)} {f(y + 18)} {f(cx - w - 3)} {f(y - 2)} Z" fill="#6b1f1f"/>'
        f'<path d="M{f(cx - w + 3)} {f(y + 12)} Q{f(cx)} {f(y + 8)} {f(cx + w - 3)} {f(y + 12)} Q{f(cx)} {f(y + 17)} {f(cx - w + 3)} {f(y + 12)} Z" fill="#e06666" stroke="none"/></g>'
    )


def monocle(x: float, y: float, r: float = 12) -> str:
    """The pink cyber monocle over one eye, its antenna up and out."""
    return (
        f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{PINK}" fill-opacity=".15" stroke="{PINK}" stroke-width="3"/>'
        f'<path d="M{f(x + r * 0.7)} {f(y - r * 0.7)} L{f(x + r + 11)} {f(y - r - 12)}" fill="none" stroke="{PINK}" stroke-width="2"/>'
        f'<circle cx="{f(x + r + 12)}" cy="{f(y - r - 14)}" r="3" fill="{PINK}" stroke-width="1.5"/>'
    )


def hat(cx: float = 150) -> tuple[str, str]:
    """The straw hat with the red-black band: (behind the face: the brim's far half, in front)."""
    brim = f'<ellipse cx="{f(cx)}" cy="86" rx="70" ry="13" fill="{STRAW}"/>'
    crown = (
        f'<path d="M{f(cx - 38)} 86 Q{f(cx - 40)} {HAT_TOP + 2} {f(cx)} {HAT_TOP} Q{f(cx + 40)} {HAT_TOP + 2} {f(cx + 38)} 86 Q{f(cx)} 94 {f(cx - 38)} 86 Z" fill="{STRAW}"/>'
        f'<path d="M{f(cx - 39)} 72 Q{f(cx)} 78 {f(cx + 39)} 72 L{f(cx + 38)} 78 Q{f(cx)} 84 {f(cx - 38)} 78 Z" fill="{BAND_RED}" stroke-width="1.5"/>'
        f'<path d="M{f(cx - 38)} 78 Q{f(cx)} 84 {f(cx + 38)} 78 L{f(cx + 38)} 84 Q{f(cx)} 90 {f(cx - 38)} 84 Z" fill="{BAND_BLACK}" stroke-width="1.5"/>'
        f'<path d="M{f(cx - 60)} 92 Q{f(cx)} 104 {f(cx + 60)} 92 M{f(cx - 20)} 62 L{f(cx - 18)} 70 M{f(cx + 20)} 62 L{f(cx + 18)} 70" fill="none" stroke="{STRAW_SHADE}" stroke-width="1.5"/>'
    )
    return brim, crown


def veil(left: float = 82, right: float = 218) -> str:
    """The translucent cyan veil from the brim to the shoulders, a fine mesh in it."""
    mesh = " ".join(f"M{f(x)} 96 L{f(x + (2 if x < 150 else -2))} 178" for x in range(int(left) + 18, int(right) - 10, 24))
    return (
        f'<path d="M{f(left)} 90 L{f(left + 8)} 172 Q150 188 {f(right - 8)} 172 L{f(right)} 90" fill="{CYAN}" fill-opacity=".1" stroke="{CYAN}" stroke-opacity=".8" stroke-width="1.5"/>'
        f'<path d="{mesh} M{f(left + 3)} 120 Q150 128 {f(right - 3)} 120 M{f(left + 6)} 150 Q150 160 {f(right - 6)} 150" fill="none" stroke="{CYAN}" stroke-opacity=".3" stroke-width="1"/>'
    )


def head_front() -> str:
    cx, cy, rx, ry = HEAD
    brim, crown = hat()
    return (
        brim
        + "".join(f'<ellipse cx="{f(x)}" cy="{f(cy + 6)}" rx="8" ry="12" fill="{SKIN}"/>' for x in (cx - rx - 1, cx + rx + 1))
        + f'<path d="M{f(cx - rx)} {f(cy)} Q{f(cx - rx)} 76 150 74 Q{f(cx + rx)} 76 {f(cx + rx)} {f(cy)} '
        f'Q{f(cx + rx + 2)} {f(cy + ry - 4)} 150 {f(cy + ry)} Q{f(cx - rx - 2)} {f(cy + ry - 4)} {f(cx - rx)} {f(cy)} Z" fill="{SKIN}"/>'
        # short grey hair at the temples under the hat
        + f'<path d="M{f(cx - rx)} 90 Q{f(cx - rx - 4)} 108 {f(cx - rx + 2)} 122 L{f(cx - rx + 8)} 118 Q{f(cx - rx + 5)} 104 {f(cx - rx + 9)} 90 Z" fill="{GREY}"/>'
        f'<path d="M{f(cx + rx)} 90 Q{f(cx + rx + 4)} 108 {f(cx + rx - 2)} 122 L{f(cx + rx - 8)} 118 Q{f(cx + rx - 5)} 104 {f(cx + rx - 9)} 90 Z" fill="{GREY}"/>'
        + f'<path d="M123 101 Q134 94 145 100 M155 100 Q166 94 177 101" fill="none" stroke="{GREY_SHADE}" stroke-width="5"/>'
        + eyes(150, 112, 15)
        + f'<path d="M150 112 Q160 127 153 132 Q146 133 142 128" fill="{SKIN_SHADE}" stroke-width="1.5"/>'
        + mouths(150, 148)
        # the long grey moustache from his photo, the ends hanging past the corners of the mouth
        + f'<path d="M150 133 Q134 128 121 136 Q111 148 114 164 Q120 152 128 149 Q140 145 150 140 Q160 145 172 149 Q180 152 186 164 Q189 148 179 136 Q166 128 150 133 Z" fill="{GREY}"/>'
        f'<path d="M126 141 Q138 137 148 136 M152 136 Q162 137 174 141" fill="none" stroke="{GREY_SHADE}" stroke-width="1.5"/>'
        + monocle(165, 112)
        + crown
        + veil()
    )


def head_side() -> str:
    brim, crown = hat(148)
    return (
        brim
        + f'<path d="M114 112 Q112 76 148 74 Q186 76 188 106 L190 118 Q204 124 200 134 Q196 138 190 137 L190 146 '
        f'Q186 162 160 162 Q128 160 120 140 Q114 128 114 112 Z" fill="{SKIN}"/>'
        f'<path d="M112 92 Q106 112 116 132 L124 128 Q118 110 122 92 Z" fill="{GREY}"/>'
        f'<ellipse cx="140" cy="114" rx="9" ry="13" fill="{SKIN}"/><path d="M136 112 Q140 107 145 114 Q143 120 138 120" fill="none" stroke="{SKIN_SHADE}" stroke-width="1.5"/>'
        f'<g id="eyes-open"><ellipse cx="176" cy="110" rx="6" ry="6" fill="#fff"/><circle cx="179" cy="111" r="3.4" fill="{LINE}" stroke="none"/></g>\n  '
        f'<g id="eyes-closed" style="display:none" fill="none" stroke-width="3"><path d="M170 111 Q177 117 184 111"/></g>\n  '
        f'<path d="M166 99 Q177 93 188 99" fill="none" stroke="{GREY_SHADE}" stroke-width="5"/>'
        + mouths(184, 149, w=6)
        + f'<path d="M184 134 Q202 130 206 140 Q208 156 200 166 Q198 152 188 147 Q176 145 174 139 Q175 134 184 134 Z" fill="{GREY}"/>'
        + monocle(177, 110, 10)
        + crown
        + veil(84, 214)
    )


def head_back() -> str:
    cx, cy, rx, ry = HEAD
    brim, crown = hat()
    return (
        "".join(f'<ellipse cx="{f(x)}" cy="{f(cy + 6)}" rx="8" ry="12" fill="{SKIN}"/>' for x in (cx - rx - 1, cx + rx + 1))
        + f'<path d="M{f(cx - rx)} {f(cy)} Q{f(cx - rx)} 76 150 74 Q{f(cx + rx)} 76 {f(cx + rx)} {f(cy)} '
        f'Q{f(cx + rx + 2)} {f(cy + ry - 4)} 150 {f(cy + ry)} Q{f(cx - rx - 2)} {f(cy + ry - 4)} {f(cx - rx)} {f(cy)} Z" fill="{SKIN}"/>'
        # the grey fringe round the back of the bald head, at the height of the ears
        + f'<path d="M{f(cx - rx - 1)} 104 Q150 114 {f(cx + rx + 1)} 104 L{f(cx + rx)} 130 Q150 142 {f(cx - rx)} 130 Z" fill="{GREY}"/>'
        f'<path d="M{f(cx - rx + 6)} 116 Q150 126 {f(cx + rx - 6)} 116" fill="none" stroke="{GREY_SHADE}" stroke-width="1.5"/>'
        + f'<path d="M{f(cx - 20)} 146 Q150 154 {f(cx + 20)} 146" fill="none" stroke="{SKIN_SHADE}" stroke-width="1.5"/>'
        + brim
        + crown
        + veil()
    )


# ---- the torso --------------------------------------------------------------------------------


def knit(x0: float, x1: float, y0: float, y1: float) -> str:
    """Rows of knit stitches on the front panel: short slanted detail lines."""
    marks = []
    for y in range(int(y0) + 8, int(y1) - 4, 12):
        for x in range(int(x0) + 8, int(x1) - 4, 10):
            marks.append(f"M{x} {y} l3 4 l3 -4")
    return f'<path d="{" ".join(marks)}" fill="none" stroke="{KNIT_SHADE}" stroke-width="1.5"/>'


def torso(view: str) -> str:
    neck = f'<rect x="138" y="152" width="24" height="32" fill="{SKIN_SHADE}"/>'
    hem = lambda x0, x1: f'<path d="M{f(x0)} 280 L{f(x1)} 280 L{f(x1 + 1)} 292 L{f(x0 - 1)} 292 Z" fill="{SWEATER_SHADE}" stroke-width="2"/>'  # noqa: E731
    if view == "front":
        return (
            neck
            + f'<path d="M106 194 Q150 178 194 194 Q206 240 201 290 L99 290 Q94 240 106 194 Z" fill="{SWEATER}"/>'
            + f'<path d="M124 206 Q150 198 176 206 L179 282 L121 282 Z" fill="{KNIT}" stroke-width="2"/>'
            + knit(124, 176, 206, 280)
            + hem(99, 201)
            + f'<path d="M134 180 L150 202 L166 180 Q150 186 134 180 Z" fill="{COLLAR}"/>'
            f'<path d="M134 180 L143 200 L126 192 Z M166 180 L157 200 L174 192 Z" fill="{COLLAR_SHADE}" stroke-width="2"/>'
        )
    if view == "side":
        return (
            f'<rect x="140" y="150" width="22" height="34" fill="{SKIN_SHADE}"/>'
            + f'<path d="M122 192 Q150 178 178 190 Q194 214 190 250 Q192 272 188 290 L116 290 Q110 240 122 192 Z" fill="{SWEATER}"/>'
            + f'<path d="M170 198 Q186 216 184 250 Q186 270 182 282 L166 282 Q170 240 164 202 Z" fill="{KNIT}" stroke-width="2"/>'
            + knit(164, 184, 204, 280)
            + hem(116, 188)
            + f'<path d="M160 180 L176 194 L166 198 Z" fill="{COLLAR}" stroke-width="2"/>'
        )
    return (
        neck
        + f'<path d="M106 194 Q150 178 194 194 Q206 240 201 290 L99 290 Q94 240 106 194 Z" fill="{SWEATER}"/>'
        + f'<path d="M130 184 Q150 192 170 184 L168 192 Q150 198 132 192 Z" fill="{COLLAR}" stroke-width="2"/>'
        + f'<path d="M128 214 Q150 220 172 214 M122 250 Q150 256 178 250" fill="none" stroke="{SWEATER_SHADE}" stroke-width="1.5"/>'
        + hem(99, 201)
    )


# ---- Пилип ------------------------------------------------------------------------------------

NOTES = {
    "front": "Pylyp from his photo (kept outside git) and the marks of characters/pylyp.svg: round face, long grey moustache, straw hat with the red-black band, cyan veil, pink cyber monocle, grey sweater with the knitted front over a light collar, dark trousers.",
    "side": "The side view of pylyp.svg; looks right, mirrored to walk left.",
    "back": "The back view of pylyp.svg: the hat and veil, the grey fringe, the sweater's back.",
}
TITLES = {"front": "Пилип", "side": "Пилип, збоку", "back": "Пилип, ззаду"}


def pylyp(view: str) -> str:
    j = joints(view)
    side = view == "side"
    lf, lb = j["legs"]["leg-front"]["hip"][0], j["legs"]["leg-back"]["hip"][0]
    toe_b = -1 if view == "front" else (1 if side else 0)
    legb = leg(lb, toe_b, side, TROUSERS_SHADE if side else TROUSERS)
    legf = leg(lf, 1 if view != "back" else 0, side)
    head = {"front": head_front, "side": head_side, "back": head_back}[view]()
    body = (
        group("leg-back", legb)
        + group("arm-back", arm("back", view, SWEATER_SHADE, SKIN_SHADE))
        + group("body", torso(view))
        + group("head", head)
        + group("leg-front", legf)
        + group("arm-front", arm("front", view, SWEATER, SKIN))
    )
    sid = "pylyp" if view == "front" else f"pylyp-{view}"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" id="{sid}">\n'
        f"<title>{TITLES[view]} (drawn)</title>\n<!-- {NOTES[view]}\n     Parts as in docs/art/drawn-style.md; generated by tools/drawn_heroes.py. -->\n"
        f'<ellipse cx="150" cy="397" rx="{66 if not side else 60}" ry="6" fill="{LINE}" opacity=".22"/>\n\n'
        f"{body}</svg>\n"
    )
    return knees(svg, KNEE)


def knees(svg: str, y: float) -> str:
    """Cut each leg at the knee as Hivewood's `drawn_knees.py`: the thigh keeps `leg-<side>`, a
    copy clipped below the knee becomes `shin-<side>` right after it, so a movement bends it."""
    defs = []
    for side in ("front", "back"):
        defs.append(f'<clipPath id="thigh-{side}"><rect x="0" y="0" width="300" height="{f(y + 0.5)}"/></clipPath>')
        defs.append(f'<clipPath id="shin-clip-{side}"><rect x="0" y="{f(y)}" width="300" height="400"/></clipPath>')
        found = re.search(rf'(<g id="leg-{side}")([^>]*>)(.*?)(</g>)', svg, re.S)
        start, attrs, inner, end = found.groups()
        thigh = f'{start} clip-path="url(#thigh-{side})"{attrs}{inner}{end}'
        shin = f'<g id="shin-{side}" clip-path="url(#shin-clip-{side})"{attrs}{inner}{end}'
        svg = svg[: found.start()] + thigh + "\n" + shin + svg[found.end() :]
    return re.sub(r"(<svg[^>]*>)", r"\1\n<defs>" + "".join(defs) + "</defs>", svg, count=1)


# ---- Бзинька ----------------------------------------------------------------------------------

# Her own colours, from characters/bzynka.svg; the LEDs in the shared monitor cyan.
BEE, BEE_SHADE = "#ffc44d", "#e9a92e"
BEE_HEAD, BEE_HEAD_SHADE = "#ffd56e", "#ecbd4f"
STRIPE = "#1f1a33"
WING, WING_VEIN = "#e9f6ff", "#b9d3e6"
VISOR = "#ff4fa3"
MIC = "#2b2b3d"
BEE_COLOURS = {"body": BEE, "head": BEE_HEAD, "stripes": STRIPE, "wings": WING, "visor": VISOR, "leds": CYAN, "mic": MIC}

# Her skeleton (canvas units): about 70 tall, hovering at Pylyp's shoulder, the body centre near
# y = 180; no legs, a ground shadow under her on y = 397.
BEE_TOP = 126  # the top of the LEDs on her antennae
BEE_BOTTOM = 200  # the bottom of her body
BEE_PIVOTS = {  # wing roots, per view: (wing-front, wing-back)
    "front": ((160, 172), (140, 172)),
    "side": ((148, 170), (143, 169)),
    "back": ((160, 172), (140, 172)),
}


def bee_joints(view: str) -> dict:
    """Her rig points: `neck`, the shoulders of her little arms, the wing roots (pivots)."""
    side = view == "side"
    wf, wb = BEE_PIVOTS[view]
    return {
        "neck": [160, 168] if side else [150, 170],
        "front": [158, 182] if side else [167, 182],
        "back": [154, 182] if side else [133, 182],
        "points": {"wing-front": {"pivot": list(wf), "own": "flap"}, "wing-back": {"pivot": list(wb), "own": "flap"}},
    }


def bee_wing(root: tuple[float, float], out: int, side: bool, shade: bool = False) -> str:
    """A translucent wing from its root, up and out (`out` +1 right, -1 left); in the side view
    both wings lie back, up and to the left."""
    x, y = root
    o = -1 if side else out
    tip, far, low = (x + 26 * o, y - 32), (x + 38 * o, y - 22), (x + 30 * o, y - 4)
    fill = WING_VEIN if shade else WING
    path = (
        f"M{f(x)} {f(y)} Q{f(x + 4 * o)} {f(y - 26)} {f(tip[0])} {f(tip[1])} "
        f"Q{f(far[0] + 4 * o)} {f(far[1] - 10)} {f(far[0])} {f(far[1])} Q{f(low[0] + 4 * o)} {f(low[1] + 6)} {f(x)} {f(y + 4)} Z"
    )
    vein = f"M{f(x + 2 * o)} {f(y - 1)} Q{f(x + 18 * o)} {f(y - 14)} {f(far[0] - 4 * o)} {f(far[1] + 1)}"
    return f'<path d="{path}" fill="{fill}" fill-opacity=".85"/><path d="{vein}" fill="none" stroke="{WING_VEIN}" stroke-width="1.5"/>'


def bee_arm(x: float, y: float, o: int) -> str:
    """A little dark arm hanging from the shoulder, a round hand at its end."""
    return (
        f'<path d="M{f(x)} {f(y)} Q{f(x + 5 * o)} {f(y + 6)} {f(x + 4 * o)} {f(y + 12)}" fill="none" stroke="{STRIPE}" stroke-width="3"/>'
        f'<circle cx="{f(x + 4 * o)}" cy="{f(y + 14)}" r="3" fill="{STRIPE}" stroke-width="1.5"/>'
    )


def bee_eyes(xs: tuple[float, ...], y: float) -> str:
    open_ = "".join(
        f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="4.5" ry="5" fill="#fff" stroke-width="1.5"/><circle cx="{f(x + 0.8)}" cy="{f(y + 0.8)}" r="2.4" fill="{STRIPE}" stroke="none"/>'
        for x in xs
    )
    closed = "".join(f'<path d="M{f(x - 4.5)} {f(y + 1)} Q{f(x)} {f(y + 5)} {f(x + 4.5)} {f(y + 1)}"/>' for x in xs)
    return f'<g id="eyes-open">{open_}</g>\n  <g id="eyes-closed" style="display:none" fill="none" stroke-width="2">{closed}</g>'


def bee_mouths(cx: float, y: float) -> str:
    return (
        f'<g id="mouth-closed"><path d="M{f(cx - 4)} {f(y)} Q{f(cx)} {f(y + 3)} {f(cx + 4)} {f(y)}" fill="none" stroke-width="2"/></g>\n  '
        f'<g id="mouth-open" style="display:none"><ellipse cx="{f(cx)}" cy="{f(y + 1)}" rx="3" ry="2.6" fill="#5a1f2e" stroke-width="1.5"/></g>\n  '
        f'<g id="mouth-wide" style="display:none"><path d="M{f(cx - 5)} {f(y - 1)} Q{f(cx)} {f(y + 1)} {f(cx + 5)} {f(y - 1)} Q{f(cx + 4)} {f(y + 7)} {f(cx)} {f(y + 7)} '
        f'Q{f(cx - 4)} {f(y + 7)} {f(cx - 5)} {f(y - 1)} Z" fill="#5a1f2e" stroke-width="1.5"/></g>'
    )


def antenna(x0: float, y0: float, x1: float, y1: float, bend: float) -> str:
    """An antenna from the head with a cyan LED at its tip."""
    return (
        f'<path d="M{f(x0)} {f(y0)} Q{f(x0 + bend)} {f((y0 + y1) / 2 - 2)} {f(x1)} {f(y1)}" fill="none" stroke="{STRIPE}" stroke-width="2"/>'
        f'<circle cx="{f(x1)}" cy="{f(y1)}" r="3.2" fill="{CYAN}" stroke-width="1.5"/>'
    )


def bee_head(view: str) -> str:
    if view == "side":
        cx, cy, r = 166, 156, 14
        return (
            antenna(161, 144, 167, 130, -4)
            + f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{BEE_HEAD}"/>'
            + f'<path d="M{cx - 12} {cy + 7} Q{cx - 4} {cy + 13} {cx + 6} {cy + 12}" fill="none" stroke="{BEE_HEAD_SHADE}" stroke-width="1.5"/>'
            + antenna(170, 144, 181, 129, 6)
            + bee_eyes((173,), 154)
            + f'<rect x="164" y="147" width="17" height="13" rx="5" fill="{VISOR}" fill-opacity=".28" stroke="{VISOR}" stroke-width="2"/>'
            + f'<path d="M164 152 L154 150" fill="none" stroke="{VISOR}" stroke-width="2"/>'
            + bee_mouths(175, 164)
            # the headset: a band behind the ear, the mic on a boom to the corner of the mouth
            + f'<path d="M157 156 Q158 168 169 168" fill="none" stroke="{MIC}" stroke-width="1.5"/><circle cx="170" cy="168" r="2" fill="{MIC}" stroke-width="1"/>'
        )
    cx, cy, r = 150, 156, 14
    if view == "back":
        return (
            antenna(145, 143, 135, 128, -2)
            + antenna(155, 143, 165, 128, 2)
            + f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{BEE_HEAD}"/>'
            # the visor's strap and the headset's band round the back of her head
            + f'<path d="M136 153 Q150 158 164 153" fill="none" stroke="{VISOR}" stroke-width="2"/>'
            + f'<path d="M140 146 Q150 140 160 146" fill="none" stroke="{MIC}" stroke-width="1.5"/>'
            + f'<path d="M140 163 Q150 168 160 163" fill="none" stroke="{BEE_HEAD_SHADE}" stroke-width="1.5"/>'
        )
    return (
        antenna(145, 143, 135, 128, -2)
        + antenna(155, 143, 165, 128, 2)
        + f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{BEE_HEAD}"/>'
        + f'<path d="M{cx - 11} {cy + 8} Q{cx} {cy + 14} {cx + 11} {cy + 8}" fill="none" stroke="{BEE_HEAD_SHADE}" stroke-width="1.5"/>'
        + bee_eyes((144, 156), 154)
        + f'<rect x="137" y="147" width="26" height="14" rx="5" fill="{VISOR}" fill-opacity=".28" stroke="{VISOR}" stroke-width="2"/>'
        + bee_mouths(150, 165)
        + f'<path d="M163 154 Q166 166 156 168" fill="none" stroke="{MIC}" stroke-width="1.5"/><circle cx="155" cy="168" r="2" fill="{MIC}" stroke-width="1"/>'
    )


def bee_body(view: str) -> str:
    """The round striped body; in the side view it lies back behind the head, the sting at its tail."""
    if view == "side":
        return (
            f'<ellipse cx="140" cy="182" rx="23" ry="15" fill="{BEE}" transform="rotate(-12 140 182)"/>'
            f'<path d="M131 169 Q127 182 133 196 L141 196 Q135 182 139 168 Z M117 177 Q115 186 120 193 L126 195 Q121 185 124 173 Z" fill="{STRIPE}" stroke="none"/>'
            f'<ellipse cx="140" cy="182" rx="23" ry="15" fill="none" transform="rotate(-12 140 182)"/>'
            f'<path d="M118 190 L109 194 L119 195" fill="{STRIPE}" stroke-width="1.5"/>'
            f'<path d="M150 190 Q156 192 160 188" fill="none" stroke="{BEE_SHADE}" stroke-width="1.5"/>'
        )
    stripes = (
        f'<path d="M131 179 Q150 183 169 179 L170 186 Q150 190 130 186 Z M134 191 Q150 195 166 191 L164 197 Q150 201 136 197 Z" fill="{STRIPE}" stroke="none"/>'
        if view == "front"
        else f'<path d="M130 177 Q150 181 170 177 L170 184 Q150 188 130 184 Z M133 190 Q150 194 167 190 L165 196 Q150 200 135 196 Z" fill="{STRIPE}" stroke="none"/>'
    )
    return (
        f'<ellipse cx="150" cy="184" rx="21" ry="16" fill="{BEE}"/>'
        + stripes
        + '<ellipse cx="150" cy="184" rx="21" ry="16" fill="none"/>'
        # the fuzz under her head
        + f'<path d="M140 171 q2.5 -3 5 0 q2.5 -3 5 0 q2.5 -3 5 0 q2.5 -3 5 0" fill="none" stroke="{BEE_SHADE}" stroke-width="1.5"/>'
    )


BEE_NOTES = {
    "front": "Бзинька from characters/bzynka.svg: a round honey bee with the pink visor, cyan LED antennae and the headset mic; small (about 70), hovering at Pylyp's shoulder; no legs, the wings beat on their own.",
    "side": "The side view of bzynka.svg; looks right, mirrored to fly left. The body lies back behind the head, the sting at its tail.",
    "back": "The back view of bzynka.svg: the head with the visor's strap and the headset's band, the striped body, both wings.",
}
BEE_TITLES = {"front": "Бзинька", "side": "Бзинька, збоку", "back": "Бзинька, ззаду"}


def bzynka(view: str) -> str:
    j = bee_joints(view)
    side = view == "side"
    wf, wb = BEE_PIVOTS[view]
    body = (
        group("shadow", f'<ellipse cx="150" cy="397" rx="18" ry="3" fill="{LINE}" opacity=".22" stroke="none"/>')
        + group("wing-back", bee_wing(wb, -1, side, shade=side))
        + group("wing-front", bee_wing(wf, 1, side))
        + group("arm-back", bee_arm(*j["back"], -1 if not side else 1))
        + group("body", bee_body(view))
        + group("head", bee_head(view))
        + group("arm-front", bee_arm(*j["front"], 1))
    )
    sid = "bzynka" if view == "front" else f"bzynka-{view}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" id="{sid}">\n'
        f"<title>{BEE_TITLES[view]} (drawn)</title>\n<!-- {BEE_NOTES[view]}\n     Parts as in docs/art/drawn-style.md; generated by tools/drawn_heroes.py. -->\n"
        f"{body}</svg>\n"
    )


# ---- Медунко ----------------------------------------------------------------------------------

# His own colours, from characters/medunko.svg; the scarf in the shared monitor cyan.
FUR, FUR_SHADE = "#8a5a3c", "#6e4329"
BELLY, BELLY_SHADE = "#c9956a", "#b3805a"
MUZZLE = "#d8aa80"
NOSE = "#2a1a16"
BROW = "#5a3520"
CAP, CAP_SHADE = "#3b2f6b", "#2c2352"
CAP_STRIPE = "#ffc44d"
CUFF, CUFF_SHADE = "#f2f0f7", "#d6d3e0"
CHEEK = "#ff4fa3"
SCARF_SHADE = "#2fa9b8"
BEAR_COLOURS = {"fur": FUR, "belly": BELLY, "muzzle": MUZZLE, "nose": NOSE, "nightcap": CAP, "pompom": CUFF, "scarf": CYAN}

# His skeleton (canvas units): about 385 tall from the feet to the pompom, the biggest; broad,
# a round belly, short legs.
BEAR_TOP = 13  # the top of the pompom
BEAR_HIP, BEAR_KNEE = 334, 366
BEAR_SIDE_X = (160, 136)  # hip x of the front and the back leg in the side view


def bear_joints(view: str) -> dict:
    """His rig points: `neck` under the chin, the shoulders, each leg's hip and knee."""
    side = view == "side"
    fx, bx = (154, 154) if side else (232, 68)
    lf, lb = BEAR_SIDE_X if side else (192, 108)
    return {
        "neck": [160, 176] if side else [150, 176],
        "front": [fx, 214],
        "back": [bx, 214],
        "legs": {
            "leg-front": {"hip": [lf, BEAR_HIP], "knee": [lf, BEAR_KNEE]},
            "leg-back": {"hip": [lb, BEAR_HIP], "knee": [lb, BEAR_KNEE]},
        },
    }


def bear_arm(sx: float, sy: float, o: int, fur: str, side: bool = False) -> str:
    """A thick furry arm hanging from the shoulder, the paw's light pad at its end; `o` +1 hangs
    it out to the right, -1 to the left."""
    w = 14 if side else 20
    path = (
        f"M{f(sx - 12 * o)} {f(sy - 18)} Q{f(sx + (w + 8) * o)} {f(sy - 18)} {f(sx + (w + 6) * o)} {f(sy + 30)} "
        f"L{f(sx + (w + 4) * o)} {f(sy + 92)} Q{f(sx + (w + 2) * o)} {f(sy + 112)} {f(sx + 2 * o)} {f(sy + 112)} "
        f"Q{f(sx - (w - 2) * o)} {f(sy + 110)} {f(sx - (w - 4) * o)} {f(sy + 90)} L{f(sx - (w - 2) * o)} {f(sy + 24)} Z"
    )
    return (
        f'<path d="{path}" fill="{fur}"/>'
        f'<ellipse cx="{f(sx + 3 * o)}" cy="{f(sy + 98)}" rx="{f(w - 6)}" ry="9" fill="{BELLY}" stroke-width="1.5"/>'
        f'<path d="M{f(sx + (w - 4) * o)} {f(sy + 40)} l{f(4 * o)} 6 M{f(sx + (w - 8) * o)} {f(sy + 60)} l{f(4 * o)} 6" fill="none" stroke="{FUR_SHADE}" stroke-width="1.5"/>'
    )


def bear_leg(x: float, toe: int, fur: str) -> str:
    """A short stump of a leg from under the belly to a big foot; the toe +1 right, -1 left, 0 the
    sole toward the viewer (from the front) or away (from behind)."""
    top = BEAR_HIP + 4
    foot = f'<ellipse cx="{f(x + 10 * toe)}" cy="384" rx="{34 if toe else 30}" ry="14" fill="{fur}"/>'
    pad = (
        f'<ellipse cx="{f(x + 18 * toe)}" cy="388" rx="12" ry="6" fill="{BELLY}" stroke-width="1.5"/>'
        if toe
        else f'<ellipse cx="{f(x)}" cy="388" rx="16" ry="7" fill="{BELLY}" stroke-width="1.5"/>'
    )
    stump = f'<path d="M{f(x - 22)} {f(top + 14)} Q{f(x - 22)} {f(top)} {f(x)} {f(top)} Q{f(x + 22)} {f(top)} {f(x + 22)} {f(top + 14)} L{f(x + 24)} 384 L{f(x - 24)} 384 Z" fill="{fur}"/>'
    return stump + foot + pad


def nightcap(cx: float, flop: int) -> str:
    """The nightcap with the amber stripes, its tip flopping to one side (`flop` +1 right, -1 left)
    to the white pompom, the white cuff on his brow."""
    x = lambda dx: f(cx + dx * flop)  # noqa: E731
    body = (
        f'<path d="M{x(-60)} 86 Q{x(-56)} 34 {x(6)} 26 Q{x(52)} 20 {x(86)} 28 '
        f'Q{x(60)} 40 {x(58)} 60 Q{x(62)} 74 {x(60)} 86 Z" fill="{CAP}"/>'
    )
    stripes = " ".join(f"M{x(dx)} {f(32 + abs(dx) * 0.2)} L{x(dx * 1.05)} 78" for dx in (-34, -6, 22))
    return (
        body
        + f'<path d="{stripes} M{x(50)} 28 L{x(58)} 46" fill="none" stroke="{CAP_STRIPE}" stroke-width="5"/>'
        + f'<path d="M{f(cx - 64)} 92 Q{f(cx)} 70 {f(cx + 64)} 92 L{f(cx + 62)} 76 Q{f(cx)} 56 {f(cx - 62)} 76 Z" fill="{CUFF}"/>'
        + f'<path d="M{f(cx - 54)} 84 Q{f(cx)} 66 {f(cx + 54)} 84" fill="none" stroke="{CUFF_SHADE}" stroke-width="1.5"/>'
        + f'<circle cx="{x(86)}" cy="28" r="14" fill="{CUFF}"/>'
        + f'<path d="M{x(78)} 32 q4 4 8 0 q4 4 8 0" fill="none" stroke="{CUFF_SHADE}" stroke-width="1.5"/>'
    )


def bear_ear(x: float, y: float) -> str:
    return f'<circle cx="{f(x)}" cy="{f(y)}" r="20" fill="{FUR}"/><circle cx="{f(x)}" cy="{f(y + 2)}" r="10" fill="{BELLY}" stroke-width="1.5"/>'


def bear_head(view: str) -> str:
    if view == "side":
        return (
            bear_ear(138, 84)
            + f'<path d="M112 128 Q110 72 162 68 Q210 70 214 112 Q240 118 246 136 Q248 160 222 166 Q206 184 162 182 Q116 178 112 128 Z" fill="{FUR}"/>'
            + f'<path d="M206 124 Q238 124 244 140 Q244 160 222 164 Q202 164 196 148 Q196 130 206 124 Z" fill="{MUZZLE}" stroke-width="1.5"/>'
            + f'<ellipse cx="240" cy="132" rx="9" ry="7" fill="{NOSE}"/>'
            + f'<path d="M128 150 Q140 168 160 172" fill="none" stroke="{FUR_SHADE}" stroke-width="1.5"/>'
            + f'<g id="eyes-open"><ellipse cx="192" cy="112" rx="6" ry="6" fill="#fff"/><circle cx="195" cy="113" r="3.4" fill="{LINE}" stroke="none"/></g>\n  '
            + '<g id="eyes-closed" style="display:none" fill="none" stroke-width="3"><path d="M186 113 Q193 119 200 113"/></g>\n  '
            + f'<path d="M182 98 Q193 92 204 98" fill="none" stroke="{BROW}" stroke-width="5"/>'
            + f'<ellipse cx="190" cy="140" rx="9" ry="5" fill="{CHEEK}" opacity=".35" stroke="none"/>'
            + mouths(224, 152, w=7)
            + nightcap(162, -1)
        )
    ears = bear_ear(94, 80) + bear_ear(206, 80)
    skull = f'<ellipse cx="150" cy="122" rx="66" ry="58" fill="{FUR}"/>'
    if view == "back":
        return (
            ears
            + skull
            + f'<path d="M124 160 l-3 9 M150 166 l0 9 M176 160 l3 9" fill="none" stroke="{FUR_SHADE}" stroke-width="1.5"/>'
            + nightcap(150, -1)
        )
    return (
        ears
        + skull
        + f'<ellipse cx="150" cy="150" rx="34" ry="26" fill="{MUZZLE}" stroke-width="1.5"/>'
        + f'<ellipse cx="150" cy="136" rx="12" ry="8" fill="{NOSE}"/><ellipse cx="146" cy="133" rx="4" ry="2" fill="#fff" opacity=".5" stroke="none"/>'
        + '<path d="M150 144 L150 154" fill="none" stroke-width="2"/>'
        + eyes(150, 114, 26)
        + f'<path d="M112 98 Q124 92 136 98 M164 98 Q176 92 188 98" fill="none" stroke="{BROW}" stroke-width="5"/>'
        + "".join(f'<ellipse cx="{x}" cy="140" rx="9" ry="5" fill="{CHEEK}" opacity=".35" stroke="none"/>' for x in (110, 190))
        + mouths(150, 160, 10)
        + nightcap(150, 1)
    )


def scarf(view: str) -> str:
    """The cyan scarf round his neck, its end hanging on the chest (behind: the knot)."""
    band = (
        f'<path d="M90 186 Q150 210 210 186 L214 206 Q150 232 86 206 Z" fill="{CYAN}"/>'
        f'<path d="M112 196 L111 214 M136 202 L135 222 M164 202 L165 222 M188 196 L189 214" fill="none" stroke="{SCARF_SHADE}" stroke-width="1.5"/>'
    )
    if view == "side":
        return (
            f'<path d="M98 188 Q150 206 200 186 L204 206 Q150 228 94 208 Z" fill="{CYAN}"/>'
            f'<path d="M186 200 L206 252 L188 254 Z" fill="{CYAN}"/><path d="M190 254 l1 8 M198 253 l2 8" fill="none" stroke-width="1.5"/>'
        )
    if view == "back":
        return band + f'<path d="M140 210 L128 262 L146 262 Z M158 210 L172 258 L154 260 Z" fill="{CYAN}"/><circle cx="150" cy="210" r="9" fill="{SCARF_SHADE}"/>'
    return band + f'<path d="M180 206 L196 256 L176 254 Z" fill="{CYAN}"/><path d="M179 254 l-1 8 M186 255 l0 8 M193 256 l1 8" fill="none" stroke-width="1.5"/>'


def bear_body(view: str) -> str:
    tufts = f'<path d="M70 250 q4 6 0 12 M228 250 q-4 6 0 12 M84 316 q6 4 12 0 M204 316 q6 4 12 0" fill="none" stroke="{FUR_SHADE}" stroke-width="1.5"/>'
    if view == "side":
        return (
            f'<ellipse cx="62" cy="318" rx="14" ry="12" fill="{FUR}"/>'
            + f'<ellipse cx="142" cy="268" rx="84" ry="86" fill="{FUR}"/>'
            + f'<path d="M182 210 Q232 250 222 310 Q212 350 176 360 Q196 300 182 210 Z" fill="{BELLY}" stroke-width="1.5"/>'
            + f'<path d="M80 250 q4 6 0 12 M96 330 q6 4 12 0" fill="none" stroke="{FUR_SHADE}" stroke-width="1.5"/>'
            + scarf(view)
        )
    if view == "back":
        return (
            f'<ellipse cx="150" cy="266" rx="100" ry="86" fill="{FUR}"/>'
            + f'<ellipse cx="150" cy="330" rx="14" ry="11" fill="{FUR_SHADE}"/>'
            + tufts
            + f'<path d="M150 226 L150 300" fill="none" stroke="{FUR_SHADE}" stroke-width="1.5"/>'
            + scarf(view)
        )
    return (
        f'<ellipse cx="150" cy="266" rx="100" ry="86" fill="{FUR}"/>'
        + f'<ellipse cx="150" cy="280" rx="62" ry="62" fill="{BELLY}" stroke-width="1.5"/>'
        + f'<path d="M118 318 Q150 334 182 318" fill="none" stroke="{BELLY_SHADE}" stroke-width="1.5"/>'
        + tufts
        + scarf(view)
    )


BEAR_NOTES = {
    "front": "Медунко from characters/medunko.svg: a big brown bear (about 385, the biggest), the nightcap with the amber stripes and the white pompom, the cyan scarf, a round light belly, short legs.",
    "side": "The side view of medunko.svg; looks right, mirrored to walk left. The muzzle forward, the nightcap's tip flopping back, a stub of a tail.",
    "back": "The back view of medunko.svg: the ears and the nightcap, the scarf's knot, the furry back with a stub of a tail.",
}
BEAR_TITLES = {"front": "Медунко", "side": "Медунко, збоку", "back": "Медунко, ззаду"}


def medunko(view: str) -> str:
    j = bear_joints(view)
    side = view == "side"
    lf, lb = j["legs"]["leg-front"]["hip"][0], j["legs"]["leg-back"]["hip"][0]
    toe_f, toe_b = (1, 1) if side else (0, 0)
    sx, sy = j["front"]
    bx, by = j["back"]
    body = (
        group("leg-back", bear_leg(lb, toe_b, FUR_SHADE if side else FUR))
        + group("arm-back", bear_arm(bx, by, 1 if side else -1, FUR_SHADE, side))
        + group("body", bear_body(view))
        + group("head", bear_head(view))
        + group("leg-front", bear_leg(lf, toe_f, FUR))
        + group("arm-front", bear_arm(sx, sy, 1, FUR, side))
    )
    sid = "medunko" if view == "front" else f"medunko-{view}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" id="{sid}">\n'
        f"<title>{BEAR_TITLES[view]} (drawn)</title>\n<!-- {BEAR_NOTES[view]}\n     Parts as in docs/art/drawn-style.md; generated by tools/drawn_heroes.py. -->\n"
        f'<ellipse cx="150" cy="397" rx="{104 if not side else 96}" ry="7" fill="{LINE}" opacity=".22"/>\n\n'
        f"{body}</svg>\n"
    )


# ---- Сірий ------------------------------------------------------------------------------------

# His own colours, from characters/siryi.svg.
WOLF, WOLF_SHADE = "#7d8397", "#6c7186"
WOLF_LIGHT = "#b9bfcc"
EAR_INNER = "#c3a0a8"
WOLF_PAW = "#43475a"
WOLF_EYE = "#ffd56e"
WOLF_NOSE = "#1e1e2a"
WOLF_BROW = "#d9dde6"
POSTCAP, POSTCAP_SHADE = "#2e2558", "#1f1a40"
BADGE = "#ffc44d"
BAG, BAG_SHADE = "#6e4a2c", "#5a3a24"
LETTER = "#f2f0f7"
STAMP = "#ff4fa3"
WOLF_COLOURS = {"fur": WOLF, "light": WOLF_LIGHT, "eyes": WOLF_EYE, "cap": POSTCAP, "badge": BADGE, "bag": BAG, "letter": LETTER}

# His skeleton (canvas units): about 322 tall from the feet to the tips of his ears, lean; the
# side view stoops, the head forward.
WOLF_TOP = 74  # the tips of his ears
WOLF_SY, WOLF_SW = 196, 34  # shoulder height, half distance of the shoulders
WOLF_HY, WOLF_HX = 296, 16  # hip height, half distance of the hips
WOLF_KNEE = 344
WOLF_ARM = 78
WOLF_SIDE_X = (156, 142)  # hip x of the front and the back leg in the side view
WOLF_TAIL = {"front": (132, 284), "side": (108, 282), "back": (150, 292)}  # the tail's root


def wolf_joints(view: str) -> dict:
    """His rig points: `neck`, the shoulders, each leg's hip and knee, the tail's root (it swishes
    on its own) and the bag, which follows the back arm."""
    side = view == "side"
    fx, bx = (164, 160) if side else (150 + WOLF_SW, 150 - WOLF_SW)
    lf, lb = WOLF_SIDE_X if side else (150 + WOLF_HX, 150 - WOLF_HX)
    return {
        "neck": [164, 170] if side else [150, 170],
        "front": [fx, WOLF_SY],
        "back": [bx, WOLF_SY],
        "legs": {
            "leg-front": {"hip": [lf, WOLF_HY], "knee": [lf, WOLF_KNEE]},
            "leg-back": {"hip": [lb, WOLF_HY], "knee": [lb, WOLF_KNEE]},
        },
        "points": {"tail": {"pivot": list(WOLF_TAIL[view]), "own": "swish"}, "bag": {"parent": "arm-back"}},
    }


def wolf_arm(sx: float, sy: float, o: int, fur: str) -> str:
    """A lean furry arm hanging from the shoulder, a dark paw at its end; `o` +1 hangs it a little
    out to the right, -1 to the left."""
    ln = WOLF_ARM
    path = (
        f"M{f(sx - 9 * o)} {f(sy - 8)} Q{f(sx + 12 * o)} {f(sy - 12)} {f(sx + 13 * o)} {f(sy + 14)} "
        f"L{f(sx + 12 * o)} {f(sy + ln)} L{f(sx - 4 * o)} {f(sy + ln)} L{f(sx - 7 * o)} {f(sy + 20)} Z"
    )
    hand = f"{f(sx + 4 * o)}", f"{f(sy + ln + 7)}"
    return (
        f'<path d="{path}" fill="{fur}"/>'
        f'<path d="M{f(sx + 6 * o)} {f(sy + 30)} l{f(3 * o)} 6 M{f(sx + 4 * o)} {f(sy + 52)} l{f(3 * o)} 6" fill="none" stroke="{WOLF_SHADE}" stroke-width="1.5"/>'
        f'<ellipse cx="{hand[0]}" cy="{hand[1]}" rx="10" ry="11" fill="{WOLF_PAW}"/>'
    )


def wolf_leg(x: float, toe: int, fur: str) -> str:
    """A lean leg from the hip to a long dark paw; the toe +1 right, -1 left, 0 the heel."""
    top = WOLF_HY - 6
    leg = f'<path d="M{f(x - 12)} {f(top)} L{f(x + 12)} {f(top)} L{f(x + 8)} 386 L{f(x - 8)} 386 Z" fill="{fur}"/>'
    paw = f'<ellipse cx="{f(x + 8 * toe)}" cy="390" rx="{18 if toe else 13}" ry="8" fill="{WOLF_PAW}"/>'
    return leg + f'<path d="M{f(x + 3)} {f(top + 20)} L{f(x + 2)} 360" fill="none" stroke="{WOLF_SHADE}" stroke-width="1.5"/>' + paw


def postcap(cx: float, visor: int, back: bool = False) -> str:
    """The postman's cap with the envelope badge; the visor to the front (`visor` 0) or to one
    side; from behind (`back`) only the crown and the band."""
    crown = f'<path d="M{f(cx - 34)} 104 Q{f(cx - 32)} 80 {f(cx)} 79 Q{f(cx + 32)} 80 {f(cx + 34)} 104 Z" fill="{POSTCAP}"/>'
    band = f'<rect x="{f(cx - 35)}" y="98" width="70" height="9" rx="2" fill="{POSTCAP_SHADE}"/>'
    if visor:
        peak = f'<path d="M{f(cx + 30 * visor)} 104 Q{f(cx + 52 * visor)} 102 {f(cx + 60 * visor)} 110 Q{f(cx + 44 * visor)} 113 {f(cx + 28 * visor)} 109 Z" fill="{POSTCAP_SHADE}"/>'
    else:
        peak = f'<path d="M{f(cx - 30)} 106 Q{f(cx)} 120 {f(cx + 30)} 106 Q{f(cx)} 112 {f(cx - 30)} 106 Z" fill="{POSTCAP_SHADE}"/>'
    bx = cx + 6 * visor
    badge = (
        f'<rect x="{f(bx - 8)}" y="84" width="16" height="11" rx="2" fill="{BADGE}" stroke-width="1.5"/>'
        f'<path d="M{f(bx - 8)} 85 L{f(bx)} 91 L{f(bx + 8)} 85" fill="none" stroke="{POSTCAP}" stroke-width="1.5"/>'
    )
    return crown + band + ("" if back else peak + badge)


def wolf_ear(tip: tuple[float, float], left: float, right: float, notch: bool = False) -> str:
    """A tall pointed ear from the skull to its tip; the notched one has a bite out of its edge."""
    tx, ty = tip
    edge = f"L{f(tx + 3)} {f(ty + 14)} L{f(tx - 3)} {f(ty + 18)} L{f(tx + 4)} {f(ty + 24)} " if notch else ""
    return (
        f'<path d="M{f(left)} 112 L{f(tx)} {f(ty)} {edge}L{f(right)} 108 Z" fill="{WOLF_SHADE}"/>'
        f'<path d="M{f(left + 7)} 106 L{f(tx)} {f(ty + 14)} L{f(right - 6)} 104 Z" fill="{EAR_INNER}" stroke-width="1.5"/>'
    )


def wolf_eyes(xs: tuple[float, ...], y: float, sly: float | None) -> str:
    """Yellow eyes; over the `sly` one a heavy lid half down and the bushy grey brow."""
    open_ = "".join(
        f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="7" ry="5.5" fill="{WOLF_EYE}"/><circle cx="{f(x + 1.5)}" cy="{f(y + 0.5)}" r="2.8" fill="{WOLF_NOSE}" stroke="none"/>'
        for x in xs
    )
    if sly is not None:
        open_ += f'<path d="M{f(sly - 8)} {f(y - 1)} Q{f(sly)} {f(y - 7)} {f(sly + 8)} {f(y - 1)} Z" fill="{WOLF}" stroke-width="2"/>'
    closed = "".join(f'<path d="M{f(x - 7)} {f(y + 1)} Q{f(x)} {f(y + 5)} {f(x + 7)} {f(y + 1)}"/>' for x in xs)
    return f'<g id="eyes-open">{open_}</g>\n  <g id="eyes-closed" style="display:none" fill="none" stroke-width="2.5">{closed}</g>'


def wolf_head(view: str) -> str:
    if view == "side":
        return (
            wolf_ear((128, 74), 118, 150, notch=True)
            + f'<path d="M124 132 Q120 94 158 92 Q192 94 198 116 L240 126 Q250 134 240 142 L198 152 Q182 172 154 170 Q128 166 124 132 Z" fill="{WOLF}"/>'
            + f'<path d="M196 132 L240 127 Q250 134 240 142 L198 152 Z" fill="{WOLF_LIGHT}" stroke-width="1.5"/>'
            + f'<ellipse cx="242" cy="130" rx="7" ry="5.5" fill="{WOLF_NOSE}"/>'
            + f'<path d="M128 146 L116 152 L130 156 L120 166 L138 162" fill="{WOLF_LIGHT}" stroke-width="1.5"/>'
            + wolf_eyes((180,), 118, 180)
            + f'<path d="M168 106 Q180 98 194 104" fill="none" stroke="{WOLF_BROW}" stroke-width="5"/>'
            + mouths(220, 148, w=8)
            + postcap(156, 1)
        )
    if view == "back":
        return (
            wolf_ear((102, 74), 106, 136)
            + wolf_ear((198, 74), 164, 198, notch=True)
            + f'<ellipse cx="150" cy="130" rx="42" ry="40" fill="{WOLF}"/>'
            + f'<path d="M126 158 l-3 8 M150 164 l0 8 M174 158 l3 8" fill="none" stroke="{WOLF_SHADE}" stroke-width="1.5"/>'
            + postcap(150, 0, back=True)
        )
    return (
        wolf_ear((102, 74), 106, 136)
        + wolf_ear((198, 74), 164, 198, notch=True)
        + f'<ellipse cx="150" cy="130" rx="42" ry="40" fill="{WOLF}"/>'
        # the light cheek fur, tufted at the sides
        + f'<path d="M110 138 L98 146 L112 150 L102 160 L120 158 Z M190 138 L202 146 L188 150 L198 160 L180 158 Z" fill="{WOLF_LIGHT}" stroke-width="1.5"/>'
        + f'<path d="M128 128 Q150 120 172 128 Q176 158 150 172 Q124 158 128 128 Z" fill="{WOLF_LIGHT}" stroke-width="1.5"/>'
        + f'<ellipse cx="150" cy="146" rx="9" ry="6" fill="{WOLF_NOSE}"/><ellipse cx="147" cy="144" rx="3" ry="1.5" fill="#fff" opacity=".5" stroke="none"/>'
        + wolf_eyes((135, 165), 120, 165)
        + f'<path d="M154 110 Q166 102 180 108" fill="none" stroke="{WOLF_BROW}" stroke-width="5"/>'
        + mouths(150, 160, 8)
        + postcap(150, 0)
    )


def wolf_body(view: str) -> str:
    if view == "side":
        return (
            f'<path d="M146 150 L176 150 L180 200 L140 200 Z" fill="{WOLF_SHADE}"/>'
            + f'<path d="M124 196 Q150 178 182 192 Q194 240 186 300 L120 300 Q112 250 124 196 Z" fill="{WOLF}"/>'
            + f'<path d="M168 194 Q190 236 182 296 L170 296 Q176 240 158 196 Z" fill="{WOLF_LIGHT}" stroke-width="1.5"/>'
            + f'<path d="M134 226 q4 6 0 12 M140 266 q4 6 0 12" fill="none" stroke="{WOLF_SHADE}" stroke-width="1.5"/>'
        )
    chest = f'<path d="M136 194 Q150 240 142 298 L158 298 Q166 240 164 194 Z" fill="{WOLF_LIGHT}" stroke-width="1.5"/>' if view == "front" else ""
    return (
        f'<path d="M134 150 L166 150 L168 200 L132 200 Z" fill="{WOLF_SHADE}"/>'
        + f'<path d="M116 194 Q150 180 184 194 L190 300 Q150 308 110 300 Z" fill="{WOLF}"/>'
        + chest
        + f'<path d="M122 230 q4 6 0 12 M178 230 q-4 6 0 12 M126 272 q4 6 0 12 M174 272 q-4 6 0 12" fill="none" stroke="{WOLF_SHADE}" stroke-width="1.5"/>'
    )


def wolf_tail(view: str) -> str:
    """The bushy tail from its root, the tip light; it swishes on its own (`swish`)."""
    x, y = WOLF_TAIL[view]
    if view == "back":  # hangs down between his legs
        return (
            f'<path d="M{f(x - 10)} {f(y - 6)} Q{f(x - 18)} {f(y + 40)} {f(x - 4)} {f(y + 74)} Q{f(x + 14)} {f(y + 60)} {f(x + 10)} {f(y - 6)} Z" fill="{WOLF_SHADE}"/>'
            f'<path d="M{f(x - 10)} {f(y + 56)} Q{f(x - 4)} {f(y + 76)} {f(x + 8)} {f(y + 58)} Q{f(x)} {f(y + 64)} {f(x - 10)} {f(y + 56)} Z" fill="{WOLF_LIGHT}" stroke-width="1.5"/>'
        )
    return (
        f'<path d="M{f(x + 6)} {f(y - 8)} Q{f(x - 40)} {f(y)} {f(x - 62)} {f(y + 48)} Q{f(x - 64)} {f(y + 66)} {f(x - 48)} {f(y + 64)} '
        f'Q{f(x - 30)} {f(y + 30)} {f(x + 6)} {f(y + 12)} Z" fill="{WOLF_SHADE}"/>'
        f'<path d="M{f(x - 60)} {f(y + 50)} Q{f(x - 64)} {f(y + 66)} {f(x - 48)} {f(y + 64)} Q{f(x - 46)} {f(y + 54)} {f(x - 60)} {f(y + 50)} Z" fill="{WOLF_LIGHT}" stroke-width="1.5"/>'
    )


def postbag(hx: float, hy: float) -> str:
    """The leather postbag hanging from the back hand at (hx, hy), a letter sticking out of it."""
    top = hy + 4
    return (
        f'<path d="M{f(hx - 6)} {f(hy)} L{f(hx - 14)} {f(top + 14)} M{f(hx + 6)} {f(hy)} L{f(hx + 14)} {f(top + 14)}" fill="none" stroke="{BAG_SHADE}" stroke-width="4"/>'
        f'<rect x="{f(hx - 15)}" y="{f(top + 4)}" width="28" height="18" fill="{LETTER}" transform="rotate(-10 {f(hx)} {f(top + 12)})" stroke-width="1.5"/>'
        f'<path d="M{f(hx - 13)} {f(top + 6)} L{f(hx - 1)} {f(top + 14)} L{f(hx + 11)} {f(top + 4)}" fill="none" stroke="{STAMP}" stroke-width="1.5" transform="rotate(-10 {f(hx)} {f(top + 12)})"/>'
        f'<rect x="{f(hx - 26)}" y="{f(top + 14)}" width="52" height="40" rx="6" fill="{BAG}"/>'
        f'<path d="M{f(hx - 26)} {f(top + 20)} Q{f(hx)} {f(top + 34)} {f(hx + 26)} {f(top + 20)} L{f(hx + 26)} {f(top + 18)} L{f(hx - 26)} {f(top + 18)} Z" fill="{BAG_SHADE}" stroke-width="2"/>'
        f'<rect x="{f(hx - 4)}" y="{f(top + 26)}" width="8" height="7" rx="1" fill="{BADGE}" stroke-width="1.5"/>'
    )


WOLF_NOTES = {
    "front": "Сірий from characters/siryi.svg: a lean old grey wolf (about 322), the postman's cap with the envelope badge, the notched ear, the grey bushy brow over his sly half-closed eye, the postbag in his back hand, a bushy tail swishing on its own.",
    "side": "The side view of siryi.svg; looks right, mirrored to walk left. A little stooped, the long muzzle forward.",
    "back": "The back view of siryi.svg: the ears and the cap, the grey back, the tail hanging between his legs, the bag in his hand.",
}
WOLF_TITLES = {"front": "Сірий", "side": "Сірий, збоку", "back": "Сірий, ззаду"}


def siryi(view: str) -> str:
    j = wolf_joints(view)
    side = view == "side"
    lf, lb = j["legs"]["leg-front"]["hip"][0], j["legs"]["leg-back"]["hip"][0]
    toe = 1 if side else 0
    bx, by = j["back"]
    hand_out = 1 if side else (1 if view == "back" else -1)
    body = (
        group("tail", wolf_tail(view))
        + group("leg-back", wolf_leg(lb, toe, WOLF_SHADE))
        + group("arm-back", wolf_arm(bx, by, hand_out, WOLF_SHADE))
        + group("bag", postbag(bx + 4 * hand_out, by + WOLF_ARM + 14))
        + group("body", wolf_body(view))
        + group("head", wolf_head(view))
        + group("leg-front", wolf_leg(lf, toe, WOLF))
        + group("arm-front", wolf_arm(*j["front"], -hand_out if not side else 1, WOLF))
    )
    sid = "siryi" if view == "front" else f"siryi-{view}"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" id="{sid}">\n'
        f"<title>{WOLF_TITLES[view]} (drawn)</title>\n<!-- {WOLF_NOTES[view]}\n     Parts as in docs/art/drawn-style.md; generated by tools/drawn_heroes.py. -->\n"
        f'<ellipse cx="150" cy="397" rx="{70 if not side else 64}" ry="6" fill="{LINE}" opacity=".22"/>\n\n'
        f"{body}</svg>\n"
    )
    return knees(svg, WOLF_KNEE)


# ---- Колючка ----------------------------------------------------------------------------------

# His own colours, from characters/koliuchka.svg; the badge in the shared monitor cyan.
SPINE, SPINE_LIGHT = "#4a3426", "#7a5a44"
HONEY_TIP = "#ffc44d"
FACE, FACE_SHADE = "#d9bf9c", "#b89a78"
HOG_FEET = "#5a4030"
HOG_NOSE = "#1e1410"
HOG_BROW = "#3a281e"
HOG_COLOURS = {"spines": SPINE, "coat": SPINE_LIGHT, "tips": HONEY_TIP, "face": FACE, "feet": HOG_FEET, "badge": CYAN}

# His skeleton (canvas units): about 110 tall from the feet to the tips of his spines, low and
# round, on four short legs (assembly's quadruped): `a` the near pair (in front of his body),
# `b` the far pair (behind it).
HOG_TOP = 284  # the tips of the highest spines
HOG_HIP, HOG_KNEE = 374, 388
HOG_LEGS = {  # x of leg-front-a, leg-front-b, leg-back-a, leg-back-b per view
    "front": (166, 134, 184, 116),
    "side": (178, 166, 112, 124),
    "back": (166, 134, 184, 116),
}
HOG_BODY = {"front": (150, 342, 60, 40), "side": (140, 344, 64, 42), "back": (150, 344, 62, 44)}


def hog_joints(view: str) -> dict:
    """His rig points: `neck` under the chin (a close shot frames the head above it), `front` and
    `back` where his fore and hind legs join the body, each leg's hip and knee."""
    fa, fb, ba, bb = HOG_LEGS[view]
    side = view == "side"
    legs = {
        name: {"hip": [x, HOG_HIP], "knee": [x, HOG_KNEE]}
        for name, x in zip(("leg-front-a", "leg-front-b", "leg-back-a", "leg-back-b"), (fa, fb, ba, bb), strict=True)
    }
    return {
        "neck": [200, 380] if side else [150, 386],
        "front": [fa, HOG_HIP] if side else [fa, HOG_HIP],
        "back": [ba, HOG_HIP] if side else [fb, HOG_HIP],
        "legs": legs,
    }


def spines(cx: float, cy: float, rx: float, ry: float, a0: float, a1: float, n: int, length: float) -> str:
    """A crown of spines along the ellipse (cx, cy, rx, ry) from angle a0 to a1 (degrees, 0 to the
    right, 90 up), each spine `length` long, every other tip dipped in honey."""
    import math

    def at(a: float, out: float) -> tuple[float, float]:
        r = math.radians(a)
        return cx + (rx + out) * math.cos(r), cy - (ry + out) * math.sin(r)

    step = (a1 - a0) / n
    pts, tips = [at(a0, -6)], []
    for i in range(n):
        tip = at(a0 + (i + 0.5) * step, length)
        tips.append(tip)
        pts += [tip, at(a0 + (i + 1) * step, -6)]
    path = "M" + " L".join(f"{f(round(x, 1))} {f(round(y, 1))}" for x, y in pts) + f" L{f(cx)} {f(cy)} Z"
    honey = "".join(f'<circle cx="{f(round(x, 1))}" cy="{f(round(y, 1))}" r="2.6" fill="{HONEY_TIP}" stroke-width="1"/>' for x, y in tips[::2])
    return f'<path d="{path}" fill="{SPINE}"/>' + honey


def quills(cx: float, cy: float, rx: float, ry: float) -> str:
    """Short lighter strokes inside the coat, the lie of the spines."""
    marks = []
    for dy in range(-int(ry) + 14, int(ry) - 18, 12):
        half = rx * (1 - (dy / ry) ** 2) ** 0.5 - 12
        for dx in range(-int(half), int(half), 16):
            marks.append(f"M{f(cx + dx)} {f(cy + dy)} l-5 -7")
    return f'<path d="{" ".join(marks)}" fill="none" stroke="{SPINE_LIGHT}" stroke-width="1.5"/>'


def honeycomb_badge(x: float, y: float) -> str:
    """The sanitary officer's badge: a cyan honeycomb cell with a cross (never a red cross)."""
    hexagon = " ".join(f"{f(x + 10 * c)} {f(y + 10 * s)}" for c, s in ((1, 0), (0.5, 0.87), (-0.5, 0.87), (-1, 0), (-0.5, -0.87), (0.5, -0.87)))
    return (
        f'<path d="M{hexagon} Z" fill="{CYAN}" stroke-width="2"/>'
        f'<path d="M{f(x - 5)} {f(y)} L{f(x + 5)} {f(y)} M{f(x)} {f(y - 5)} L{f(x)} {f(y + 5)}" fill="none" stroke-width="2.5"/>'
    )


def hog_leg(x: float, toe: int, shade: bool) -> str:
    """A short furry stub of a leg with a dark little foot; the toe +1 right, 0 toward the viewer
    or away (then only the part below his round body shows, the same on both sides)."""
    fill = FACE_SHADE if shade else FACE
    top = HOG_HIP - 8 if toe else 378
    return (
        f'<path d="M{f(x - 7)} {f(top)} L{f(x + 7)} {f(top)} L{f(x + 6)} 392 L{f(x - 6)} 392 Z" fill="{fill}"/>'
        f'<ellipse cx="{f(x + 4 * toe)}" cy="393" rx="{9 if toe else 8}" ry="5" fill="{HOG_FEET}"/>'
    )


def hog_body(view: str) -> str:
    cx, cy, rx, ry = HOG_BODY[view]
    coat = f'<ellipse cx="{f(cx)}" cy="{f(cy)}" rx="{f(rx)}" ry="{f(ry)}" fill="{SPINE}"/>'
    if view == "side":
        return (
            spines(cx, cy, rx, ry, 186, 30, 13, 18)
            + coat
            + quills(cx - 6, cy - 4, rx - 10, ry - 6)
            + f'<path d="M{f(cx - rx + 10)} {f(cy + 18)} Q{f(cx)} {f(cy + ry + 8)} {f(cx + rx - 4)} {f(cy + 14)} Q{f(cx + 20)} {f(cy + 22)} {f(cx - rx + 10)} {f(cy + 18)} Z" fill="{FACE}" stroke-width="1.5"/>'
            + honeycomb_badge(cx + 4, cy - 2)
        )
    if view == "back":
        return (
            spines(cx, cy, rx, ry, 190, -10, 14, 16)
            + coat
            + quills(cx, cy, rx - 8, ry - 4)
            + f'<ellipse cx="{f(cx)}" cy="{f(cy + ry - 8)}" rx="7" ry="5" fill="{FACE_SHADE}"/>'
        )
    return (
        spines(cx, cy, rx, ry, 190, -10, 14, 18)
        + coat
        + quills(cx, cy - 10, rx - 10, ry - 16)
        + f'<path d="M{f(cx - 40)} {f(cy + 30)} Q{f(cx)} {f(cy + ry + 8)} {f(cx + 40)} {f(cy + 30)} Z" fill="{FACE}" stroke-width="1.5"/>'
        + honeycomb_badge(cx, cy - 26)
    )


def hog_eyes(xs: tuple[float, ...], y: float) -> str:
    open_ = "".join(f'<circle cx="{f(x)}" cy="{f(y)}" r="4.5" fill="{HOG_NOSE}" stroke="none"/><circle cx="{f(x + 1.4)}" cy="{f(y - 1.4)}" r="1.4" fill="#fff" stroke="none"/>' for x in xs)
    closed = "".join(f'<path d="M{f(x - 5)} {f(y)} Q{f(x)} {f(y + 4)} {f(x + 5)} {f(y)}"/>' for x in xs)
    return f'<g id="eyes-open">{open_}</g>\n  <g id="eyes-closed" style="display:none" fill="none" stroke-width="2">{closed}</g>'


def hog_mouths(cx: float, y: float) -> str:
    return (
        f'<g id="mouth-closed"><path d="M{f(cx - 5)} {f(y)} Q{f(cx)} {f(y + 3)} {f(cx + 5)} {f(y)}" fill="none" stroke-width="2"/></g>\n  '
        f'<g id="mouth-open" style="display:none"><ellipse cx="{f(cx)}" cy="{f(y + 1)}" rx="4.5" ry="3" fill="#4a1f1e" stroke-width="1.5"/></g>\n  '
        f'<g id="mouth-wide" style="display:none"><ellipse cx="{f(cx)}" cy="{f(y + 2)}" rx="6" ry="4.5" fill="#4a1f1e" stroke-width="1.5"/></g>'
    )


def hog_head(view: str) -> str:
    if view == "side":
        return (
            f'<path d="M186 330 Q216 338 238 360 Q242 368 234 370 Q214 376 196 382 Q178 364 186 330 Z" fill="{FACE}"/>'
            + f'<circle cx="194" cy="334" r="7" fill="{FACE_SHADE}"/>'
            + f'<circle cx="237" cy="363" r="5" fill="{HOG_NOSE}"/>'
            + hog_eyes((212,), 350)
            + f'<path d="M205 341 L220 346" fill="none" stroke="{HOG_BROW}" stroke-width="3.5"/>'
            + hog_mouths(224, 372)
        )
    if view == "back":
        # only his cheeks peek out from under the spines
        return "".join(f'<ellipse cx="{x}" cy="374" rx="8" ry="5" fill="{FACE}" stroke-width="1.5"/>' for x in (100, 200))
    return (
        "".join(f'<circle cx="{x}" cy="340" r="7" fill="{FACE_SHADE}"/>' for x in (122, 178))
        + f'<path d="M124 352 Q126 330 150 328 Q174 330 176 352 Q174 374 150 386 Q126 374 124 352 Z" fill="{FACE}"/>'
        + f'<ellipse cx="150" cy="366" rx="6" ry="5" fill="{HOG_NOSE}"/>'
        + hog_eyes((139, 161), 350)
        + f'<path d="M132 340 L144 343 M168 340 L156 343" fill="none" stroke="{HOG_BROW}" stroke-width="3.5"/>'
        + hog_mouths(150, 376)
    )


HOG_NOTES = {
    "front": "Колючка from characters/koliuchka.svg: a small hedgehog (about 110) on four short legs, the spines with honey tips, the cyan honeycomb-cross badge (never a red cross), the grumpy brow.",
    "side": "The side view of koliuchka.svg; looks right, mirrored to walk left. The pointed snout forward, the near legs in front of his body.",
    "back": "The back view of koliuchka.svg: a round ball of honey-tipped spines, the ears, a stub of a tail, the hind feet.",
}
HOG_TITLES = {"front": "Колючка", "side": "Колючка, збоку", "back": "Колючка, ззаду"}


def koliuchka(view: str) -> str:
    fa, fb, ba, bb = HOG_LEGS[view]
    toe = 1 if view == "side" else 0
    side = view == "side"
    body = (
        group("leg-front-b", hog_leg(fb, toe, side))
        + group("leg-back-b", hog_leg(bb, toe, side))
        + group("body", hog_body(view))
        + group("leg-front-a", hog_leg(fa, toe, False))
        + group("leg-back-a", hog_leg(ba, toe, False))
        + group("head", hog_head(view))
    )
    sid = "koliuchka" if view == "front" else f"koliuchka-{view}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" id="{sid}">\n'
        f"<title>{HOG_TITLES[view]} (drawn)</title>\n<!-- {HOG_NOTES[view]}\n     Parts as in docs/art/drawn-style.md; generated by tools/drawn_heroes.py. -->\n"
        f'<ellipse cx="150" cy="397" rx="{74 if side else 64}" ry="5" fill="{LINE}" opacity=".22"/>\n\n'
        f"{body}</svg>\n"
    )


DRAWN = {"pylyp": pylyp, "bzynka": bzynka, "medunko": medunko, "siryi": siryi, "koliuchka": koliuchka}
JOINTS = {"pylyp": joints, "bzynka": bee_joints, "medunko": bear_joints, "siryi": wolf_joints, "koliuchka": hog_joints}
SUFFIX = {"front": "", "side": "-side", "back": "-back"}


def files() -> dict[str, str]:
    """Every hero file this tool draws: name under characters/drawn/ -> SVG text."""
    return {f"{key}{suffix}.svg": draw(view) for key, draw in DRAWN.items() for view, suffix in SUFFIX.items()}


# ---- the sheet: every view and the movements, for him to look at ------------------------------


def posed(svg: str, view: str, pose: dict, open_mouth: bool = False, key: str = "pylyp") -> str:
    """The hero's art with the first phase of a movement applied, as assembly turns the parts:
    each part round its joint (degrees, clockwise positive), the shin after its thigh, a wing
    round its root, `lift` up (the ground shadow stays down)."""
    j = JOINTS[key](view)
    turn = {
        "arm-front": (pose.get("arm-front", 0), j["front"]),
        "arm-back": (pose.get("arm-back", 0), j["back"]),
        "head": (pose.get("head", 0), j["neck"]),
    }
    points = j.get("points") or {}
    for part, point in points.items():
        if "pivot" in point:
            turn[part] = (pose.get(part, 0), point["pivot"])
    for part, point in points.items():
        if "parent" in point:  # follows its parent's turn (the bag in the hand)
            turn[part] = turn[point["parent"]]
    for leg, joint in (j.get("legs") or {}).items():  # two legs or four
        hip, knee, shin = joint["hip"], joint["knee"], leg.replace("leg", "shin")
        a, s = pose.get(leg, 0), pose.get(shin, 0)
        turn[leg] = (a, hip)
        svg = svg.replace(
            f'<g id="{shin}"',
            f'<g id="{shin}" transform="rotate({f(a)} {f(hip[0])} {f(hip[1])}) rotate({f(s)} {f(knee[0])} {f(knee[1])})"',
        )
    for part, (a, (x, y)) in turn.items():
        svg = svg.replace(f'<g id="{part}"', f'<g id="{part}" transform="rotate({f(a)} {f(x)} {f(y)})"', 1)
    if open_mouth:
        svg = svg.replace('<g id="mouth-closed">', '<g id="mouth-closed" style="display:none">')
        svg = svg.replace('<g id="mouth-open" style="display:none">', '<g id="mouth-open">')
    lift = pose.get("lift", 0)
    if lift:
        svg = svg.replace('<g id="shadow"', f'<g id="shadow" transform="translate(0 {f(lift)})"', 1)
    inner = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S).group(1)
    return f'<g transform="translate(0 {f(-lift)})">{inner}</g>'


def desk() -> str:
    """A stool under the seat and a desk with a laptop (its lid toward the viewer), for sit and typing."""
    return (
        f'<g {ST}><rect x="116" y="318" width="68" height="12" rx="4" fill="#8a6646"/>'
        f'<path d="M124 330 L120 398 M176 330 L180 398" fill="none" stroke="#71523a" stroke-width="7"/></g>'
    )


def laptop() -> str:
    return (
        f'<g {ST}><rect x="60" y="300" width="180" height="14" rx="3" fill="#a77d55"/>'
        f'<path d="M74 314 L74 398 M226 314 L226 398" fill="none" stroke="#71523a" stroke-width="8"/>'
        f'<path d="M112 300 L118 254 L182 254 L188 300 Z" fill="#4a4f57"/>'
        f'<circle cx="150" cy="276" r="6" fill="{CYAN}" stroke-width="1.5"/></g>'
    )


def sheet(key: str, rig: dict) -> str:
    """One SVG: the three views, then the movements of the front view (their first phase; a
    part's own loop, a wing beat or a tail's swish, in both its phases), then a walker's two long
    strides from the side. A small hero is shown bigger (a flyer 2.4 times, a walker 1.8), so the
    sheet reads; the rig keeps the size."""
    hero = rig["heroes"][key]
    draw = DRAWN[key]
    cells = [(v, draw(v), v, {}, False) for v in SUFFIX]
    cells.append(("talking", draw("front"), "front", {}, True))
    for name, cycle in hero["cycles"].items():
        own = name in {p.get("own") for p in (hero.get("points") or {}).values()}
        phases = cycle["phases"] if own else cycle["phases"][:1]
        for n, phase in enumerate(phases):
            label = name if len(phases) == 1 else f"{name} {n + 1}"
            cells.append((label, draw("front"), "front", phase, False))
    walk = ((hero.get("views") or {}).get("side") or {}).get("walk")
    for n, phase in enumerate((walk or {}).get("phases", [])[::2]):  # the two long strides, from the side
        cells.append((f"walk {n + 1}", draw("side"), "side", phase, False))
    cols, cw, ch = 5, 320, 460
    rows = -(-len(cells) // cols)
    zoom = 1 if hero.get("height", 400) > 200 else (2.4 if hero.get("flies") else 1.8)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cols * cw} {rows * ch}" width="{cols * cw}" height="{rows * ch}">', '<rect width="100%" height="100%" fill="#e8f0df"/>']
    for i, (label, svg, view, pose, talk) in enumerate(cells):
        x, y = (i % cols) * cw + 10, (i // cols) * ch + 10
        art = posed(svg, view, pose, talk, key)
        if label in ("sit", "typing"):
            art = desk() + art + (laptop() if label == "typing" else "")
        if zoom != 1:  # around the body centre, a flyer's shadow left out
            art = re.sub(r'<g id="shadow".*?</g>\n', "", art, flags=re.S)
            cy = 168 if hero.get("flies") else 398 - hero["height"] / 2
            art = f'<g transform="translate(150 200) scale({zoom}) translate(-150 {f(-cy)})">{art}</g>'
        out.append(f'<g transform="translate({x} {y})">{art}</g>')
        out.append(f'<text x="{x + 150}" y="{y + 440}" font-family="sans-serif" font-size="26" text-anchor="middle" fill="{LINE}">{label}</text>')
    out.append("</svg>")
    return "\n".join(out)


def write() -> list[Path]:
    HEROES.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, text in files().items():
        path = HEROES / name
        path.write_text(text, encoding="utf-8")
        paths.append(path)
    return paths


if __name__ == "__main__":
    for p in write():
        print(p.relative_to(ROOT))
    if "--sheet" in sys.argv:
        import cairosvg
        import yaml

        rig = yaml.safe_load((HEROES / "rig.drawn.yaml").read_text(encoding="utf-8"))
        SHEETS.mkdir(parents=True, exist_ok=True)
        for key in DRAWN:
            out = SHEETS / f"{key}.png"
            cairosvg.svg2png(bytestring=sheet(key, rig).encode("utf-8"), write_to=str(out))
            print(out.relative_to(ROOT))
