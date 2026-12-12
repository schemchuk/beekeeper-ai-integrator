"""T53: the drawn build of one language, its caches, the classic fallback, the plan id."""

import json
import subprocess
from pathlib import Path

import pytest
import yaml

from beekeeper import cli, drawn, render, sfx

ROOT = Path(__file__).parent.parent
EP_007 = ROOT / "episodes/007-chuzhyi-medok"
PLAYS = {"walk", "wave", "sit", "carry", "look_around", "hands_on_hips", "head_shake", "fly"}


class FakeRun:
    """Stands in for the director, assembly and ffmpeg: writes what each would write."""

    def __init__(self, fail: str | None = None):
        self.calls: list[list[str]] = []
        self.fail = fail

    def __call__(self, cmd):
        self.calls.append(cmd)
        what = "ffmpeg" if cmd[0] == "ffmpeg" else cmd[cmd.index("--project") + 3]
        if what == "director":
            what = "direct"
        elif what == "assembly":
            what = cmd[cmd.index("assembly") + 1]
        if what == self.fail:
            return subprocess.CompletedProcess(cmd, 1, "", f"{what} broke\n")
        if what == "direct":
            out = Path(cmd[cmd.index("--out") + 1])
            out.write_text(json.dumps({"id": "plan-007-de", "shots": []}), encoding="utf-8")
        elif what == "render":
            reel = Path(cmd[cmd.index("-o") + 1])
            reel.write_bytes(b"drawn mp4")
            record = {"plan": {"id": "plan-007-de", "hash": "0" * 64}}
            drawn.record_path(reel).write_text(json.dumps(record), encoding="utf-8")
        elif what == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"small" if "-crf" in cmd else b"png")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    def names(self):
        return [c[0] if c[0] == "ffmpeg" else c[c.index("--project") + 3 :][:2] for c in self.calls]


@pytest.fixture
def ep_dir(tmp_path):
    ep = tmp_path / "007-chuzhyi-medok"
    ep.mkdir()
    (ep / "script-de.json").write_text("{}", encoding="utf-8")
    (ep / "places-de.yaml").write_text("- {id: hut, about: hut}\n", encoding="utf-8")
    (ep / "voices/de").mkdir(parents=True)
    (ep / "voices/de/01.wav").write_bytes(b"RIFF")
    (ep / "assets-de.yaml").write_text(
        yaml.safe_dump({"voice": [{"id": "l1", "audio": "voices/de/01.wav"}]}), encoding="utf-8"
    )
    return ep


def test_director_hears_only_what_assembly_plays_and_heroes_have():
    moves = drawn.director_moves(PLAYS - {"wave"}, ROOT)
    assert "wave" not in moves  # a hero waves, assembly does not play it here
    assert {"walk", "fly"} <= set(moves)  # the bee's fly, the others' walk
    assert "typing" not in drawn.director_moves(PLAYS, ROOT)  # assembly plays no typing


def test_direct_passes_places_moves_sounds_and_skips_a_rerun(ep_dir, tmp_path):
    run = FakeRun()
    plan, ran = drawn.direct(ep_dir, "de", ["fly", "walk"], tmp_path / "director", run)
    assert ran and plan == ep_dir / "plan-de.json"
    cmd = run.calls[0]
    assert cmd[cmd.index("--places") + 1] == str((ep_dir / "places-de.yaml").resolve())
    assert cmd[cmd.index("--moves") + 1] == "fly,walk"
    assert cmd[cmd.index("--sounds") + 1].split(",") == sorted(sfx.LIBRARY)
    assert drawn.direct(ep_dir, "de", ["fly", "walk"], tmp_path / "director", run)[1] is False
    (ep_dir / "script-de.json").write_text('{"new": 1}', encoding="utf-8")
    assert drawn.direct(ep_dir, "de", ["fly", "walk"], tmp_path / "director", run)[1] is True
    assert len(run.calls) == 2


def test_a_failing_director_raises(ep_dir, tmp_path):
    with pytest.raises(drawn.DrawnError, match="director direct \\(de\\): direct broke"):
        drawn.direct(ep_dir, "de", [], tmp_path / "director", FakeRun(fail="direct"))
    assert not (ep_dir / "plan-de.json.hash").exists()


def test_render_checks_renders_and_skips_when_nothing_changed(ep_dir, tmp_path):
    (ep_dir / "plan-de.json").write_text('{"id": "p"}', encoding="utf-8")
    run = FakeRun()
    reel, ran = drawn.render(ep_dir, "de", tmp_path / "assembly", run=run)
    assert ran and reel.read_bytes() == b"drawn mp4"
    assert [c[c.index("assembly") + 1] for c in run.calls] == ["check", "render"]
    assert reel.with_name("reel_de.mp4.hash").read_text().startswith(drawn.DRAWN_MARK)
    assert drawn.render(ep_dir, "de", tmp_path / "assembly", run=run)[1] is False
    (ep_dir / "voices/de/01.wav").write_bytes(b"RIFF new voice")  # a file the assets name
    assert drawn.render(ep_dir, "de", tmp_path / "assembly", run=run)[1] is True


def test_a_failing_check_renders_nothing(ep_dir, tmp_path):
    (ep_dir / "plan-de.json").write_text('{"id": "p"}', encoding="utf-8")
    run = FakeRun(fail="check")
    with pytest.raises(drawn.DrawnError, match="assembly check \\(de\\)"):
        drawn.render(ep_dir, "de", tmp_path / "assembly", run=run)
    assert len(run.calls) == 1 and not (ep_dir / "reel_de.mp4").exists()


def test_cover_is_frame_zero_of_the_reel(ep_dir):
    (ep_dir / "reel_de.mp4").write_bytes(b"drawn mp4")
    (ep_dir / "cover_de.png.hash").write_text("classic\n")
    run = FakeRun()
    assert drawn.cover(ep_dir, "de", run) == ep_dir / "cover_de.png"
    assert run.calls[0][run.calls[0].index("-frames:v") + 1] == "1"
    assert not (ep_dir / "cover_de.png.hash").exists()


def test_plan_id_comes_from_the_render_record(ep_dir):
    reel = ep_dir / "reel_de.mp4"
    assert drawn.plan_id(reel) is None
    drawn.record_path(reel).write_text(json.dumps({"plan": {"id": "plan-x"}}), encoding="utf-8")
    assert drawn.plan_id(reel) == "plan-x"


def test_a_classic_render_removes_a_drawn_record(tmp_path, monkeypatch):
    ep = tmp_path / "ep"
    ep.mkdir()
    (ep / "timeline-de.json").write_text('{"lines": []}', encoding="utf-8")
    (ep / "reel_de.mp4.render.json").write_text("{}", encoding="utf-8")
    anim = tmp_path / "animation"
    (anim / "node_modules").mkdir(parents=True)
    (anim / "src").mkdir()

    def remotion(cmd, cwd):
        Path(cmd[5]).write_bytes(b"classic mp4")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(render.subprocess, "run", remotion)
    render.render(ep, "de", anim)
    assert not (ep / "reel_de.mp4.render.json").exists()


# --- `beekeeper build --style drawn` ------------------------------------------------------


@pytest.fixture
def drawn_build(tmp_path, monkeypatch):
    """The drawn build with the shared steps stubbed; returns what ran."""
    monkeypatch.chdir(ROOT)
    ran = []
    for step in ("cmd_voices", "cmd_timing", "cmd_post", "cmd_check"):
        monkeypatch.setattr(cli, step, lambda *a, _s=step: ran.append(_s) or 0)
    monkeypatch.setattr(
        render, "render", lambda ep_dir, lang, force: ran.append(f"classic {lang}") or (0, 1)
    )
    monkeypatch.setattr(
        render, "render_cover", lambda ep_dir, lang, force: ran.append(f"cover {lang}") or (0, 1)
    )
    return ran


def build(tmp_path):
    (tmp_path / "007-chuzhyi-medok").mkdir(exist_ok=True)  # the voices step makes it
    return cli.main(["build", str(EP_007), "--style", "drawn", "--out", str(tmp_path)])


def test_drawn_build_runs_both_languages_drawn(drawn_build, tmp_path, monkeypatch):
    monkeypatch.setattr(drawn, "build", lambda ep, d, lang, force: drawn_build.append(lang) or [])
    assert build(tmp_path) == 0
    assert drawn_build == ["cmd_voices", "cmd_timing", "de", "ua", "cmd_post", "cmd_check"]
    assert not (tmp_path / "007-chuzhyi-medok" / render.FALLBACK_FILE).exists()


def test_a_failing_drawn_language_is_built_classic_and_told(drawn_build, tmp_path, monkeypatch):
    def fails_de(ep, d, lang, force):
        if lang == "de":
            raise drawn.DrawnError("assembly render (de): engine died")
        drawn_build.append(lang)
        return []

    monkeypatch.setattr(drawn, "build", fails_de)
    assert build(tmp_path) == 0
    assert drawn_build == [
        "cmd_voices",
        "cmd_timing",
        "classic de",
        "cover de",
        "ua",
        "cmd_post",
        "cmd_check",
    ]
    told = (tmp_path / "007-chuzhyi-medok" / render.FALLBACK_FILE).read_text()
    assert told == "de: assembly render (de): engine died\n"


def test_director_is_kept_off_what_assembly_cannot_render(tmp_path):
    director = tmp_path / "director"
    (director / "schema").mkdir(parents=True)
    shot = {
        "size": {"enum": ["wide", "close"]},
        "angle": {"enum": ["eye", "overhead", "pov"]},
        "move": {"enum": ["static", "crane", "orbit"]},
        "transition": {"enum": ["cut"]},
    }
    schema = {"$defs": {"shot": {"properties": shot}}}
    (director / "schema/shotplan.v1.json").write_text(json.dumps(schema), encoding="utf-8")
    caps = {
        "sizes": ["wide", "close"],
        "angles": ["eye"],
        "moves": ["static"],
        "transitions": ["cut"],
    }
    avoid = drawn.director_avoid(caps, director)
    assert avoid == ["angle:overhead,pov", "move:crane,orbit"]


def test_direct_passes_avoid_and_a_new_avoid_directs_again(ep_dir, tmp_path):
    run = FakeRun()
    drawn.direct(ep_dir, "de", [], tmp_path / "d", run, ["angle:overhead"])
    cmd = run.calls[0]
    assert cmd[cmd.index("--avoid") + 1] == "angle:overhead"
    assert drawn.direct(ep_dir, "de", [], tmp_path / "d", run, ["angle:overhead"])[1] is False
    assert drawn.direct(ep_dir, "de", [], tmp_path / "d", run, ["angle:pov"])[1] is True


def test_a_reel_over_the_size_limit_is_encoded_again(tmp_path, monkeypatch):
    reel = tmp_path / "reel_de.mp4"
    reel.write_bytes(b"x" * 10)
    run = FakeRun()
    monkeypatch.setattr(drawn, "MAX_BYTES", 100)
    assert drawn.shrink(reel, run) is False and run.calls == []
    reel.write_bytes(b"x" * 100)
    assert drawn.shrink(reel, run) is True
    assert reel.read_bytes() == b"small"
    assert run.calls[0][run.calls[0].index("-c:a") + 1] == "copy"
    assert not (tmp_path / "reel_de.shrink.mp4").exists()
