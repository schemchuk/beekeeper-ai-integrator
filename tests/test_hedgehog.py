"""Колючка about the place (his word 2026-12-15, T59)."""

import copy
import json

from beekeeper import hedgehog
from beekeeper.sfx import LIBRARY


def shot(i, place, size="medium", frame=None, **extra):
    return {
        "id": f"s{i}",
        "place": place,
        "size": size,
        "frame": frame or [{"who": "pylyp", "where": "center"}],
        **extra,
    }


def framed(s):
    return [f for f in s["frame"] if f["who"] == "koliuchka"]


def test_open_places_have_him_in_the_background_and_close_shots_do_not():
    plan = {
        "shots": [
            shot(1, "apiary"),
            shot(2, "veranda", "wide"),
            shot(3, "fair", "full"),
            shot(4, "apiary", "close"),
            shot(5, "monitor", "insert"),
        ]
    }
    hedgehog.stage(plan)
    for s in plan["shots"][:3]:
        assert framed(s) == [{"who": "koliuchka", "where": "background"}]
        assert "sound" not in s  # in the background he is not near
    assert not framed(plan["shots"][3]) and not framed(plan["shots"][4])


def test_indoors_he_turns_up_once_only_when_not_seen_outdoors():
    plan = {"shots": [shot(i, "hut") for i in range(1, 6)] + [shot(6, "workshop", "close")]}
    hedgehog.stage(plan)
    assert [s["id"] for s in plan["shots"] if framed(s)] == ["s5"]
    mixed = {"shots": [shot(1, "hut"), shot(2, "apiary"), shot(3, "hut")]}
    hedgehog.stage(mixed)
    assert [s["id"] for s in mixed["shots"] if framed(s)] == ["s2"]
    den = {"shots": [shot(1, "den"), shot(2, "phone", "insert")]}
    hedgehog.stage(den)
    assert not any(framed(s) for s in den["shots"])


def test_coming_near_is_heard_once_and_a_sound_is_kept():
    near = [{"who": "pylyp", "where": "left"}, {"who": "koliuchka", "where": "right"}]
    plan = {
        "shots": [
            shot(1, "apiary"),
            shot(2, "apiary", frame=near),
            shot(3, "apiary", frame=near),  # still near: no second snort
            shot(
                4,
                "hut",
                moves=[{"who": "koliuchka", "move": "walk", "from": "left", "to": "center"}],
                frame=[{"who": "koliuchka", "where": "center"}],
            ),
            shot(5, "apiary"),
            shot(6, "veranda", frame=near, sound="keyboard"),
        ]
    }
    hedgehog.stage(plan)
    assert [s.get("sound") for s in plan["shots"]] == [
        None,
        "hedgehog",
        None,
        None,
        None,
        "keyboard",
    ]
    # the director's staging is kept: he stays where the director put him
    assert framed(plan["shots"][1]) == [{"who": "koliuchka", "where": "right"}]


def test_a_second_run_changes_nothing_and_the_file_is_kept(tmp_path):
    plan = {"shots": [shot(1, "apiary"), shot(2, "hut")]}
    path = tmp_path / "plan-ua.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    assert hedgehog.stage_file(path)
    staged = path.read_text(encoding="utf-8")
    assert hedgehog.stage_file(path) == []
    assert path.read_text(encoding="utf-8") == staged
    again = copy.deepcopy(json.loads(staged))
    assert hedgehog.stage(again) == []


def test_his_sound_is_in_the_library():
    assert hedgehog.SOUND in LIBRARY
