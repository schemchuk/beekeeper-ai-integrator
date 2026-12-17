import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from beekeeper.cli import main
from beekeeper.factory import repack
from beekeeper.factory.brain import BrainAuthError
from beekeeper.factory.calendar import BERLIN
from beekeeper.factory.repack import JOB, Repack, RepackError
from beekeeper.factory.service import Factory
from beekeeper.factory.telegram import Update
from test_factory_service import FakeBot

REPO = Path(__file__).resolve().parent.parent
EP = "005-kobyli-lehshe"
NOW = datetime(2026, 12, 5, 9, 0, tzinfo=BERLIN)
POST = (
    "Ausdrucken, unterschreiben, einscannen, mailen. Jede Woche dasselbe Formular.\n\n"
    "Schreiben Sie alles auf, was sich wiederholt.\n\n#Automatisierung #Python #Mittelstand"
)
DESC = "Ein Gaul, 37 Säcke.\n\nZählen Sie die Minuten.\n\nWelcher Sack zuerst?\n\n#Python #KI #Büro"
SLOTS = f"""slots:
- release: '2026-12-03T08:00:00+01:00'
  state: {{state}}
  idea: {{{{id: 2, title: Weniger Ballast, source: chat, added: '2026-11-28T07:32:07+01:00'}}}}
  episode: {EP}
"""


@pytest.fixture
def root(tmp_path):
    shutil.copy(REPO / "tests/fixtures/growth.yaml", tmp_path / "growth.yaml")
    (tmp_path / "factory").mkdir()
    (tmp_path / "factory/slots.yaml").write_text(SLOTS.format(state="released"), "utf-8")
    (tmp_path / "out" / EP).mkdir(parents=True)
    (tmp_path / "out" / EP / "post_de.txt").write_text(POST + "\n", "utf-8")
    (tmp_path / "episodes" / EP).mkdir(parents=True)
    (tmp_path / "episodes" / EP / "episode.yaml").write_text("id: 005\n", "utf-8")
    return tmp_path


class Brain:
    def __init__(self, *answers):
        self.answers, self.tasks = list(answers), []

    def ask(self, job, task):
        assert job == JOB
        self.tasks.append(task)
        result = self.answers.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class Gh:
    def __init__(self, exists=False, code=0):
        self.exists, self.code, self.created = exists, code, []

    def __call__(self, args, env):
        if args[1] == "view":
            return subprocess.CompletedProcess(args, 0 if self.exists else 1, "", "")
        files = {Path(a).name: Path(a).read_text("utf-8") for a in args if a.startswith("/")}
        self.created.append((args[2], files))
        return subprocess.CompletedProcess(args, self.code, "", "")


def new(title="Ein Gaul, 37 Säcke: was zuerst runter?", description=DESC):
    return {"title": title, "description": description}


def made(root, *answers, gh=None):
    sent = []

    def send(text, buttons=None):
        sent.append((text, buttons))
        return [70 + len(sent)]

    gh = gh or Gh()
    return Repack(Brain(*answers), send, root, gh), sent, gh


def test_default_title_is_postpilots_first_line():
    assert repack.default_title(POST).startswith("Ausdrucken, unterschreiben")


def test_ask_writes_only_a_request(root):
    edit = repack.ask(root, EP, brief=" reach  office managers ", reason="CTR low")
    assert edit.release_tag == f"edit/{EP}-1"
    assert repack.load(root / "work/edits" / f"{EP}-1.yaml").brief == "reach office managers"


def test_only_a_released_short_and_one_open_edit(root):
    (root / "factory/slots.yaml").write_text(SLOTS.format(state="handed_off"), "utf-8")
    with pytest.raises(RepackError, match="not released"):
        repack.ask(root, EP, brief="b", reason="r")
    (root / "factory/slots.yaml").write_text(SLOTS.format(state="released"), "utf-8")
    repack.ask(root, EP, brief="b", reason="r")
    with pytest.raises(RepackError, match="still open"):
        repack.ask(root, EP, brief="b", reason="r")
    with pytest.raises(RepackError, match="at most 300"):
        repack.ask(root, EP, brief="x" * 301, reason="r")


def test_brief_job_tap_release(root):
    worker, sent, gh = made(root, new())
    repack.ask(root, EP, brief="reach office managers", reason="412 views")
    worker.tick(NOW)
    task = worker.brain.tasks[0]
    assert "reach office managers" in task and POST in task and "Hashtags" in task
    text, buttons = sent[-1]
    assert "Стане:\nEin Gaul, 37 Säcke: was zuerst runter?" in text and "412 views" in text
    assert text.endswith(f"Оновлюємо назву й опис {EP}?")
    assert [row[0][1] for row in buttons] == [f"e:ok:{EP}-1", f"e:no:{EP}-1"]

    assert worker.press(f"e:ok:{EP}-1", 71, NOW) == "Правку погоджено."
    tag, files = gh.created[0]
    assert tag == f"edit/{EP}-1"
    assert json.loads(files["manifest.json"]) == {
        "v": 2,
        "kind": "edit",
        "id": f"{EP}-1",
        "release_at": "2026-12-05T08:00:00+00:00",
        "ai": True,
        "target": f"reel/{EP}",
    }
    assert files["description.txt"] == DESC and "AI-generated" not in files["description.txt"]
    assert repack.load(root / "work/edits" / f"{EP}-1.yaml").state == "released"
    assert worker.press(f"e:ok:{EP}-1", 71, NOW) == "Ця кнопка вже не активна."


def test_a_bad_answer_goes_back_three_times_then_fails(root):
    bad = new(description="Kein Hashtag.")
    worker, sent, _ = made(root, new(title="Zwei\nZeilen"), bad, bad)
    repack.ask(root, EP, brief="b", reason="r")
    worker.tick(NOW)
    assert "title: one line" in worker.brain.tasks[1]
    assert repack.load(root / "work/edits" / f"{EP}-1.yaml").state == "failed"
    assert "нову назву не написано" in sent[-1][0]


def test_logged_out_claude_is_raised_for_the_alert(root):
    worker, _, _ = made(root, BrainAuthError())
    repack.ask(root, EP, brief="b", reason="r")
    with pytest.raises(BrainAuthError):
        worker.tick(NOW)
    assert repack.load(root / "work/edits" / f"{EP}-1.yaml").state == "asked"


def test_mat_never_passes():
    found = repack.problems("Was zur Hölle", "Иди нахуй. #a #b #c", (3, 5))
    assert "description: мат, never" in found


def test_reject_leaves_youtube_alone(root):
    worker, sent, gh = made(root, new())
    repack.ask(root, EP, brief="b", reason="r")
    worker.tick(NOW)
    assert worker.press(f"e:no:{EP}-1", 71, NOW) == "Правку відхилено."
    assert gh.created == [] and "без змін" in sent[-1][0]


def test_a_failed_release_is_said(root):
    worker, sent, _ = made(root, new(), gh=Gh(code=1))
    repack.ask(root, EP, brief="b", reason="r")
    worker.tick(NOW)
    worker.press(f"e:ok:{EP}-1", 71, NOW)
    assert repack.load(root / "work/edits" / f"{EP}-1.yaml").state == "failed"
    assert "не випущено" in sent[-1][0]


def test_undo_puts_back_what_the_edit_replaced_without_a_tap(root):
    first = repack.Edit(EP, 1, "r", brief="b", state="released", title="Neu", description=DESC)
    first.old_title, first.old_description = "Alt", POST
    repack.save(root, first)
    assert repack.undo(root, EP, 1, reason="views fell").release_tag == f"edit/{EP}-2"
    worker, _, gh = made(root)
    worker.tick(NOW)
    assert gh.created[0][1]["title.txt"] == "Alt"
    assert gh.created[0][1]["description.txt"] == POST
    assert repack.current(root, EP) == ("Alt", POST)


def test_undo_needs_a_released_edit(root):
    with pytest.raises(RepackError, match="no such released edit"):
        repack.undo(root, EP, 1, reason="r")


def test_an_existing_release_counts_as_done(root):
    gh = Gh(exists=True)
    edit = repack.Edit(EP, 1, "r", state="approved", title="T", description="D")
    assert repack.publish(edit, now=NOW, run=gh) == f"edit/{EP}-1"
    assert gh.created == []


def test_the_bot_routes_edit_buttons(root):
    worker, _, _ = made(root)
    bot = FakeBot()
    factory = Factory(bot, root=root, repack=worker)
    factory.handle(Update(1, "button", message_id=9, callback_id="c", data=f"e:ok:{EP}-1"))
    factory.run_job(factory.jobs.get_nowait())
    assert bot.answered[-1][1] == "Ця кнопка вже не активна."


def test_cli_prints_the_future_tag(root, capsys, monkeypatch):
    monkeypatch.chdir(root)
    assert main(["repack", EP, "--brief", "b", "--reason", "r"]) == 0
    assert capsys.readouterr().out.strip() == f"edit/{EP}-1"
    assert main(["repack", EP, "--brief", "b", "--reason", "r"]) == 1
    assert "still open" in capsys.readouterr().err
