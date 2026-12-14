"""Growth levers (T40): `growth.yaml` in range, today's values keep today's behaviour, and a
changed value changes what the factory does. Tests read the levers of 2026-12-04
(`tests/fixtures/growth.yaml`); the live file only has to be in range: the producer moves
it (T58)."""

import shutil
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from beekeeper import episode, growth, timing
from beekeeper.cli import main
from beekeeper.factory import calendar
from beekeeper.factory.calendar import BERLIN
from beekeeper.factory.service import Levers
from beekeeper.factory.slots import load_slots
from test_script import NIGHT, answer, episode_yaml, make, make_root
from test_timing import EPISODE, clips

REPO = Path(__file__).resolve().parent.parent
TODAY = REPO / "tests/fixtures"  # growth.yaml of 2026-12-04


def data():
    return yaml.safe_load((TODAY / "growth.yaml").read_text(encoding="utf-8"))


def write(root, value):
    (root / "growth.yaml").write_text(yaml.safe_dump(value, allow_unicode=True), encoding="utf-8")


def test_the_repo_file_is_in_range():
    assert growth.problems(yaml.safe_load((REPO / "growth.yaml").read_text("utf-8"))) == []


def test_todays_file_is_today():
    levers = growth.load(TODAY)
    assert levers.weekdays == calendar.RELEASE_WEEKDAYS
    assert levers.release == calendar.RELEASE_TIME
    assert (levers.min_s, levers.max_s) == growth.TODAY_LENGTH
    assert levers.cover_s == timing.COVER_SECONDS
    assert levers.end_card_s == timing.END_CARD_MIN
    assert levers.hashtags == episode.HASHTAGS == growth.TODAY_HASHTAGS
    assert levers.script_note() == ""


def test_todays_episodes_sit_inside_todays_levers():
    levers = growth.load(TODAY)
    for path in sorted(REPO.glob("episodes/*/episode.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if "target_length" not in raw:
            continue
        tags = len(raw.get("post", {}).get("hashtags", [])) or levers.hashtags[0]
        assert levers.episode_problems(raw["target_length"], tags) == [], path


@pytest.mark.parametrize(
    "path, value, message",
    [
        (("release", "weekdays"), [], "release.weekdays"),
        (("release", "weekdays"), [1, 1], "release.weekdays"),
        (("release", "weekdays"), [7], "release.weekdays"),
        (("release", "time"), "05:30", "outside 06:00-22:00"),
        (("release", "time"), "8:00", "HH:MM"),
        (("length", "min_s"), 10, "length.min_s"),
        (("length", "max_s"), 61, "length.max_s"),
        (("length", "min_s"), 50, "below length.max_s"),
        (("cover_hold_s",), 1.5, "cover_hold_s"),
        (("end_card_s",), 1, "end_card_s"),
        (("hashtags", "max"), 6, "hashtags.max"),
        (("hashtags", "min"), 5, None),
        (("hashtags", "min"), 2, "hashtags.min"),
        (("briefs", "hook"), "x" * 301, "at most 300"),
        (("briefs", "hook"), "one\n\ntwo", "one paragraph"),
        (("briefs", "topics"), "more bees", "unknown brief"),
        (("shorts",), True, "unknown key"),
    ],
)
def test_out_of_range_values_are_named(path, value, message):
    raw = data()
    node = raw
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    found = growth.problems(raw)
    if message is None:
        assert found == []
    else:
        assert any(message in p for p in found), found


def test_cli_fails_on_a_broken_file(tmp_path, capsys):
    raw = data()
    raw["release"]["time"] = "23:00"
    write(tmp_path, raw)
    assert main(["growth", "--root", str(tmp_path)]) == 1
    assert "outside 06:00-22:00" in capsys.readouterr().err
    assert main(["growth", "--root", str(REPO)]) == 0
    assert main(["growth", "--root", str(tmp_path / "none")]) == 1


def test_a_changed_rhythm_moves_the_next_slots(tmp_path):
    raw = data()
    raw["release"] = {"weekdays": [5], "time": "18:00"}
    write(tmp_path, raw)
    alerts = []
    Levers(tmp_path, alerts.append).tick()
    saturday = datetime(2026, 12, 5, 18, tzinfo=BERLIN)
    assert calendar.next_release_slot(datetime(2026, 12, 1, tzinfo=BERLIN)) == saturday
    assert alerts == []


def test_a_broken_file_keeps_the_last_rhythm_and_is_told_once(tmp_path):
    raw = data()
    raw["release"]["weekdays"] = [5]
    write(tmp_path, raw)
    alerts = []
    levers = Levers(tmp_path, alerts.append)
    levers.tick()
    raw["release"]["weekdays"] = [9]
    write(tmp_path, raw)
    levers.tick()
    levers.tick()
    assert calendar.rhythm().weekdays == (5,)
    assert len(alerts) == 1 and "growth.yaml" in alerts[0]


def test_cover_and_end_card_follow_the_levers(tmp_path):
    path = tmp_path / "episode.yaml"
    path.write_text(EPISODE, encoding="utf-8")
    ep = episode.load_episode(path, {"pylyp", "bee"})
    today = timing.build_timeline(ep, clips(), "ua")
    same = timing.build_timeline(ep, clips(), "ua", cover_s=0.5, end_card_s=3.0)
    assert same == today
    longer = timing.build_timeline(ep, clips(), "ua", cover_s=1.0, end_card_s=6.0)
    assert longer["cover"]["end"] == timing.frames(1.0)
    card = longer["end_card"]
    assert card["end"] - card["start"] == timing.frames(6.0)
    assert longer["duration"] > today["duration"]


def test_today_the_script_job_gets_no_note(tmp_path):
    root = make_root(tmp_path)
    scripts, brain, *_ = make(root, answer())
    scripts.tick(NIGHT)
    assert "growth.yaml" not in brain.tasks[0]


def test_a_brief_and_a_length_reach_the_script_job_and_its_check(tmp_path):
    root = make_root(tmp_path)
    raw = data()
    raw["length"] = {"min_s": 20, "max_s": 30}
    raw["briefs"]["hook"] = "Open on the pain in the first second."
    write(root, raw)
    good = episode_yaml(**{"target_length: 35-45 s": "target_length: 20-30 s"})
    scripts, brain, _, _, alerts = make(root, answer(), answer(text=good))
    scripts.tick(NIGHT)
    first, second = brain.tasks
    assert "- Length: 20-30 seconds" in first
    assert "- Hook: Open on the pain in the first second." in first
    assert "target_length 35-45 s must sit inside 20-30 s (growth.yaml)" in second
    (slot,) = load_slots(root / "factory/slots.yaml").items
    assert slot.episode == "004-vovchyi-dub" and alerts == []


def test_a_broken_file_stops_the_script_job_with_its_reason(tmp_path):
    root = make_root(tmp_path)
    shutil.copy(REPO / "growth.yaml", root / "growth.yaml")
    (root / "growth.yaml").write_text("release: [", encoding="utf-8")
    scripts, brain, _, _, alerts = make(root, answer())
    scripts.tick(NIGHT)
    assert brain.tasks == []
    assert alerts and "growth.yaml" in alerts[0]
