"""The drawn locations (T48): layers on the full 9:16 canvas, the heroes' line, a screen in
every picture, a flattened still, and the files are what `tools/drawn_scenes.py` draws."""

import importlib.util
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCENES = ROOT / "art/drawn/scenes"
NS = "{http://www.w3.org/2000/svg}"

spec = importlib.util.spec_from_file_location("drawn_scenes", ROOT / "tools/drawn_scenes.py")
drawn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drawn)


def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", head[16:24])


@pytest.mark.parametrize("scene", sorted(drawn.SCENES))
def test_scene_has_layers_far_to_near_and_a_still(scene):
    folder = SCENES / scene
    layers = sorted(folder.glob("layer-*.svg"))
    assert len(layers) >= 2
    assert [int(p.name.split("-")[1]) for p in layers] == list(range(1, len(layers) + 1))
    for layer in layers:
        root = ET.parse(layer).getroot()
        assert root.get("viewBox") == "0 0 1080 1920"
        assert not list(root.iter(f"{NS}image")), f"{layer.name}: flat vector shapes only"
    assert png_size(folder / "still.png") == (1080, 1920)


@pytest.mark.parametrize("scene", sorted(drawn.SCENES))
def test_scene_uses_the_heroes_line_and_shows_a_screen(scene):
    text = "".join(p.read_text(encoding="utf-8") for p in (SCENES / scene).glob("layer-*.svg"))
    assert f'stroke="{drawn.INK}"' in text
    assert drawn.CYAN in text and drawn.SCREEN in text  # a monitor a hero can stand at


@pytest.mark.parametrize("scene", sorted(drawn.SCENES))
def test_files_are_what_the_tool_draws(scene):
    for name, text in drawn.SCENES[scene]().items():
        assert (SCENES / scene / f"{name}.svg").read_text(encoding="utf-8") == text, (
            f"{scene}/{name}.svg is stale: run tools/drawn_scenes.py"
        )


def test_every_catalogue_place_drawn_so_far_is_in_the_catalogue():
    catalogue = (ROOT / "docs/art/drawn-style.md").read_text(encoding="utf-8")
    for scene in drawn.SCENES:
        assert f"`{scene}`" in catalogue
