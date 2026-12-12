"""T47: Медунко, Сірий and Колючка drawn. The files are what `tools/drawn_heroes.py` draws, the
rig's joints are the ones it draws with, every hero has his marks and his classic colours,
assembly gets him as an `assets/v1.5` hero that walks, and all heroes keep one scale (the bear
biggest, the bee smallest)."""

import importlib.util
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

from beekeeper import drawn_rig, style

ROOT = Path(__file__).parent.parent

spec = importlib.util.spec_from_file_location("drawn_heroes", ROOT / "tools/drawn_heroes.py")
drawn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drawn)

CAST = ["medunko", "siryi", "koliuchka"]
VIEWS = ["front", "side", "back"]
# docs/art/drawn-style.md: heights from the feet, in canvas units
HEIGHTS = {
    "medunko": (375, 395),
    "pylyp": (330, 350),
    "siryi": (310, 335),
    "koliuchka": (100, 120),
    "bzynka": (64, 80),
}
CLASSIC_KEYS = {
    "medunko": ("fur", "belly", "muzzle", "nightcap", "pompom"),
    "siryi": ("fur", "light", "eyes", "cap", "badge", "bag", "letter"),
    "koliuchka": ("spines", "coat", "tips", "face", "feet"),
}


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
    assert heroes["siryi"]["height"] == 398 - drawn.WOLF_TOP
    assert heroes["koliuchka"]["height"] == 398 - drawn.HOG_TOP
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


@pytest.mark.parametrize("view", VIEWS)
def test_siryi_keeps_his_cap_on_the_head_and_the_bag_in_his_own_part(view):
    svg = _svg("siryi", view)
    assert drawn.POSTCAP in _group(svg, "head")
    assert drawn.BAG in _group(svg, "bag") and drawn.LETTER in _group(svg, "bag")
    if view != "back":
        assert drawn.BADGE in _group(svg, "head")  # the envelope badge on the cap
        assert drawn.WOLF_BROW in _group(svg, "head")  # the bushy brow over the sly eye
    ids = re.findall(r'<g id="([^"]+)"', svg)
    assert ids.index("tail") < ids.index("leg-back") < ids.index("arm-back") < ids.index("bag")


def test_assembly_gets_his_tail_on_its_own_loop_and_the_bag_in_his_hand():
    asset = drawn_rig.asset_hero(_rig(), "siryi")
    assert asset["parts"] == [
        "tail",
        "leg-back",
        "shin-back",
        "arm-back",
        "bag",
        "body",
        "head",
        "leg-front",
        "shin-front",
        "arm-front",
    ]
    for rig in [asset["rig"], *(v["rig"] for v in asset["views"].values())]:
        assert rig["points"]["tail"]["own"] == "swish" and "pivot" in rig["points"]["tail"]
        assert rig["points"]["bag"] == {"parent": "arm-back"}
    assert "swish" in asset["moves"] and "swish" not in _rig()["heroes"]["siryi"]["moves"]


def _broken(tmp_path: Path, change) -> list[str]:
    shutil.copytree(ROOT / "characters", tmp_path / "characters")
    path = tmp_path / style.DRAWN_RIG
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data["heroes"]["siryi"])
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return drawn_rig.problems(tmp_path)


def test_a_point_that_is_no_part_is_named(tmp_path):
    found = _broken(tmp_path, lambda h: h["points"].update({"hat": {"parent": "head"}}))
    assert "siryi (front): point hat is not one of its parts" in found


def test_an_own_loop_that_is_no_cycle_or_leaves_the_part_still_is_named(tmp_path):
    def change(hero):
        hero["views"]["side"]["points"]["tail"]["own"] = "wag"
        hero["cycles"]["swish"]["phases"] = [{"head": 1}, {"head": -1}]

    found = _broken(tmp_path, change)
    assert "siryi (side): tail moves with wag, which is not a cycle" in found
    assert "siryi (front): swish does not turn tail" in found


def test_a_parent_that_is_no_part_is_named(tmp_path):
    found = _broken(tmp_path, lambda h: h["points"]["bag"].update({"parent": "paw"}))
    assert "siryi (front): bag follows paw, which is not a part" in found


def test_a_missing_own_part_is_named(tmp_path):
    def change(hero):
        svg = tmp_path / "characters/drawn/siryi-back.svg"
        svg.write_text(svg.read_text(encoding="utf-8").replace('id="bag"', 'id="sack"'), "utf-8")

    found = _broken(tmp_path, change)
    assert any("siryi (back)" in p and "lacks part ids bag" in p for p in found)


def _top(svg: str) -> float:
    """The highest point of the drawn figure: the y of its topmost tip, in canvas units."""
    ys = [float(y) for y in re.findall(r"[ML](?:-?[\d.]+) (-?[\d.]+)", svg)]
    ys += [
        float(c) - float(r)
        for c, r in re.findall(r'<circle cx="[\d.]+" cy="([\d.]+)" r="([\d.]+)"', svg)
    ]
    return min(ys)


def test_koliuchka_is_as_tall_as_his_rig_says():
    for view in VIEWS:
        assert abs(_top(_svg("koliuchka", view)) - drawn.HOG_TOP) <= 4, view


@pytest.mark.parametrize("view", VIEWS)
def test_koliuchka_walks_on_four_legs_with_his_spines_on_the_body(view):
    svg = _svg("koliuchka", view)
    ids = re.findall(r'<g id="([^"]+)"', svg)
    assert [i for i in ids if i in drawn_rig.QUAD_PARTS] == list(drawn_rig.QUAD_PARTS)
    assert not any(i.startswith("arm") for i in ids), "no arms"
    body = _group(svg, "body")
    assert drawn.SPINE in body and drawn.HONEY_TIP in body  # the honey-tipped spines
    if view != "back":
        assert drawn.CYAN in body and "#c8202e" not in svg  # the badge, never a red cross
    ET.fromstring(svg)


def test_assembly_gets_a_quadruped_with_a_four_beat_walk():
    asset = drawn_rig.asset_hero(_rig(), "koliuchka")
    assert asset["parts"] == list(drawn_rig.QUAD_PARTS)
    for rig, moves in [(asset["rig"], asset["moves"])] + [
        (v["rig"], v["moves"]) for v in asset["views"].values()
    ]:
        assert set(drawn_rig.QUAD_LEGS) <= set(rig["points"])
        phases = moves["walk"]["phases"]
        for leg in drawn_rig.QUAD_LEGS:
            assert any(p[leg] for p in phases), leg
    assert not {"wave", "point", "carry"} & set(_rig()["heroes"]["koliuchka"]["moves"])


def test_a_quadruped_leg_left_still_or_missing_is_named(tmp_path):
    def change(data):
        hog = data["heroes"]["koliuchka"]
        for phase in hog["views"]["side"]["walk"]["phases"]:
            phase["leg-back-b"] = 0

    found = _broken_rig(tmp_path, change)
    assert "koliuchka (side): the walk leaves leg-back-b still" in found

    def lose_knee(data):
        data["heroes"]["koliuchka"]["legs"]["leg-front-b"].pop("knee")

    with pytest.raises(drawn_rig.RigError, match="koliuchka.legs.leg-front-b.knee is missing"):
        _broken_rig(tmp_path / "again", lose_knee)


def _broken_rig(tmp_path: Path, change) -> list[str]:
    shutil.copytree(ROOT / "characters", tmp_path / "characters")
    path = tmp_path / style.DRAWN_RIG
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return drawn_rig.problems(tmp_path)
