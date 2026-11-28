"""Brain T11: jobs read his words from the brain's data clone, never from this repo."""

from pathlib import Path

from beekeeper.factory.brain import Brain, Job, Run
from beekeeper.factory.speech import STORY_LIMIT, data_path, his_words


def entry(root: Path, kind: str, name: str, text: str, note: str = "") -> None:
    folder = root / "entries" / kind
    folder.mkdir(parents=True, exist_ok=True)
    head = f"---\nid: {name}\nkind: {kind}\ntext: {text!r}\nstatus: new\n---\n"
    (folder / f"{name}.md").write_text(head + note + "\n", encoding="utf-8")


def test_his_words_from_entries(tmp_path):
    entry(tmp_path, "phrase", "A", "Бджола мала, а мед носить", "Said about small work.")
    entry(tmp_path, "story", "B", "а було таке " * 100)
    (tmp_path / "entries" / "phrase" / "broken.md").write_text("no front matter")
    block = his_words(tmp_path)
    lines = block.splitlines()
    assert lines[0] == "- [phrase] «Бджола мала, а мед носить» (Said about small work.)"
    assert lines[1].startswith("- [story] «а було таке") and lines[1].endswith(" …»")
    assert len(lines[1]) < STORY_LIMIT + 20 and len(lines) == 2


def test_without_the_brain_the_job_goes_on(tmp_path):
    assert "not on this machine" in his_words(tmp_path / "nothing")


def test_data_path_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("BRAIN_DATA", str(tmp_path))
    assert data_path() == tmp_path


def test_voice_jobs_get_his_words_with_the_prompt(tmp_path):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "x.md").write_text("Prompt.")
    (tmp_path / "prompts" / "x.schema.json").write_text('{"type": "object"}')
    seen = []

    def runner(args, stdin, cwd, timeout):
        seen.append(stdin)
        return Run(0, '{"subtype": "success", "is_error": false, "structured_output": {}}')

    brain = Brain(tmp_path, runner=runner, speech=lambda: "- [phrase] «слово»")
    brain.ask(Job("x", voice=True), "task")
    brain.ask(Job("x"), "task")
    assert "How Volodymyr speaks" in seen[0] and "«слово»" in seen[0]
    assert "How Volodymyr speaks" not in seen[1]
