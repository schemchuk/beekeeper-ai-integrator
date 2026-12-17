# ruff: noqa: F811 - pytest fixtures shared with test_repack
import json
from datetime import date, timedelta

import pytest

from beekeeper.cli import main
from beekeeper.factory import reply
from beekeeper.factory.brain import BrainAuthError
from beekeeper.factory.reply import JOB, Replies, ReplyError
from beekeeper.factory.service import Factory
from beekeeper.factory.telegram import Update
from test_factory_service import FakeBot
from test_repack import EP, NOW, POST, SLOTS, Gh, root  # noqa: F401 - fixtures

TODAY = date(2026, 12, 5)
THREAD = "UgxAbCdEf123_-456"
SAID = "Genau so läuft das bei uns im Büro. Geht das auch mit Excel?"
TEXT = "Danke! Ja, mit Excel geht das auch, Schritt für Schritt. Was kostet Sie am meisten Zeit?"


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


def made(where, *answers, gh=None):
    sent = []

    def send(text, buttons=None):
        sent.append((text, buttons))
        return [70 + len(sent)]

    gh = gh or Gh()
    return Replies(Brain(*answers), send, where, gh), sent, gh


def ask(where, comment=THREAD, said=SAID, reason="Frage, 12 Likes", today=TODAY):
    return reply.ask(where, EP, comment=comment, said=said, reason=reason, today=today)


def state(where, n=1):
    return reply.load(where / "work/replies" / f"{EP}-r{n}.yaml").state


def test_ask_writes_only_a_request(root):
    assert ask(root).release_tag == f"reply/{EP}-r1"
    saved = reply.load(root / "work/replies" / f"{EP}-r1.yaml")
    assert (saved.state, saved.comment, saved.said, saved.asked_on) == (
        "asked",
        THREAD,
        SAID,
        "2026-12-05",
    )


@pytest.mark.parametrize(
    "comment, said, why_",
    [
        ("short", SAID, "not a top-level comment id"),
        (THREAD + ".reply1", SAID, "not a top-level comment id"),
        (THREAD, "  ", "text is needed"),
        (THREAD, "a" * 2001, "at most 2000"),
    ],
)
def test_ask_refuses_a_bad_request(root, comment, said, why_):
    with pytest.raises(ReplyError, match=why_):
        ask(root, comment=comment, said=said)


def test_only_a_released_short(root):
    (root / "factory/slots.yaml").write_text(SLOTS.format(state="handed_off"), "utf-8")
    with pytest.raises(ReplyError, match="not released"):
        ask(root)


def test_one_request_per_comment_and_twenty_a_day(root):
    ask(root)
    with pytest.raises(ReplyError, match="already asked"):
        ask(root)
    for i in range(19):
        ask(root, comment=f"UgxComment{i:04d}")
    with pytest.raises(ReplyError, match="20 replies"):
        ask(root, comment="UgxOneMore0001")
    ask(root, comment="UgxOneMore0001", today=TODAY + timedelta(days=1))


def test_comment_job_tap_release(root):
    worker, sent, gh = made(root, {"text": TEXT})
    ask(root)
    worker.tick(NOW)
    task = worker.brain.tasks[0]
    assert f"<<<COMMENT\n{SAID}\nCOMMENT>>>" in task and POST in task
    text, buttons = sent[-1]
    assert SAID in text and TEXT in text and "12 Likes" in text
    assert text.endswith("Відповідаємо на цей коментар?")
    assert [row[0][1] for row in buttons] == [f"c:ok:{EP}-r1", f"c:no:{EP}-r1"]

    assert worker.press(f"c:ok:{EP}-r1", 71, NOW) == "Відповідь погоджено."
    tag, files = gh.created[0]
    assert tag == f"reply/{EP}-r1"
    assert json.loads(files["manifest.json"]) == {
        "v": 2,
        "kind": "reply",
        "id": f"{EP}-r1",
        "release_at": "2026-12-05T08:00:00+00:00",
        "ai": True,
        "target": f"reel/{EP}",
        "comment": THREAD,
    }
    assert files == {"manifest.json": files["manifest.json"], "reply.txt": TEXT}
    assert state(root) == "released"
    assert worker.press(f"c:ok:{EP}-r1", 71, NOW) == "Ця кнопка вже не активна."


def test_nothing_is_released_without_his_tap_or_the_jobs_text(root):
    for status in ("asked", "pending", "rejected", "failed"):
        waiting = reply.Reply(EP, 1, THREAD, SAID, "r", state=status, text=TEXT)
        with pytest.raises(ReplyError, match="only an approved reply"):
            reply.publish(waiting, now=NOW, run=Gh())
    unwritten = reply.Reply(EP, 1, THREAD, SAID, "r", state="approved")
    with pytest.raises(ReplyError, match="only an approved reply"):
        reply.publish(unwritten, now=NOW, run=Gh())


def test_a_bad_answer_goes_back_three_times_then_fails(root):
    worker, sent, _ = made(root, {"text": "Siehe www.x.de"}, {"text": "#KI"}, {"text": "#KI"})
    ask(root)
    worker.tick(NOW)
    assert "text: no links" in worker.brain.tasks[1]
    assert "text: no hashtags" in worker.brain.tasks[2]
    assert state(root) == "failed" and "не написано" in sent[-1][0]


def test_mat_and_length_never_pass():
    assert "text: мат, never" in reply.problems("Иди нахуй.")
    assert reply.problems("a" * 501) == ["text: 501 characters, at most 500"]
    assert reply.problems(TEXT) == []


def test_logged_out_claude_is_raised_for_the_alert(root):
    worker, _, _ = made(root, BrainAuthError())
    ask(root)
    with pytest.raises(BrainAuthError):
        worker.tick(NOW)
    assert state(root) == "asked"


def test_reject_posts_nothing(root):
    worker, sent, gh = made(root, {"text": TEXT})
    ask(root)
    worker.tick(NOW)
    assert worker.press(f"c:no:{EP}-r1", 71, NOW) == "Відповідь відхилено."
    assert gh.created == [] and state(root) == "rejected"


def test_a_failed_release_is_said(root):
    worker, sent, _ = made(root, {"text": TEXT}, gh=Gh(code=1))
    ask(root)
    worker.tick(NOW)
    worker.press(f"c:ok:{EP}-r1", 71, NOW)
    assert state(root) == "failed" and "не випущено" in sent[-1][0]


def test_the_bot_routes_reply_buttons(root):
    worker, _, _ = made(root)
    bot = FakeBot()
    factory = Factory(bot, root=root, replies=worker)
    factory.handle(Update(1, "button", message_id=9, callback_id="c", data=f"c:ok:{EP}-r1"))
    factory.run_job(factory.jobs.get_nowait())
    assert bot.answered[-1][1] == "Ця кнопка вже не активна."


def test_cli_prints_the_future_tag(root, capsys, monkeypatch):
    monkeypatch.chdir(root)
    args = ["reply", EP, "--comment", THREAD, "--said", SAID, "--reason", "q"]
    assert main(args) == 0
    assert capsys.readouterr().out.strip() == f"reply/{EP}-r1"
    assert main(args) == 1
    assert "already asked" in capsys.readouterr().err
