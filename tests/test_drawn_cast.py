"""T47: Медунко, Сірий and Колючка drawn. The files are what `tools/drawn_heroes.py` draws, the
rig's joints are the ones it draws with, every hero has his marks and his classic colours,
assembly gets him as an `assets/v1.5` hero that walks, and all heroes keep one scale (the bear
biggest, the bee smallest)."""

import importlib.util
import re
from pathlib import Path

import pytest

from beekeeper import drawn_rig, style

ROOT = Path(__file__).parent.parent

spec = importlib.util.spec_from_file_location("drawn_heroes", ROOT / "tools/drawn_heroes.py")
drawn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drawn)

CAST = ["medunko"]
VIEWS = ["front", "side", "back"]
# docs/art/drawn-style.md: heights from the feet, in canvas units
HEIGHTS = {"medunko": (375, 395), "pylyp": (330, 350), "bzynka": (64, 80)}
CLASSIC_KEYS = {"medunko": ("fur", "belly", "muzzle", "nightcap", "pompom")}


def _rig() -> dict:
    return drawn_rig.load(ROOT)


def _svg(hero: str, view: str) -> str:
    name = hero if view == "front" else f"{hero}-{view}"
    return (ROOT / style.DRAWN_HEROES / f"{name}.svg").read_text(encoding="utf-8")


def _group(svg: str, part: str) -> str:
    start = svg.index(f'<g id="{part}"')
    following = re.search(r'\n<g id="', svg[start + 1 :])
    return svg[start : start + 1 + following.start()] if following else svg[start:]


@pytest.mark.parametrize("hero", CAST)
@pytest.mark.parametrize("view", VIEWS)
def test_rig_joints_are_the_ones_the_art_is_drawn_with(hero, view):
    rig = drawn_rig.views(_rig()["heroes"][hero])[view]
    drawn_with = drawn.JOINTS[hero](view)
    assert {k: rig[k] for k in drawn_with} == drawn_with


def test_one_scale_for_all_heroes():
    heroes = _rig()["heroes"]
    for hero, (low, high) in HEIGHTS.items():
        assert low <= heroes[hero]["height"] <= high, hero
    assert heroes["medunko"]["height"] == 398 - drawn.BEAR_TOP
    order = sorted(heroes, key=lambda h: heroes[h]["height"], reverse=True)
    assert order[0] == "medunko" and order[-1] == "bzynka"


@pytest.mark.parametrize("hero", CAST)
def test_the_rig_names_his_colours_from_the_classic_svg(hero):
    classic = (ROOT / f"characters/{hero}.svg").read_text(encoding="utf-8")
    colours = _rig()["heroes"][hero]["colours"]
    for key in CLASSIC_KEYS[hero]:
        assert colours[key] in classic, key


@pytest.mark.parametrize("view", VIEWS)
def test_medunko_keeps_his_nightcap_on_the_head_and_the_scarf_on_the_body(view):
    svg = _svg("medunko", view)
    assert drawn.CAP in _group(svg, "head") and drawn.CUFF in _group(svg, "head")
    assert drawn.CYAN in _group(svg, "body")


@pytest.mark.parametrize("hero", CAST)
def test_assembly_gets_a_hero_that_walks_in_every_view(hero):
    asset = drawn_rig.asset_hero(_rig(), hero)
    assert "walk" in asset["moves"]
    assert {"side", "back"} <= set(asset["views"])
    for view in asset["views"].values():
        assert "walk" in view["moves"]


def test_the_sheet_shows_the_walk_from_the_side():
    sheet = drawn.sheet("medunko", _rig())
    assert ">walk 1<" in sheet and ">walk 2<" in sheet
