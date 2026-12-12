"""Screens as places (spec F8.3, ADR 013, docs/art/drawn-style.md; T50).

`beekeeper screens` draws, per episode and language, the two close-ups the shared location
catalogue cannot hold, because their text is the episode's own:

- `phone`: the phone filling the frame, the episode's messages as chat bubbles in order. A
  message is a phone shot's `onscreen` text; a phone shot with none shows the first quotation
  of its spoken line («...», „...", "...") as the reply that came in. A text like
  "03:12  Medunko: Guten Tag" is a notification: sender and time above the message.
- `monitor`: the laptop screen filling the frame, the `onscreen` texts of the episode's
  monitor shots typed one block after another, the cursor after the last.

Every text is the episode's, word for word. Each screen is drawn as the locations are
(`tools/drawn_scenes.py`): layers far to near on the 1080 x 1920 canvas, the heroes' brown
outline, flat fills, and a flattened `still.png`. The text is set in a monospace font, so the
layout is the same everywhere without measuring glyphs; emoji, which neither the font nor
cairosvg draws, are drawn as small flat icons. The episode's copy of the catalogue,
`places-<lang>.yaml`, adds the screens it has to `art/drawn/places.yaml`.
"""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

import yaml

from beekeeper.episode import Episode, Line

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = ROOT / "art/drawn/places.yaml"
W, H = 1080, 1920

# The palette and line of the locations (tools/drawn_scenes.py; a test keeps them equal).
INK = "#3a2a1e"
LINE = 6
CYAN = "#3fd0e0"
AMBER = "#e8a33a"
PINK = "#e86aa6"
SCREEN = "#1d3440"
STEEL = "#4a4f57"
STEEL_SHADE = "#363a40"
WALL = "#f4efe2"
WALL_SHADE = "#ddd5c2"
WOOD = "#8a6646"
WOOD_SHADE = "#71523a"
PAPER = "#ece4d4"  # the chat background of the classic phone
GREEN = "#5cb85c"
RED = "#e0574f"
GREY = "#8a8f98"

FONT = "DejaVu Sans Mono"
CELL = 0.602  # DejaVu Sans Mono's advance, in em
NOTIFICATION = re.compile(r"^(\d{1,2}:\d{2})\s+([^:]+):\s*(.+)$", re.S)
QUOTE = re.compile(r"«([^»]+)»|„([^“”]+)[“”]|\"([^\"]+)\"")
DROP = {"️", "‍"}  # emoji variation selector, joiner


class ScreensError(Exception):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


def framing(line: Line) -> str:
    """The classic reel's framing words (animation/src/reel/shots.ts)."""
    camera = line.shot.get("camera", "").lower()
    if "phone" in camera:
        return "phone"
    if "monitor" in camera:
        return "monitor"
    return "scene"


def _quote(text: str) -> str | None:
    m = QUOTE.search(text)
    return next(g for g in m.groups() if g) if m else None


def texts(ep: Episode, lang: str) -> dict[str, list[str]]:
    """The screens this episode shows and their texts in order: {"phone": [...], ...}."""
    out: dict[str, list[str]] = {}
    for line in ep.lines:
        kind = framing(line)
        if kind == "scene":
            continue
        shown = list(line.onscreen.get(lang, []))
        if not shown and kind == "phone" and (quote := _quote(line.text.get(lang, ""))):
            shown = [quote]
        out.setdefault(kind, []).extend(shown)
    return out


# --- drawing -----------------------------------------------------------------------------


def _v(value: object) -> str:
    return f"{value:g}" if isinstance(value, float | int) else str(value)


def tag(name: str, inner: str = "", **attrs: object) -> str:
    """One SVG element; attribute names take `-` for `_`, numbers are written short."""
    text = " ".join(f'{k.rstrip("_").replace("_", "-")}="{_v(v)}"' for k, v in attrs.items())
    return f"<{name} {text}>{inner}</{name}>" if inner else f"<{name} {text}/>"


def d(*parts: object) -> str:
    """Path data: commands and numbers."""
    return " ".join(_v(p) for p in parts)


def rect(x: float, y: float, w: float, h: float, fill: str, rx: float = 0, line=LINE) -> str:
    stroke = {"stroke": INK, "stroke_width": line} if line else {}
    return tag("rect", x=x, y=y, width=w, height=h, rx=rx, fill=fill, **stroke)


def svg(title: str, body: list[str]) -> str:
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"'
    head += f' width="{W}" height="{H}">'
    return "\n".join([head, f"<title>{escape(title)}</title>", *body, "</svg>", ""])


def _wide(ch: str) -> bool:
    return ch in ICONS or ord(ch) >= 0x1F000 or 0x2600 <= ord(ch) <= 0x27BF


def cells(text: str) -> int:
    return sum(2 if _wide(c) else 1 for c in text if c not in DROP)


def wrap(text: str, width: int) -> list[str]:
    """Lines of at most `width` cells, broken at spaces (a longer word is cut)."""
    rows: list[str] = []
    for para in text.split("\n"):
        row = ""
        for word in para.split(" "):
            while cells(word) > width:
                cut = width - cells(row) - (1 if row else 0)
                if cut < 4:
                    rows.append(row)
                    row, cut = "", width
                head = word[:cut]
                rows.append(f"{row} {head}".strip() if row else head)
                row, word = "", word[cut:]
            if row and cells(row) + 1 + cells(word) > width:
                rows.append(row)
                row = word
            else:
                row = f"{row} {word}" if row else word
        rows.append(row)
    return rows


def _icon(ch: str, x: float, y: float, s: float) -> str:
    """One emoji as a flat icon in a box of 2 cells by `s`, top-left (x, y)."""
    cx, cy, r = x + CELL * s, y + s / 2, s * 0.42
    draw = ICONS.get(ch, _sticker)
    return tag(
        "g",
        draw(cx, cy, r),
        stroke=INK,
        stroke_width=s / 14,
        stroke_linecap="round",
        stroke_linejoin="round",
    )


def _box(fill: str, mark):
    def draw(cx: float, cy: float, r: float) -> str:
        box = tag("rect", x=cx - r, y=cy - r, width=2 * r, height=2 * r, rx=r / 3, fill=fill)
        stroke = {"fill": "none", "stroke": "#ffffff", "stroke_width": r / 3.5}
        return box + tag("path", d=mark(cx, cy, r / 2), **stroke)

    return draw


def _face(fill: str, ears: bool):
    def draw(cx: float, cy: float, r: float) -> str:
        out = ""
        for dx in (-1, 1) if ears else ():
            out += tag("circle", cx=cx + dx * r * 0.7, cy=cy - r * 0.72, r=r * 0.38, fill=fill)
        out += tag("circle", cx=cx, cy=cy, r=r, fill=fill)
        for dx in (-1, 1):
            out += tag("circle", cx=cx + dx * r * 0.35, cy=cy - r * 0.15, r=r * 0.08, fill=INK)
        q = r * 0.38
        smile = d("M", cx - q, cy + r * 0.25, "Q", cx, cy + r * 0.6, cx + q, cy + r * 0.25)
        return out + tag("path", d=smile, fill="none")

    return draw


def _sticker(cx: float, cy: float, r: float) -> str:
    return tag("circle", cx=cx, cy=cy, r=r * 0.8, fill=CYAN)


def _clip(cx: float, cy: float, r: float) -> str:
    a, b = r * 0.3, r * 0.45
    shape = d("M", cx - a, cy + r * 0.2, "V", cy - r * 0.6, "a", a, a, 0, 0, 1, 2 * a, 0)
    shape += " " + d("V", cy + r * 0.5, "a", b, b, 0, 0, 1, -2 * b, 0, "V", cy - a)
    return tag("path", d=shape, fill="none", stroke=GREY)


def _lock(cx: float, cy: float, r: float) -> str:
    a = r * 0.45
    shackle = d("M", cx - a, cy, "V", cy - r * 0.35, "a", a, a, 0, 0, 1, 2 * a, 0, "V", cy)
    body = rect(cx - r * 0.75, cy - r * 0.1, r * 1.5, r * 1.05, AMBER, r * 0.2, 0)
    return tag("path", d=shackle, fill="none") + body


def _mail(cx: float, cy: float, r: float) -> str:
    top = cy - r * 0.65
    flap = d("M", cx - r, top, "L", cx, cy + r * 0.1, "L", cx + r, top)
    return rect(cx - r, top, 2 * r, r * 1.3, "#ffffff", r * 0.15, 0) + tag(
        "path", d=flap, fill="none"
    )


def _link(cx: float, cy: float, r: float) -> str:
    ring = {"fill": "none", "stroke": CYAN, "stroke_width": r / 4}
    return "".join(
        tag(
            "rect",
            x=cx + dx * r * 0.45 - r * 0.55,
            y=cy - r * 0.35,
            width=r * 1.1,
            height=r * 0.7,
            rx=r * 0.35,
            **ring,
        )
        for dx in (-1, 1)
    )


def _hands(cx: float, cy: float, r: float) -> str:
    return "".join(
        tag(
            "ellipse",
            cx=cx + dx * r * 0.35,
            cy=cy,
            rx=r * 0.7,
            ry=r * 0.45,
            fill=AMBER,
            transform=f"rotate({dx * 20} {cx:g} {cy:g})",
        )
        for dx in (-1, 1)
    )


ICONS = {
    "✅": _box(GREEN, lambda x, y, h: d("M", x - h, y, "l", h, h, "l", 2 * h, -2 * h)),
    "❌": _box(
        RED,
        lambda x, y, h: d("M", x - h, y - h, "l", 2 * h, 2 * h, "m", 0, -2 * h, "l", -2 * h, 2 * h),
    ),
    "🙂": _face("#f6d24a", ears=False),
    "🐻": _face("#a8714a", ears=True),
    "📎": _clip,
    "🔒": _lock,
    "📨": _mail,
    "🔗": _link,
    "🤝": _hands,
}
ICONS["✔"] = ICONS["✅"]


def _row(text: str, x: float, y: float, size: float, fill: str, weight: str = "normal") -> str:
    """One row of text, baseline y; emoji become icons in their two cells."""
    parts, run, col = [], "", 0
    font = {"font_family": FONT, "font_size": size, "font_weight": weight, "fill": fill}

    def flush() -> None:
        nonlocal run
        if run:
            at = x + (col - cells(run)) * CELL * size
            parts.append(
                tag("text", escape(run), x=at, y=y, **font).replace(
                    "<text ", '<text xml:space="preserve" ', 1
                )
            )
            run = ""

    for ch in text:
        if ch in DROP:
            continue
        if _wide(ch):
            flush()
            parts.append(_icon(ch, x + col * CELL * size, y - size * 0.82, size))
            col += 2
        else:
            run += ch
            col += 1
    flush()
    return "".join(parts)


def _fit(build, sizes=(40, 34, 28, 24)) -> list[str]:
    """The first font size at which `build(size)` fits; the smallest otherwise."""
    for size in sizes:
        body, fits = build(size)
        if fits:
            return body
    return body


def _room(desk_y: float) -> list[str]:
    return [
        rect(0, 0, W, H, WALL, line=0),
        rect(0, desk_y - 40, W, 40, WALL_SHADE, line=0),
        rect(-LINE, desk_y, W + 2 * LINE, H - desk_y + LINE, WOOD),
        rect(0, desk_y + 60, W, 24, WOOD_SHADE, line=0),
    ]


def monitor(shown: list[str]) -> dict[str, str]:
    """The laptop close-up: the texts typed one block after another."""
    x0, y0, x1, y1 = 100, 400, 980, 1260

    def build(size: float):
        cols = int((x1 - x0 - 120) / (CELL * size))
        rows: list[str] = []
        for k, text in enumerate(shown):
            rows += ([""] if k else []) + wrap(text, cols)
        step = size * 1.45
        out = []
        for i, row in enumerate(rows or [""]):
            y = y0 + 150 + i * step
            out.append(_row(f"{i + 1:>2}", x0 + 20, y, size * 0.8, GREY))
            out.append(_row(row, x0 + 100, y, size, CYAN))
        last = (rows or [""])[-1]
        cx = x0 + 100 + cells(last) * CELL * size + (CELL * size if last else 0)
        y = y0 + 150 + (len(rows or [""]) - 1) * step
        out.append(rect(cx, y - size * 0.8, CELL * size, size, CYAN, line=0))
        return out, y + step < y1

    lid = [
        rect(60, 330, 960, 1000, STEEL, rx=40),
        rect(x0, y0, x1 - x0, y1 - y0, SCREEN, rx=12, line=LINE / 2),
        *(
            tag("circle", cx=140 + 40 * k, cy=y0 + 50, r=12, fill=c, stroke=INK, stroke_width=2)
            for k, c in enumerate((PINK, AMBER, CYAN))
        ),
        _row("pylyp@pasika: ~", 280, y0 + 62, 30, GREY),
        tag(
            "path",
            d="M30 1330 L1050 1330 L1000 1430 L80 1430 Z",
            fill=STEEL_SHADE,
            stroke=INK,
            stroke_width=LINE,
        ),
    ]
    return {
        "layer-1-room": svg("monitor: room", _room(1380)),
        "layer-2-laptop": svg("monitor: laptop", lid + _fit(build)),
    }


def phone(shown: list[str]) -> dict[str, str]:
    """The phone close-up: the messages as chat bubbles, top to bottom."""
    x0, y0, x1, y1 = 174, 204, 906, 1716
    pad = 28

    def build(size: float):
        cols = int((x1 - x0 - 2 * 40 - 2 * pad) / (CELL * size))
        step = size * 1.35
        out, y = [], y0 + 130
        for text in shown:
            note = NOTIFICATION.match(text)
            head, body = (f"{note[2]} · {note[1]}", note[3]) if note else (None, text)
            rows = wrap(body, cols)
            lines = len(rows) + (1 if head else 0)
            w = max(cells(r) for r in rows + ([head] if head else [])) * CELL * size + 2 * pad
            h = lines * step + 2 * pad - (step - size)
            out.append(rect(x0 + 40, y, w, h, "#ffffff", rx=34, line=4))
            ty = y + pad + size * 0.85
            if head:
                out.append(_row(head, x0 + 40 + pad, ty, size, AMBER, "bold"))
                ty += step
            for row in rows:
                out.append(_row(row, x0 + 40 + pad, ty, size, INK))
                ty += step
            y += h + 34
        return out, y < y1 - 40

    body = [
        rect(150, 180, 780, 1560, "#2b2f36", rx=96),
        rect(x0, y0, x1 - x0, y1 - y0, PAPER, rx=74, line=LINE / 2),
        rect(440, 224, 200, 44, "#111318", rx=22, line=0),
    ]
    return {
        "layer-1-room": svg("phone: room", _room(1500)),
        "layer-2-phone": svg("phone: phone", body + _fit(build, (48, 40, 34, 28))),
    }


DRAW = {"phone": phone, "monitor": monitor}
ABOUT = {
    "phone": "Close-up of the phone, its screen filling the frame, with the messages: ",
    "monitor": "Close-up of the laptop screen filling the frame, with the text typed on it: ",
}


def still(layers: dict[str, str], path: Path) -> None:
    """The layers flattened into one PNG (cairosvg, as tools/drawn_scenes.py)."""
    import cairosvg

    inner = "".join(
        re.sub(r"^<svg[^>]*>|</svg>\s*$|<title>.*?</title>", "", text.strip())
        for _, text in sorted(layers.items())
    )
    cairosvg.svg2png(bytestring=svg("still", [inner]).encode(), write_to=str(path))


def write(ep: Episode, ep_dir: Path, lang: str, png: bool = True) -> list[Path]:
    """Draws the episode's screens to `<ep_dir>/screens/<lang>/<id>/` and writes the episode's
    copy of the catalogue, `<ep_dir>/places-<lang>.yaml`. Returns the screen folders."""
    shown = texts(ep, lang)
    places = yaml.safe_load(CATALOGUE.read_text(encoding="utf-8"))
    folders = []
    for kind in ("phone", "monitor"):
        if kind not in shown:
            continue
        folder = ep_dir / "screens" / lang / kind
        folder.mkdir(parents=True, exist_ok=True)
        layers = DRAW[kind](shown[kind])
        for name, text in layers.items():
            (folder / f"{name}.svg").write_text(text, encoding="utf-8")
        if png:
            still(layers, folder / "still.png")
        quoted = " / ".join(f"«{' '.join(t.split())}»" for t in shown[kind])
        places.append({"id": kind, "about": ABOUT[kind] + (quoted or "none.")})
        folders.append(folder)
    ep_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / f"places-{lang}.yaml").write_text(
        yaml.safe_dump(places, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8"
    )
    return folders
