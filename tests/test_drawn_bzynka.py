"""T46: Бзинька drawn, flying. The files are what `tools/drawn_heroes.py` draws, her rig points are
the ones it draws with; she is small, has no legs, her wings beat on their own loop, she flies and
never walks, and assembly gets her as its flying hero (A-fly)."""

import importlib.util
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

from beekeeper import drawn_rig, style

ROOT = Path(__file__).parent.parent
NS = "{http://www.w3.org/2000/svg}"


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"tools/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


drawn = _module("drawn_heroes")
clip = _module("drawn_clip")
FILES = ["bzynka.svg", "bzynka-side.svg", "bzynka-back.svg"]
VIEWS = {"bzynka.svg": "front", "bzynka-side.svg": "side", "bzynka-back.svg": "back"}


def _svg(name: str) -> str:
    return (ROOT / style.DRAWN_HEROES / name).read_text(encoding="utf-8")


def _copy(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "characters", tmp_path / "characters")
    return tmp_path


def _edit(root: Path, change) -> None:
    path = root / style.DRAWN_RIG
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data["heroes"]["bzynka"])
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _bee() -> dict:
    return drawn_rig.load(ROOT)["heroes"]["bzynka"]


@pytest.mark.parametrize("name", FILES)
def test_files_are_drawn_by_the_tool(name):
    assert name in drawn.files()
    assert _svg(name) == drawn.files()[name], f"{name} is stale: run tools/drawn_heroes.py"


@pytest.mark.parametrize("view", ["front", "side", "back"])
def test_rig_points_are_the_ones_the_art_is_drawn_with(view):
    rig = drawn_rig.views(_bee())[view]
    assert {k: rig[k] for k in ("neck", "front", "back", "points")} == drawn.bee_joints(view)


@pytest.mark.parametrize("name", FILES)
def test_a_flyer_has_wings_a_shadow_and_no_legs(name):
    svg = _svg(name)
    ids = re.findall(r'<g id="([^"]+)"', svg)
    assert [i for i in ids if i in drawn_rig.FLYER_PARTS] == list(drawn_rig.FLYER_PARTS)
    assert "shadow" in ids and ids.index("shadow") < ids.index("wing-back")
    assert not [i for i in ids if i.startswith(("leg", "shin"))]
    root = ET.fromstring(svg)
    assert root.get("viewBox") == "0 0 300 400"
    assert not list(root.iter(f"{NS}image")), "flat vector shapes only"
    shadow = next(g for g in root.iter(f"{NS}g") if g.get("id") == "shadow")
    assert float(next(shadow.iter(f"{NS}ellipse")).get("cy")) >= 395, (
        "the shadow lies on the ground"
    )


@pytest.mark.parametrize("name", FILES)
def test_her_marks_sit_in_the_head(name):
    svg = _svg(name)
    head = svg[svg.index('<g id="head"') : svg.index('<g id="arm-front"')]
    assert drawn.CYAN in head  # the LED antennae
    assert (
        drawn.VISOR in head and drawn.MIC in head
    )  # the visor (its strap from behind), the headset
    assert 'stroke="#3a2a1e" stroke-width="3"' in svg


def test_she_is_small_and_hovers_at_his_shoulder():
    bee, pylyp = _bee(), drawn_rig.load(ROOT)["heroes"]["pylyp"]
    assert bee["height"] == drawn.BEE_BOTTOM - drawn.BEE_TOP
    assert 60 <= bee["height"] <= 80  # docs/art/drawn-style.md: about 70, the smallest
    assert bee["height"] < pylyp["height"] / 4
    centre = (drawn.BEE_TOP + drawn.BEE_BOTTOM) / 2
    assert abs(centre - 180) <= 20 and abs(centre - pylyp["front"][1]) <= 30


def test_her_colours_come_from_the_classic_svg():
    classic = (ROOT / "characters/bzynka.svg").read_text(encoding="utf-8")
    colours = _bee()["colours"]
    assert colours == drawn.BEE_COLOURS
    for key in ("body", "head", "stripes", "wings", "visor", "mic"):
        assert colours[key] in classic
    assert colours["leds"] == drawn.CYAN


def test_she_flies_and_her_wings_beat_on_their_own():
    bee = _bee()
    assert bee["flies"] and "fly" in bee["moves"] and "walk" not in bee["moves"]
    assert "walk" not in bee and "walk" not in bee["cycles"]
    assert all(p["lift"] >= 0 for p in bee["cycles"]["fly"]["phases"])
    for view in drawn_rig.views(bee).values():
        for wing in drawn_rig.WINGS:
            assert view["points"][wing]["own"] == "flap"
    flap = bee["cycles"]["flap"]
    assert flap["cycle"] <= 8, "a bee's wings beat fast"
    assert len({p["wing-front"] for p in flap["phases"]}) > 1


def test_the_adapter_draws_fly():
    assert "fly" in drawn_rig.load(ROOT)["draws"]


def test_a_walk_on_the_flyer_is_named(tmp_path):
    root = _copy(tmp_path)
    _edit(
        root,
        lambda b: (
            b["moves"].append("walk"),
            b.__setitem__("walk", {"cycle": 24, "phases": [{"lift": 0}]}),
        ),
    )
    assert "bzynka: a flyer has no walk; it flies (move fly)" in drawn_rig.problems(root)


def test_a_flyer_without_fly_is_named(tmp_path):
    root = _copy(tmp_path)
    _edit(root, lambda b: b["moves"].remove("fly"))
    assert "bzynka: a flyer lists the movement fly and its cycle" in drawn_rig.problems(root)


def test_a_wing_without_its_beat_is_named(tmp_path):
    root = _copy(tmp_path)
    _edit(root, lambda b: b["views"]["side"]["points"]["wing-back"].pop("own"))
    assert "bzynka (side): wing-back has no own movement (its wing beat)" in drawn_rig.problems(
        root
    )


def test_a_beat_that_does_not_turn_the_wing_is_named(tmp_path):
    root = _copy(tmp_path)
    _edit(
        root,
        lambda b: b["cycles"]["flap"].__setitem__(
            "phases", [{"wing-front": 10}, {"wing-front": -10}]
        ),
    )
    assert "bzynka (front): flap does not turn wing-back" in drawn_rig.problems(root)


def test_a_missing_wing_root_fails_by_name(tmp_path):
    root = _copy(tmp_path)
    _edit(root, lambda b: b["views"]["back"]["points"]["wing-front"].pop("pivot"))
    with pytest.raises(
        drawn_rig.RigError, match="bzynka.views.back.points.wing-front.pivot is missing"
    ):
        drawn_rig.load(root)


def test_legs_on_a_flyer_fail_by_name(tmp_path):
    root = _copy(tmp_path)
    _edit(
        root,
        lambda b: b.__setitem__("legs", {"leg-front": {"hip": [150, 190], "knee": [150, 195]}}),
    )
    with pytest.raises(drawn_rig.RigError, match="bzynka.legs: a flyer has no legs"):
        drawn_rig.load(root)


def test_a_leg_drawn_on_a_flyer_is_named(tmp_path):
    root = _copy(tmp_path)
    svg = root / "characters/drawn/bzynka.svg"
    svg.write_text(
        svg.read_text(encoding="utf-8").replace(
            '<g id="body"', '<g id="leg-front"></g>\n<g id="body"'
        ),
        encoding="utf-8",
    )
    assert "bzynka (front): a flyer has no legs (leg-front)" in drawn_rig.problems(root)


# ---- as assembly reads her (assets/v1.5) -------------------------------------------------------


def test_assembly_gets_her_as_its_flying_hero():
    hero = drawn_rig.asset_hero(drawn_rig.load(ROOT), "bzynka")
    assert hero["parts"] == list(drawn_rig.FLYER_PARTS)
    assert not any(p.startswith("leg") for p in hero["parts"])
    assert "fly" in hero["moves"] and "walk" not in hero["moves"]
    assert hero["rig"]["points"]["wing-front"] == {"pivot": [160, 172], "own": "flap"}
    assert hero["rig"]["head_width"] == 44 and hero["rig"]["blink"] == 11
    assert hero["facing"] == "front"
    side = hero["views"]["side"]
    assert {"fly", "flap"} <= set(side["moves"]), "she flies across in her side view"
    assert side["moves"]["flap"] == _bee()["views"]["side"]["cycles"]["flap"]
    assert set(hero["poses"]) <= set(drawn_rig.POSES)


def test_assembly_gets_his_shins_following_his_legs():
    hero = drawn_rig.asset_hero(drawn_rig.load(ROOT), "pylyp")
    points = hero["rig"]["points"]
    assert points["leg-front"] == {"pivot": [168, 282], "knee": [168, 332]}
    assert points["shin-front"] == {"parent": "leg-front", "pivot": [168, 332]}
    assert hero["parts"].index("shin-front") == hero["parts"].index("leg-front") + 1
    assert "walk" in hero["moves"] and "walk" in hero["views"]["side"]["moves"]


def test_the_clip_flies_her_across_beside_him(tmp_path):
    plan_path, assets_path = clip.build(tmp_path / "clip")
    assets = yaml.safe_load(assets_path.read_text(encoding="utf-8"))
    assert [h["id"] for h in assets["heroes"]] == ["pylyp", "bzynka"]
    for hero in assets["heroes"]:
        for svg in [hero["svg"], *(v["svg"] for v in hero.get("views", {}).values())]:
            assert (assets_path.parent / svg).is_file()
    for layer in assets["scenes"][0]["layers"]:
        assert (assets_path.parent / layer["image"]).is_file()
    fly = next(a for a in assets["acts"] if a["move"] == "fly")
    assert fly["hero"] == "bzynka" and fly["from"] != fly["to"]
    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    assert any({m["who"] for m in s["frame"]} == {"pylyp", "bzynka"} for s in plan["shots"])
