import json
from pathlib import Path

import jsonschema
import pytest
import yaml

from beekeeper import beats
from beekeeper.cli import main
from beekeeper.episode import load_cast, load_episode
from blocks import COVER_POST

ROOT = Path(__file__).parent.parent
EP_007 = ROOT / "episodes/007-chuzhyi-medok"
# Copy of the director's contract (schemchuk/director schema/script.v1.json at 6f813d2).
SCHEMA = json.loads((Path(__file__).parent / "fixtures/director/script.v1.json").read_text())


def fake_timeline(ep, lang: str, fps: int = 30) -> dict:
    """A timeline as `beekeeper timing` writes it: spoken lines 2 s each, 1 s otherwise."""
    lines, frame = [], 15
    for i, line in enumerate(ep.lines):
        text = line.text.get(lang)
        end = frame + (60 if text else 30)
        speech = {"text": text, "audio": f"voices/{lang}/{i}.wav", "start": frame, "end": end}
        lines.append({"index": i, "who": line.who, "speech": speech if text else None})
        frame = end + 8
    return {"format": 1, "fps": fps, "duration": frame + 90, "lines": lines}


@pytest.fixture(scope="module")
def ep007():
    return load_episode(EP_007, load_cast(ROOT / "characters/cast.yaml"))


@pytest.mark.parametrize("lang", ["de", "ua"])
def test_007_gives_a_valid_script(ep007, lang):
    doc = beats.script(ep007, lang, fake_timeline(ep007, lang))
    jsonschema.validate(doc, SCHEMA)
    assert doc["contract"] == "script/v1.1"
    assert doc["language"] == {"de": "de", "ua": "uk"}[lang]
    assert doc["title"] == ep007.title[lang]
    events = [e for b in doc["beats"] for e in b["events"]]
    # every item once, in order; spoken lines word for word with the stats ids
    assert [int(e["id"][1:]) for e in events] == list(range(len(ep007.lines)))
    for e in events:
        line = ep007.lines[int(e["id"][1:])]
        if e["kind"] == "line":
            assert e["id"].startswith("l")
            assert e["text"] == line.text[lang].strip()
            assert e["speaker"] == line.who
            assert e["length_s"] == 2.0
        else:
            assert e["id"].startswith("a") and e["text"]
    roles = [b["role"] for b in doc["beats"]]
    assert roles[0] == "hook" and roles[-1] == "payoff"
    # Колючка is always about, even with no line (T59)
    assert {c["id"] for c in doc["cast"]} == {"pylyp", "siryi", "bzynka", "medunko", "koliuchka"}


def test_screen_text_is_in_the_scripts_language(ep007):
    de = beats.script(ep007, "de", fake_timeline(ep007, "de"))
    hook = de["beats"][0]["events"][0]
    assert hook["kind"] == "action"
    assert "Ihr Skript + unser Logo" in hook["text"]
    assert "Партнерство" not in json.dumps(de, ensure_ascii=False)


def test_beats_follow_hook_middle_payoff(tmp_path):
    lines = "\n".join(
        f'  - who: pylyp\n    ua: "Рядок {i}"\n    de: "Zeile {i}"\n'
        f"    shot: {{scene: {'den' if i == 4 else 'hut'}, camera: medium"
        + (", at: hook" if i == 1 else "")
        + "}"
        for i in range(8)
    )
    (tmp_path / "episode.yaml").write_text(
        f'id: "900"\nslug: t\ntitle: {{ua: "Т", de: "T"}}\n{COVER_POST}lines:\n{lines}\n',
        encoding="utf-8",
    )
    ep = load_episode(tmp_path, {"pylyp"})
    assert beats.groups(ep) == [
        ("hook", [0, 1]),
        ("setup", [2, 3]),  # cut where the scene changes
        ("build", [4]),
        ("turn", [5, 6]),
        ("payoff", [7]),
    ]


def test_a_stale_timeline_fails_by_name(ep007):
    timeline = fake_timeline(ep007, "de")
    timeline["lines"][1]["speech"]["text"] = "old words"
    with pytest.raises(beats.BeatsError, match="timeline-de.json line 1"):
        beats.script(ep007, "de", timeline)
    timeline["lines"].pop()
    with pytest.raises(beats.BeatsError, match="stale"):
        beats.script(ep007, "de", timeline)


def test_cli_writes_both_languages(ep007, tmp_path, capsys):
    ep_dir = tmp_path / "007-chuzhyi-medok"
    ep_dir.mkdir()
    (ep_dir / "timeline-de.json").write_text(json.dumps(fake_timeline(ep007, "de")))
    cast = str(ROOT / "characters/cast.yaml")
    args = ["beats", str(EP_007), "--cast", cast, "--out", str(tmp_path)]
    assert main(args) == 1  # no UA timeline yet: named, DE still written
    assert "timeline-ua.json: no timeline" in capsys.readouterr().err
    (ep_dir / "timeline-ua.json").write_text(json.dumps(fake_timeline(ep007, "ua")))
    assert main(args) == 0
    for lang in ("de", "ua"):
        jsonschema.validate(json.loads((ep_dir / f"script-{lang}.json").read_text()), SCHEMA)


def test_places_catalogue_is_the_art_specs_locations():
    places = yaml.safe_load((ROOT / "art/drawn/places.yaml").read_text(encoding="utf-8"))
    ids = [p["id"] for p in places]
    assert ids == [
        "apiary", "queen-lab", "wintering-cellar", "workshop", "veranda", "fair", "hut", "den",
    ]  # fmt: skip
    assert all(set(p) == {"id", "about"} and p["about"].strip() for p in places)
    spec = (ROOT / "docs/art/drawn-style.md").read_text(encoding="utf-8")
    assert all(f"`{i}`" in spec for i in ids)
