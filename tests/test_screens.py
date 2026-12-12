"""Screens as places (T50): per episode and language, the drawn phone and monitor
close-ups carry the episode's text word for word, and the episode's copy of the catalogue
names them."""

import importlib.util
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

import pytest
import yaml

from beekeeper import screens
from beekeeper.cli import main
from beekeeper.episode import load_cast, load_episode

ROOT = Path(__file__).parent.parent
EPISODES = sorted(ROOT.glob("episodes/*/episode.yaml"))
CAST = ROOT / "characters/cast.yaml"


def episode(name: str):
    return load_episode(ROOT / f"episodes/{name}/episode.yaml", load_cast(CAST))


def words(text: str) -> list[str]:
    """The words a screen must show; a notification's sender and time sit above it."""
    if note := screens.NOTIFICATION.match(text):
        text = f"{note[2]} {note[1]} {note[3]}"
    plain = "".join(" " if screens._wide(c) else c for c in text if c not in screens.DROP)
    return plain.split()


def test_phone_takes_onscreen_texts_or_the_quote_of_the_reply():
    ep = episode("002-medunko-v-splyachtsi")
    assert screens.texts(ep, "de")["phone"] == [
        "03:12  Medunko: Guten Tag 🐻",
        "einen Löffel",
        "einen halben",
        "nur mal riechen",
        "Vielen Dank für Ihr Interesse an unserem Honig. Wir haben Ihre Anfrage für"
        " zukünftige Saisons gespeichert.",
    ]
    ep = episode("006-dulya-z-makom")
    assert screens.texts(ep, "ua")["phone"] == ["Купив би, та купила нема."]
    assert screens.texts(ep, "de")["phone"] == [
        "Würden ja gern kaufen, aber das Budget ist leider aus."
    ]


def test_monitor_takes_the_onscreen_texts_of_monitor_shots_in_order():
    ep = episode("006-dulya-z-makom")
    assert screens.texts(ep, "ua")["monitor"] == [
        "Тема: Маленьке тестове завдання 🙂\nВся бухгалтерія + склад + пошта. Безкоштовно.",
        "Проба ✅ 1 звіт · працює сам\nРешта: пропозиція у вкладенні 📎",
    ]
    assert "phone" not in screens.texts(episode("005-kobyli-lehshe"), "ua")


@pytest.mark.parametrize("path", EPISODES, ids=lambda p: p.parent.name)
@pytest.mark.parametrize("lang", ["de", "ua"])
def test_every_episode_draws_its_screens_with_its_text(path, lang, tmp_path):
    ep = load_episode(path, load_cast(CAST))
    shown = screens.texts(ep, lang)
    folders = screens.write(ep, tmp_path, lang, png=False)
    assert [f.name for f in folders] == [k for k in ("phone", "monitor") if k in shown]
    for folder in folders:
        layers = sorted(folder.glob("layer-*.svg"))
        assert [p.name.split("-")[1] for p in layers] == ["1", "2"]
        text = ""
        for layer in layers:
            root = ET.parse(layer).getroot()  # well-formed
            assert root.get("viewBox") == "0 0 1080 1920"
            text += layer.read_text(encoding="utf-8")
        assert f'stroke="{screens.INK}"' in text
        for item in shown[folder.name]:
            for word in words(item):
                assert escape(word) in text, f"{folder.name}: {word!r} missing"
    places = yaml.safe_load((tmp_path / f"places-{lang}.yaml").read_text(encoding="utf-8"))
    catalogue = yaml.safe_load(screens.CATALOGUE.read_text(encoding="utf-8"))
    assert places[: len(catalogue)] == catalogue
    added = places[len(catalogue) :]
    assert [p["id"] for p in added] == [f.name for f in folders]
    for place in added:
        for item in shown[place["id"]]:
            assert " ".join(item.split()) in place["about"]


def test_emoji_are_drawn_as_icons_not_left_to_the_font(tmp_path):
    ep = episode("006-dulya-z-makom")
    screens.write(ep, tmp_path, "ua", png=False)
    text = (tmp_path / "screens/ua/monitor/layer-2-laptop.svg").read_text(encoding="utf-8")
    for emoji in "🙂✅📎":
        assert emoji not in text
    assert screens.GREEN in text  # the tick


@pytest.mark.parametrize(
    "text, width",
    [("Wagen diese Woche: 37 Säcke\nPferde: 1", 12), ("Тема: Партнерство 🤝 видимість", 10)],
)
def test_wrap_keeps_every_row_within_the_width_and_loses_nothing(text, width):
    rows = screens.wrap(text, width)
    assert all(screens.cells(r) <= width for r in rows)
    assert "".join(rows).replace(" ", "") == text.replace(" ", "").replace("\n", "")


def test_palette_is_the_locations_palette():
    spec = importlib.util.spec_from_file_location("drawn_scenes", ROOT / "tools/drawn_scenes.py")
    drawn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drawn)
    for name in ("INK", "LINE", "CYAN", "AMBER", "PINK", "SCREEN", "STEEL", "WALL", "WOOD"):
        assert getattr(screens, name) == getattr(drawn, name), name


def test_cli_writes_screens_and_a_still(tmp_path, capsys):
    pytest.importorskip("cairosvg")
    path = ROOT / "episodes/006-dulya-z-makom/episode.yaml"
    assert main(["screens", str(path), "--lang", "de", "--out", str(tmp_path)]) == 0
    assert re.search(r"ok: de phone, monitor -> .*places-de\.yaml", capsys.readouterr().out)
    head = (tmp_path / "006-dulya-z-makom/screens/de/phone/still.png").read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", head[16:24]) == (1080, 1920)
