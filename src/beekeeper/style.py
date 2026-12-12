"""Which look the reels are built in: `characters/style.yaml` (spec F8, ADR 013, T44).

`classic` is today's render (Remotion, the code-drawn scenes); `drawn` is the Hivewood look
(drawn heroes and locations, the studio's director and assembly). No file means `classic`.
The drawn art and where it lives: `docs/art/drawn-style.md`.
"""

from dataclasses import dataclass
from pathlib import Path

import yaml

STYLES = ("classic", "drawn")
STYLE_FILE = Path("characters/style.yaml")
DRAWN_HEROES = Path("characters/drawn")
DRAWN_RIG = DRAWN_HEROES / "rig.drawn.yaml"
DRAWN_PLACES = Path("art/drawn/places.yaml")
# The roadmap task that draws each hero (docs/roadmap.md, M7).
HERO_TASK = {"pylyp": "T45", "bzynka": "T46", "medunko": "T47", "siryi": "T47", "koliuchka": "T47"}


class StyleError(Exception):
    pass


@dataclass(frozen=True)
class Style:
    name: str  # classic | drawn
    source: str  # the file it came from, "default" or "--style"


def load(root: Path) -> Style:
    """The style in `<root>/characters/style.yaml`; `classic` when the file is missing."""
    path = root / STYLE_FILE
    if not path.exists():
        return Style("classic", "default")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise StyleError(f"{STYLE_FILE}: not valid YAML ({e})") from e
    if not isinstance(raw, dict) or "style" not in raw:
        raise StyleError(f"{STYLE_FILE}: needs `style: classic` or `style: drawn`")
    name = raw["style"]
    if name not in STYLES:
        raise StyleError(f"{STYLE_FILE}: style {name!r} is not one of {', '.join(STYLES)}")
    return Style(name, str(STYLE_FILE))


def pick(root: Path, flag: str | None) -> Style:
    """`--style` wins over the file (a pilot build); without it the file decides."""
    if flag is not None:
        return Style(flag, "--style")
    return load(root)


def missing_drawn_art(root: Path, heroes: list[str]) -> list[str]:
    """Each piece of drawn art a drawn build of these heroes needs and does not have."""
    missing = []
    if not (root / DRAWN_RIG).exists():
        missing.append(f"{DRAWN_RIG}: the drawn rig (T45)")
    for hero in heroes:
        svg = DRAWN_HEROES / f"{hero}.svg"
        if not (root / svg).exists():
            task = HERO_TASK.get(hero, "not planned in M7")
            missing.append(f"{svg}: hero {hero} is not drawn yet ({task})")
    if not (root / DRAWN_PLACES).exists():
        missing.append(f"{DRAWN_PLACES}: the location catalogue (T48-T51)")
    return missing
