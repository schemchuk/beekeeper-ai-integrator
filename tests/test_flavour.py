"""Brain T17: flavoured lines from his words and the folk library, checked after generation."""

from pathlib import Path

import pytest
import yaml

from beekeeper.cli import main
from beekeeper.episode import EpisodeError, load_cast, load_episode
from beekeeper.factory.brain import Brain, Job, Run
from beekeeper.factory.flavour import CONFIG, DEFAULTS, check, folk_block, load_folk, load_rules

REPO = Path(__file__).resolve().parent.parent
CAST = load_cast(REPO / "characters/cast.yaml")
SOURCE = REPO / "episodes/003-vechir-z-sirym/episode.yaml"
# lines of episode 003 (0-based): pylyp 1 3 5 7 10, siryi 2 4 9, bzynka 6; 0 and 8 on screen


def ulid(n: int) -> str:
    return "01" + "A" * 23 + "123456789"[n]


SAYING, JOKE, EDGE1, EDGE2, EDGE3, MAT, QUOTED = (ulid(i) for i in range(7))
QUOTE = "Гарна пані, як у шапці з пір'ям сидить на тину"


def item(root: Path, kind: str, id: str, text: str, rude="none", rights="public-domain"):
    folder = root / "folk" / kind
    folder.mkdir(parents=True, exist_ok=True)
    head = {"id": id, "kind": kind, "text": text, "rude": rude, "rights": rights}
    head |= {"source": {"title": "test"}, "tags": []}
    body = "---\n" + yaml.safe_dump(head, allow_unicode=True) + "---\n"
    (folder / f"{id}.md").write_text(body, encoding="utf-8")


@pytest.fixture
def data(tmp_path):
    root = tmp_path / "brain"
    item(root, "saying", SAYING, "Як лисому гребінь")
    item(root, "humour", JOKE, "Тю на тебе, куме")
    item(root, "word", EDGE1, "Срака мерзне", rude="edge")
    item(root, "word", EDGE2, "Всрався з переляку", rude="edge")
    item(root, "word", EDGE3, "Курва мати", rude="edge")
    item(root, "saying", MAT, "Мат для довідки", rude="mat")
    item(root, "humour", QUOTED, QUOTE, rights="quoted")
    return root


def episode(tmp_path, marks: dict[int, str], swap: dict[int, str] | None = None):
    raw = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    for i, mark in marks.items():
        raw["lines"][i]["flavour"] = mark
    for i, text in (swap or {}).items():
        raw["lines"][i]["ua"] = text
    path = tmp_path / "episode.yaml"
    path.write_text(yaml.safe_dump(raw, allow_unicode=True), encoding="utf-8")
    return load_episode(path, CAST)


GOOD = {1: "his", 3: "his", 5: f"folk:{SAYING}", 2: f"folk:{JOKE}", 4: f"folk:{EDGE1}", 6: "his"}


def test_a_script_with_both_marks_passes(tmp_path, data):
    ep = episode(tmp_path, GOOD)
    assert check(ep, load_folk(data), require=True) == []


def test_mat_fails_by_mark_and_by_text(tmp_path, data):
    ep = episode(tmp_path, {**GOOD, 4: f"folk:{MAT}"})
    assert any("мат (rude: mat)" in p for p in check(ep, load_folk(data)))
    ep = episode(tmp_path, GOOD, swap={7: "Та ну його нахуй, той звіт."})
    assert any(p.startswith("lines[8].ua: мат") for p in check(ep, load_folk(data)))


def test_folk_edge_words_are_not_mat(tmp_path, data):
    ep = episode(tmp_path, GOOD, swap={7: "Срака мерзне, курва, всрався, сцяти хочеться."})
    assert check(ep, load_folk(data)) == []


def test_a_quoted_item_never_goes_in_verbatim(tmp_path, data):
    ep = episode(tmp_path, GOOD, swap={9: f"А {QUOTE.lower()}, ото так."})
    found = check(ep, load_folk(data))
    assert found == [f"lines[10].ua: verbatim from a rights: quoted item {QUOTED}"]
    ep = episode(tmp_path, {**GOOD, 2: f"folk:{QUOTED}"})
    assert any("rights: quoted, a sample of manner only" in p for p in check(ep, load_folk(data)))


def test_six_words_of_a_long_quoted_item_are_enough(tmp_path, data):
    ep = episode(tmp_path, GOOD, swap={9: "Пані, як у шапці з пір'ям, бачу я."})
    assert len(check(ep, load_folk(data))) == 1


def test_wrong_shares_fail(tmp_path, data):
    all_folk = {i: f"folk:{SAYING}" for i in (1, 3, 5, 7, 10)}
    found = check(episode(tmp_path, {**all_folk, 6: "his"}), load_folk(data))
    assert found == [
        "flavour: pylyp (his hero) have 0 of 5 flavoured lines from his words, "
        "want 3 (60% his, 40% library, ±1)"
    ]
    all_his = {2: "his", 4: "his", 9: "his", 6: "his", 1: "his", 3: "his", 5: f"folk:{JOKE}"}
    found = check(episode(tmp_path, all_his), load_folk(data))
    assert found == [
        "flavour: the other heroes have 4 of 4 flavoured lines from his words, "
        "want 1 (30% his, 70% library, ±1)"
    ]


def test_at_most_two_edge_lines(tmp_path, data):
    marks = {**GOOD, 2: f"folk:{EDGE2}", 9: f"folk:{EDGE3}"}
    found = check(episode(tmp_path, marks), load_folk(data))
    assert "flavour: 3 lines of edge лайка, at most 2" in found


def test_a_new_script_needs_both_marks(tmp_path, data):
    ep = episode(tmp_path, {1: "his", 3: "his"})
    assert check(ep, load_folk(data)) == []
    assert check(ep, load_folk(data), require=True) == [
        "flavour: no line marked 'folk:<id>'; take sayings from the library"
    ]


def test_unknown_id_and_missing_library(tmp_path, data):
    ep = episode(tmp_path, {**GOOD, 2: f"folk:{ulid(8)}"})
    assert f"lines[3].flavour: folk:{ulid(8)} is not in the folk library" in check(
        ep, load_folk(data)
    )
    assert load_folk(tmp_path / "nothing") is None
    assert any("not on this machine" in p for p in check(ep, None))


def test_the_mark_is_one_source_of_a_spoken_line(tmp_path):
    with pytest.raises(EpisodeError) as e:
        episode(tmp_path, {1: f"his+folk:{SAYING}", 0: "his"})
    text = str(e.value)
    assert "lines[1].flavour: must be 'his' or 'folk:<id>' (one source)" in text
    assert "lines[0].flavour: only a spoken line has a flavour" in text


def test_rules_live_in_config(tmp_path):
    assert load_rules(REPO / CONFIG) == DEFAULTS
    assert load_rules(tmp_path / "missing.yaml") == DEFAULTS
    bad = tmp_path / "bad.yaml"
    bad.write_text("hero_his: 0.6\nshare: 1\n")
    with pytest.raises(ValueError, match="unknown keys"):
        load_rules(bad)


def test_the_prompt_block_has_no_mat_and_quoted_only_as_manner(data):
    block = folk_block("Пилип і кум", data)
    assert f"- {SAYING} | saying | none | Як лисому гребінь" in block
    assert f"- {EDGE1} | word | edge | Срака мерзне" in block
    assert "Мат для довідки" not in block and MAT not in block
    manner = block.split("Samples of manner only")[1]
    assert f"«{QUOTE}»" in manner and QUOTED not in block
    assert "not on this machine" in folk_block("", data / "nothing")


def test_folk_jobs_get_the_library_with_the_prompt(tmp_path):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "x.md").write_text("Prompt.")
    (tmp_path / "prompts" / "x.schema.json").write_text('{"type": "object"}')
    seen = []

    def runner(args, stdin, cwd, timeout):
        seen.append(stdin)
        return Run(0, '{"subtype": "success", "structured_output": {}}', "")

    brain = Brain(
        tmp_path, runner=runner, speech=lambda: "HIS", folk=lambda task: f"FOLK for {task}"
    )
    brain.ask(Job("x", voice=True, folk=True), "task")
    brain.ask(Job("x"), "task")
    assert "HIS" in seen[0] and "FOLK for task" in seen[0]
    assert seen[0].index("HIS") < seen[0].index("FOLK") < seen[0].index("task")
    assert "FOLK" not in seen[1]


def test_cli_flavour(tmp_path, data, monkeypatch, capsys):
    monkeypatch.setenv("BRAIN_DATA", str(data))
    episode(tmp_path, GOOD)
    path = str(tmp_path / "episode.yaml")
    assert main(["flavour", path, "--require"]) == 0
    assert "pylyp: 2 his / 1 folk; others: 1 his / 2 folk" in capsys.readouterr().out
    episode(tmp_path, {**GOOD, 4: f"folk:{MAT}"})
    assert main(["flavour", path]) == 1
    assert "1 problem(s)" in capsys.readouterr().err


def test_the_prompt_keeps_the_items_the_task_already_uses(data):
    """The pick itself is tested in the brain (T18); here: the task is topic, seed and keep."""
    block = folk_block(f"edit: line 3 is folk:{JOKE}", data)
    assert block.splitlines()[1] == f"- {JOKE} | humour | none | Тю на тебе, куме"
    assert folk_block("task one", data) == folk_block("task one", data)
