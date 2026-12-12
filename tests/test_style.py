from pathlib import Path

import pytest

from beekeeper import cli, style

ROOT = Path(__file__).resolve().parents[1]
EP_007 = ROOT / "episodes" / "007-chuzhyi-medok"


def write_style(root: Path, text: str) -> None:
    (root / "characters").mkdir(parents=True, exist_ok=True)
    (root / "characters" / "style.yaml").write_text(text, encoding="utf-8")


def test_no_file_means_classic(tmp_path):
    assert style.load(tmp_path) == style.Style("classic", "default")


def test_the_repo_builds_drawn():
    """His "так" to the pilot (T55): the release builds drawn; rollback is this one word."""
    assert style.load(ROOT) == style.Style("drawn", "characters/style.yaml")


def test_file_says_drawn(tmp_path):
    write_style(tmp_path, "style: drawn\n")
    assert style.load(tmp_path).name == "drawn"


@pytest.mark.parametrize("text", ["style: comic\n", "heroes: drawn\n", "- drawn\n", "style: [\n"])
def test_bad_file_fails_by_name(tmp_path, text):
    write_style(tmp_path, text)
    with pytest.raises(style.StyleError, match="characters/style.yaml"):
        style.load(tmp_path)


def test_flag_wins_over_file(tmp_path):
    write_style(tmp_path, "style: classic\n")
    assert style.pick(tmp_path, "drawn") == style.Style("drawn", "--style")
    assert style.pick(tmp_path, None).name == "classic"


def test_missing_drawn_art_names_each_piece(tmp_path):
    missing = style.missing_drawn_art(tmp_path, ["bzynka", "pylyp"])
    assert any("rig.drawn.yaml" in m for m in missing)
    assert any("characters/drawn/pylyp.svg" in m for m in missing)
    assert any("characters/drawn/bzynka.svg" in m for m in missing)
    assert any("art/drawn/places.yaml" in m for m in missing)


def test_all_drawn_art_present(tmp_path):
    for rel in [
        "characters/drawn/rig.drawn.yaml",
        "characters/drawn/pylyp.svg",
        "art/drawn/places.yaml",
    ]:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x", encoding="utf-8")
    assert style.missing_drawn_art(tmp_path, ["pylyp"]) == []


def test_build_drawn_without_art_fails_by_name(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "cmd_voices", lambda *a: pytest.fail("classic step ran"))
    status = cli.main(
        [
            "build",
            str(EP_007),
            "--cast",
            str(ROOT / "characters" / "cast.yaml"),
            "--style",
            "drawn",
            "--out",
            str(tmp_path / "out"),
        ]
    )
    err = capsys.readouterr().err
    assert status == 1
    assert "style drawn (--style) has no drawn art yet" in err
    assert "characters/drawn/pylyp.svg" in err
    assert not (tmp_path / "out").exists()


def test_build_reads_drawn_from_file(tmp_path, monkeypatch, capsys):
    write_style(tmp_path, "style: drawn\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "cmd_voices", lambda *a: pytest.fail("classic step ran"))
    status = cli.main(["build", str(EP_007), "--cast", str(ROOT / "characters" / "cast.yaml")])
    assert status == 1
    assert "style drawn (characters/style.yaml)" in capsys.readouterr().err


def test_build_classic_runs_todays_steps(tmp_path, monkeypatch):
    write_style(tmp_path, "style: classic\n")
    monkeypatch.chdir(tmp_path)
    ran = []
    for step in ["cmd_voices", "cmd_timing", "cmd_render", "cmd_post", "cmd_check"]:
        monkeypatch.setattr(cli, step, lambda *a, _s=step: ran.append(_s) or 0)
    assert cli.main(["build", str(EP_007)]) == 0
    assert ran == ["cmd_voices", "cmd_timing", "cmd_render", "cmd_post", "cmd_check"]


def test_build_with_a_bad_style_file_stops(tmp_path, monkeypatch, capsys):
    write_style(tmp_path, "style: comic\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "cmd_voices", lambda *a: pytest.fail("classic step ran"))
    assert cli.main(["build", str(EP_007)]) == 1
    assert "'comic' is not one of classic, drawn" in capsys.readouterr().err
