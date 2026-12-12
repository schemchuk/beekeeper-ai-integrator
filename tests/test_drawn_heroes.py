"""T45: Pylyp drawn. The files are what `tools/drawn_heroes.py` draws, the rig's joints are the
ones it draws with, every view has the part ids, the face and his marks, and a missing joint or
part fails by name. Бзинька (T46) is in test_drawn_bzynka.py."""

import importlib.util
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

from beekeeper import drawn_rig, style

ROOT = Path(__file__).parent.parent
NS = "{http://www.w3.org/2000/svg}"

spec = importlib.util.spec_from_file_location("drawn_heroes", ROOT / "tools/drawn_heroes.py")
drawn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drawn)


def _copy(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "characters", tmp_path / "characters")
    return tmp_path


def _edit(root: Path, change) -> None:
    path = root / style.DRAWN_RIG
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_the_shipped_rig_is_ready():
    assert drawn_rig.problems(ROOT) == []


@pytest.mark.parametrize("name", sorted(drawn.files()))
def test_files_are_what_the_tool_draws(name):
    text = (ROOT / style.DRAWN_HEROES / name).read_text(encoding="utf-8")
    assert text == drawn.files()[name], f"{name} is stale: run tools/drawn_heroes.py"


@pytest.mark.parametrize("view", ["front", "side", "back"])
def test_rig_joints_are_the_ones_the_art_is_drawn_with(view):
    hero = drawn_rig.load(ROOT)["heroes"]["pylyp"]
    rig = drawn_rig.views(hero)[view]
    assert {k: rig[k] for k in ("neck", "front", "back", "legs")} == drawn.joints(view)


@pytest.mark.parametrize("name", sorted(drawn.files()))
def test_canvas_line_and_flat_shapes(name):
    path = ROOT / style.DRAWN_HEROES / name
    root = ET.parse(path).getroot()
    assert root.get("viewBox") == "0 0 300 400"
    assert not list(root.iter(f"{NS}image")), "flat vector shapes only"
    assert 'stroke="#3a2a1e" stroke-width="3"' in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", sorted(n for n in drawn.files() if n.startswith("pylyp")))
def test_his_marks_turn_with_the_head(name):
    svg = (ROOT / style.DRAWN_HEROES / name).read_text(encoding="utf-8")
    head = svg[svg.index('<g id="head"') : svg.index('<g id="leg-front"')]
    for colour in (drawn.STRAW, drawn.BAND_RED, drawn.BAND_BLACK, drawn.CYAN):  # hat, band, veil
        assert colour in head
    if "back" not in name:
        assert drawn.PINK in head  # the cyber monocle


def test_one_scale_height_and_the_moves_he_adds():
    hero = drawn_rig.load(ROOT)["heroes"]["pylyp"]
    assert hero["height"] == 398 - drawn.HAT_TOP
    assert 330 <= hero["height"] <= 350  # docs/art/drawn-style.md: about 340
    assert {"sit", "typing"} <= set(hero["moves"]) and {"sit", "typing"} <= set(hero["cycles"])
    typing = hero["cycles"]["typing"]["phases"]
    assert all(p["lift"] < 0 for p in typing), "typing is seated"
    assert len({(p["arm-front"], p["arm-back"]) for p in typing}) > 1, "the hands tap in turn"


def test_the_rig_names_his_colours_from_the_classic_svg():
    classic = (ROOT / "characters/pylyp.svg").read_text(encoding="utf-8")
    colours = drawn_rig.load(ROOT)["heroes"]["pylyp"]["colours"]
    for key in ("sweater", "knit", "collar", "straw"):
        assert colours[key] in classic
    assert colours == drawn.COLOURS


@pytest.mark.parametrize("where", ["neck", "front", "back"])
def test_a_missing_point_fails_by_name(tmp_path, where):
    root = _copy(tmp_path)
    _edit(root, lambda d: d["heroes"]["pylyp"].pop(where))
    with pytest.raises(drawn_rig.RigError, match=f"pylyp.{where} is missing"):
        drawn_rig.load(root)


@pytest.mark.parametrize("leg", ["leg-front", "leg-back"])
@pytest.mark.parametrize("joint", ["hip", "knee"])
def test_a_missing_joint_of_a_view_fails_by_name(tmp_path, leg, joint):
    root = _copy(tmp_path)
    _edit(root, lambda d: d["heroes"]["pylyp"]["views"]["side"]["legs"][leg].pop(joint))
    with pytest.raises(drawn_rig.RigError, match=f"pylyp.views.side.legs.{leg}.{joint} is missing"):
        drawn_rig.load(root)


def test_a_missing_part_or_face_is_named(tmp_path):
    root = _copy(tmp_path)
    svg = root / "characters/drawn/pylyp.svg"
    text = svg.read_text(encoding="utf-8")
    text = text.replace('id="arm-back"', 'id="arm-x"').replace('id="mouth-wide"', 'id="m"')
    svg.write_text(text, encoding="utf-8")
    found = drawn_rig.problems(root)
    assert any("lacks part ids arm-back" in p for p in found)
    assert any("head lacks mouth-wide" in p for p in found)


def test_a_move_the_adapter_does_not_draw_is_named(tmp_path):
    root = _copy(tmp_path)
    _edit(root, lambda d: d["heroes"]["pylyp"]["moves"].append("backflip"))
    assert any("move backflip" in p for p in drawn_rig.problems(root))


def test_pylyp_and_bzynka_are_no_longer_missing_for_a_drawn_build():
    missing = style.missing_drawn_art(ROOT, ["pylyp", "bzynka", "medunko", "siryi", "koliuchka"])
    drawn_now = ("pylyp", "bzynka", "medunko", "siryi", "rig.drawn.yaml")
    assert not any(h in m for h in drawn_now for m in missing)
    assert any("characters/drawn/koliuchka.svg" in m for m in missing)
