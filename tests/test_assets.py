import json
import shutil
from pathlib import Path

import jsonschema
import pytest
import yaml

from beekeeper import assets
from beekeeper.cli import main

ROOT = Path(__file__).parent.parent
# Copy of assembly's contract (schemchuk/assembly schema/assets.v1.json at 30d2163).
SCHEMA = json.loads((Path(__file__).parent / "fixtures/assembly/assets.v1.json").read_text())
PLAYS = {"walk", "wave", "sit", "carry", "look_around", "hands_on_hips", "head_shake", "fly"}
PLACES = [p["id"] for p in yaml.safe_load((ROOT / "art/drawn/places.yaml").read_text())]


def shot(n: int, **more) -> dict:
    return {"id": f"s{n}", "frame": [], "place": "hut", **more}


@pytest.fixture
def ep_dir(tmp_path: Path) -> Path:
    """An episode folder as voices, timing, screens and the director leave it."""
    ep = tmp_path / "007-chuzhyi-medok"
    (ep / "voices/de").mkdir(parents=True)
    for name in ("01-pylyp.wav", "02-bzynka.wav"):
        (ep / "voices/de" / name).write_bytes(b"RIFF")
    lines = [
        {"index": 0, "who": None, "speech": None},
        {
            "index": 1,
            "who": "pylyp",
            "speech": {
                "text": "Wie großzügig.",
                "audio": "voices/de/01-pylyp.wav",
                "mouth": "0120",
            },
        },
        {
            "index": 2,
            "who": "bzynka",
            "speech": {"text": "Bss.", "audio": "voices/de/02-bzynka.wav", "mouth": ""},
        },
    ]
    (ep / "timeline-de.json").write_text(json.dumps({"fps": 30, "lines": lines}))
    for name in ("phone", "monitor"):
        folder = ep / "screens/de" / name
        folder.mkdir(parents=True)
        for file in ("layer-1-room.svg", f"layer-2-{name}.svg", "still.png"):
            (folder / file).write_text("x")
    plan = {
        "shots": [
            shot(1, moves=[{"who": "bzynka", "move": "walk", "from": "left", "to": "right"}]),
            shot(2, moves=[{"who": "pylyp", "move": "typing"}, {"who": "siryi", "move": "fly"}]),
            shot(
                3, moves=[{"who": "koliuchka", "move": "wave"}, {"who": "medunko", "move": "wave"}]
            ),
        ]
    }
    (ep / "plan-de.json").write_text(json.dumps(plan))
    return ep


def test_the_document_follows_assemblys_contract(ep_dir):
    doc, _ = assets.build(ep_dir, "de", PLAYS)
    jsonschema.validate(doc, SCHEMA)
    assert doc["contract"] == "assets/v1.5"
    assert doc["profiles"]["reel"] | {} == assets.PROFILE


def test_every_path_is_a_file_inside_the_episode_folder(ep_dir):
    doc, _ = assets.build(ep_dir, "de", PLAYS)
    paths = [h["svg"] for h in doc["heroes"]]
    paths += [v["svg"] for h in doc["heroes"] for v in (h.get("views") or {}).values()]
    paths += [s["image"] for s in doc["scenes"]]
    paths += [layer["image"] for s in doc["scenes"] for layer in s["layers"]]
    paths += [item["audio"] for item in doc["voice"] + doc["sounds"]]
    for rel in paths:
        full = (ep_dir / rel).resolve()
        assert full.is_relative_to(ep_dir.resolve()) and full.is_file(), rel


def test_heroes_scenes_and_sounds(ep_dir):
    doc, _ = assets.build(ep_dir, "de", PLAYS)
    assert [h["id"] for h in doc["heroes"]] == ["pylyp", "bzynka", "medunko", "siryi", "koliuchka"]
    assert [s["id"] for s in doc["scenes"]] == [*PLACES, "phone", "monitor"]
    apiary = doc["scenes"][PLACES.index("apiary")]
    assert [layer["image"].rsplit("/", 1)[1] for layer in apiary["layers"]] == [
        "layer-1-sky.svg",
        "layer-2-far.svg",
        "layer-3-apiary.svg",
        "layer-4-near.svg",
    ]
    assert {s["id"] for s in doc["sounds"]} == {"phone-buzz", "keyboard", "hedgehog"}


def test_voice_per_spoken_line_with_its_mouth(ep_dir):
    doc, _ = assets.build(ep_dir, "de", PLAYS)
    assert [(v["id"], v["who"], v["text"]) for v in doc["voice"]] == [
        ("l1", "pylyp", "Wie großzügig."),
        ("l2", "bzynka", "Bss."),
    ]
    assert doc["voice"][0]["mouth"] == {"fps": 30, "levels": "0120"}
    assert "mouth" not in doc["voice"][1]
    assert all(v["ai_generated"] for v in doc["voice"])


def test_plan_moves_become_acts_and_what_cannot_play_is_named(ep_dir):
    doc, notes = assets.build(ep_dir, "de", PLAYS)
    assert doc["acts"] == [
        {"hero": "bzynka", "move": "fly", "shot": "s1", "from": "left", "to": "right"},
        {"hero": "siryi", "move": "walk", "shot": "s2"},
        {"hero": "medunko", "move": "wave", "shot": "s3"},
    ]
    assert notes == [
        "shot s2: pylyp 'typing' is not played, left out",
        "shot s3: koliuchka 'wave' is not played, left out",
    ]


def test_a_movement_assembly_learns_is_played(ep_dir):
    doc, notes = assets.build(ep_dir, "de", PLAYS | {"typing"})
    assert {"hero": "pylyp", "move": "typing", "shot": "s2"} in doc["acts"]
    assert len(notes) == 1


def test_no_plan_or_no_voice_fails_by_name(ep_dir):
    (ep_dir / "voices/de/02-bzynka.wav").unlink()
    with pytest.raises(assets.AssetsError, match="02-bzynka.wav: no voice"):
        assets.build(ep_dir, "de", PLAYS)
    (ep_dir / "plan-de.json").unlink()
    with pytest.raises(assets.AssetsError, match="no plan: run `director direct`"):
        assets.build(ep_dir, "de", PLAYS)


def test_cli_writes_assets_yaml(ep_dir, monkeypatch, capsys):
    monkeypatch.setattr(assets, "played", lambda _: PLAYS)
    out = ep_dir.parent
    shutil.rmtree(ep_dir / "screens/de/monitor")
    code = main(
        ["assets", str(ROOT / "episodes/007-chuzhyi-medok"), "--lang", "de", "--out", str(out)]
    )
    assert code == 0
    doc = yaml.safe_load((ep_dir / "assets-de.yaml").read_text())
    assert doc["scenes"][-1]["id"] == "phone"
    said = capsys.readouterr().out
    assert "note: de shot s2: pylyp 'typing' is not played" in said
    assert "ok: de ->" in said
