"""T63: every message that waits for him is one clear question with the answers that work."""

from datetime import datetime

import httpx
import pytest

from beekeeper.factory import answers as slot
from beekeeper.factory.ask import AskError, check, rows
from beekeeper.factory.brain import AUTH_MESSAGE, BrainAuthError
from beekeeper.factory.calendar import BERLIN
from beekeeper.factory.intake import DEFAULT_ANSWERS, DEFAULT_QUESTION, PREFIX, question
from beekeeper.factory.production import GAVE_UP as BUILD_GAVE_UP
from beekeeper.factory.production import NOTHING_TO_STOP, REEL
from beekeeper.factory.queuechat import ASK_DELETE, ASK_TITLE
from beekeeper.factory.review import NOT_EDITED, Review
from beekeeper.factory.script import GAVE_UP as SCRIPT_GAVE_UP
from beekeeper.factory.service import BACK, LOGIN, STALE, TAKEN, Factory, Job
from beekeeper.factory.slots import State, load_slots
from beekeeper.factory.telegram import Config, Telegram, TelegramError, Update
from test_factory_service import NOW, FakeBot, FakeWall, drain
from test_production import RELEASE, accepted, production  # noqa: F401 (fixture)
from test_script import MORNING, NIGHT, FakeGit, answer, make, make_root
from test_telegram import CHAT, TOKEN, FakeTelegram

GOOD = [("✅ Так", "x:1"), ("↩️ Ні", "x:2")]
KEY = "202612010800"  # RELEASE as a slot key


# --- the check --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "answers"),
    [
        ("Ролик готовий.", GOOD),  # no question
        ("Випускаємо?\nЧекаю до вівторка.", GOOD),  # the question is not the last line
        ("Випускаємо?", GOOD[:1]),  # one answer
        ("Випускаємо?", [(f"{n}", f"x:{n}") for n in range(5)]),  # five
        ("Випускаємо?", [("✅ Так", "x:1"), ("так", "x:2")]),  # two alike
        ("Випускаємо?", [("Так", "x:1"), ("Ні", "x:1")]),  # the same button
        ("Випускаємо?", [("Так", "x:1"), ("Н" * 41, "x:2")]),  # too long for a button
        ("Випускаємо?", [("Так", "x:1"), (" ", "x:2")]),  # empty
    ],
)
def test_a_vague_question_is_refused(text, answers):
    with pytest.raises(AskError):
        check(text, answers)


def test_a_clear_question_passes():
    check("Ролик 004 готовий.\nВипускаємо?", GOOD)
    assert rows(GOOD) == [[GOOD[0]], [GOOD[1]]]  # one answer a row


# --- the client -------------------------------------------------------------------------


@pytest.fixture
def fake():
    return FakeTelegram()


@pytest.fixture
def bot(fake):
    client = Telegram(
        Config(TOKEN, CHAT), transport=httpx.MockTransport(fake), sleep=lambda s: None
    )
    yield client
    client.close()


def test_a_vague_question_never_reaches_telegram(bot, fake, tmp_path):
    with pytest.raises(AskError):
        bot.ask("Ролик готовий.", GOOD)
    with pytest.raises(AskError):
        bot.say("Випускаємо?", GOOD[:1])
    reel = tmp_path / "reel.mp4"
    reel.write_bytes(b"mp4")
    with pytest.raises(AskError):
        bot.send_video(reel, "Ролик готовий.", GOOD)
    assert fake.calls == []


def test_a_question_goes_with_its_answers(bot, fake, tmp_path):
    assert bot.ask("Ролик готовий.\nВипускаємо?", GOOD) == [1]
    ((method, body),) = fake.calls
    assert method == "sendMessage"
    assert body["reply_markup"] == {
        "inline_keyboard": [
            [{"text": "✅ Так", "callback_data": "x:1"}],
            [{"text": "↩️ Ні", "callback_data": "x:2"}],
        ]
    }
    bot.say("Просто новина.")
    assert "reply_markup" not in fake.calls[-1][1]
    reel = tmp_path / "reel.mp4"
    reel.write_bytes(b"mp4")
    bot.send_video(reel, "Випускаємо?", GOOD)
    assert "callback_data" in fake.calls[-1][1].decode()
    bot.drop_buttons(7)
    assert fake.calls[-1] == (
        "editMessageReplyMarkup",
        {"chat_id": CHAT, "message_id": 7, "reply_markup": {"inline_keyboard": []}},
    )


def test_drop_buttons_ignores_not_modified(bot, fake):
    fake.answer(
        "editMessageReplyMarkup",
        (400, {"ok": False, "description": "Bad Request: message is not modified"}),
    )
    bot.drop_buttons(7)
    fake.answer("editMessageReplyMarkup", (400, {"ok": False, "description": "gone"}))
    with pytest.raises(TelegramError):
        bot.drop_buttons(7)


# --- every question the factory asks ---------------------------------------------------


def test_every_factory_question_is_clear():
    release = datetime(2026, 12, 1, 8, 0, tzinfo=BERLIN)
    reel = REEL.format(number="004", title="Вечір з Сірим", day="вт 01.12")
    check(reel, slot.reel_answers(release))
    build = BUILD_GAVE_UP.format(what="Зібрати ролик", episode="004", rounds=3, problem="x")
    check(build, slot.gave_up_answers("build", release))
    check(build, slot.gave_up_answers("handoff", release))
    script = SCRIPT_GAVE_UP.format(day="вт 01.12", rounds=3, tries=3, problem="x")
    check(script, slot.gave_up_answers("script", release))
    check(NOT_EDITED.format(tries=3, problem="x", number="004"), slot.script_answers(release))
    check(AUTH_MESSAGE, LOGIN)
    check(DEFAULT_QUESTION, [(a, f"{PREFIX}:{n}") for n, a in enumerate(DEFAULT_ANSWERS)])
    check(ASK_TITLE.format(title="Ярмарок"), [("Лишити як є", "q:keep:1"), ("Ні", "q:del:1")])
    check(ASK_DELETE.format(title="Ярмарок"), [("Так, викинути", "q:del!:1"), ("Ні", "q:show")])
    for data in (d for _, d in slot.gave_up_answers("handoff", release)):
        assert len(data.encode()) <= 64


def test_the_sent_script_ends_with_its_question(tmp_path):
    root = make_root(tmp_path)
    scripts, _, _, sent, _ = make(root, answer())
    scripts.tick(NIGHT)
    scripts.tick(MORNING)
    (text,) = sent
    assert text.endswith("Погоджуєш 004 «Вечір з Сірим»?")
    assert scripts.asked[-1] == slot.script_answers(RELEASE)


def test_a_vague_brain_question_gets_the_default():
    assert question("Це в чергу?", ["Так", "Ні"]) == ("Це в чергу?", ("Так", "Ні"))
    assert question("Скажи, що це.", ["Так", "Ні"]) == (DEFAULT_QUESTION, DEFAULT_ANSWERS)
    assert question("Це в чергу?", None) == (DEFAULT_QUESTION, DEFAULT_ANSWERS)
    assert question("Це в чергу?", ["Так"] * 2) == (DEFAULT_QUESTION, DEFAULT_ANSWERS)


# --- his buttons on a slot ----------------------------------------------------------------


class FakeProduction:
    def __init__(self):
        self.stopped = []

    def stop(self, now, release=None):
        self.stopped.append(release)
        return "Зупинив 004."


@pytest.fixture
def sent(tmp_path):
    root = make_root(tmp_path)
    scripts, *_ = make(root, answer())
    scripts.tick(NIGHT)
    scripts.tick(MORNING)
    return root


def slot_answers(root, production=None, retried=None):
    review = Review(None, lambda text, answers=(): [1], root, FakeGit())
    retried = [] if retried is None else retried

    def retry(step, k):
        retried.append((step, k))
        return "Добре, ще раз."

    return slot.SlotAnswers(root, review, production or FakeProduction(), retry)


def test_accept_button_accepts_that_script(sent):
    answers = slot_answers(sent)
    toast, said = answers.press(f"s:ok:{KEY}", MORNING)
    assert toast == "Погоджено." and said.startswith("Прийняв 004")
    (accepted_slot,) = load_slots(sent / "factory/slots.yaml").items
    assert accepted_slot.state == State.ACCEPTED
    assert answers.press(f"s:ok:{KEY}", MORNING) == (slot.STALE, "")  # pressed twice
    assert answers.press("s:ok:209901010800", MORNING) == (slot.STALE, "")  # no such slot


def test_stop_retry_wait_and_go(sent):
    production, retried = FakeProduction(), []
    answers = slot_answers(sent, production, retried)
    assert answers.press(f"s:stop:{KEY}", MORNING) == ("Зупиняю.", "Зупинив 004.")
    assert production.stopped == [RELEASE]
    assert answers.press(f"s:retry:build:{KEY}", MORNING) == ("Пробую ще раз.", "Добре, ще раз.")
    assert retried == [("build", KEY)]
    assert answers.press(f"s:wait:{KEY}", MORNING)[1] == ""
    assert answers.press(f"s:go:{KEY}", MORNING) == (slot.STALE, "")  # a script, not a reel
    assert answers.press("s:retry:paint:1", MORNING) == (slot.STALE, "")


def test_stop_names_its_slot(accepted):  # noqa: F811
    p, *_ = production(accepted)
    other = datetime(2026, 12, 3, 8, 0, tzinfo=BERLIN)
    assert p.stop(MORNING, other) == NOTHING_TO_STOP
    assert p.stop(MORNING, RELEASE).startswith("Зупинив 004-vovchyi-dub")


def test_forget_rounds_drops_only_that_slot():
    iso = RELEASE.isoformat()
    rounds = {f"build:{iso}": 3, f"handoff:{iso}": 3, iso: 3, "build:2026-12-03T08:00:00+01:00": 1}
    assert slot.forget_rounds(rounds, "build", KEY) == {
        f"handoff:{iso}": 3,
        iso: 3,
        "build:2026-12-03T08:00:00+01:00": 1,
    }
    assert slot.forget_rounds(rounds, None, KEY) == {
        f"build:{iso}": 3,
        f"handoff:{iso}": 3,
        "build:2026-12-03T08:00:00+01:00": 1,
    }


# --- the service --------------------------------------------------------------------------


def button(data, message_id=55):
    return Update(update_id=90, kind="button", message_id=message_id, callback_id="cb", data=data)


class FakeAnswers:
    def press(self, data, now):
        return "Погоджено.", "Прийняв 004."


def test_a_slot_button_drops_its_buttons_and_says(tmp_path):
    bot = FakeBot([[button(f"s:ok:{KEY}")]])
    factory = Factory(bot, root=tmp_path, clock=lambda: NOW, wall=FakeWall(), answers=FakeAnswers())
    factory.poll_once(timeout=0)
    drain(factory)
    assert bot.answered == [("cb", "Погоджено.")]
    assert bot.dropped == [55]
    assert bot.sent == ["Прийняв 004."]


class AskingIntake:
    """Asks once with two answers, then takes the tapped answer as his next message."""

    def __init__(self):
        from beekeeper.factory.intake import Pending

        self.pending = None
        self.make = Pending
        self.seen = []
        self.asked = []
        self.showed = False

    def load_pending(self):
        return self.pending

    def process(self, body, uid, now):
        self.seen.append(body)
        if self.pending is None:
            self.pending = self.make(body, "Це в чергу?", uid, ("Так, в чергу", "Ні, команда"))
            self.asked = [("Так, в чергу", "i:0"), ("Ні, команда", "i:1")]
            return "Це в чергу?"
        self.pending, self.asked = None, []
        return "У черзі №1."


def test_the_intake_question_has_buttons_and_a_tap_answers_it(tmp_path):
    intake = AskingIntake()
    tale = Update(update_id=1, kind="text", message_id=1, text="ведмідь і вулик")
    bot = FakeBot([[tale], [button("i:0")], [button("i:1")]])
    factory = Factory(bot, root=tmp_path, clock=lambda: NOW, wall=FakeWall(), intake=intake)
    factory.poll_once(timeout=0)
    drain(factory)
    assert bot.asked == [("Це в чергу?", [("Так, в чергу", "i:0"), ("Ні, команда", "i:1")])]
    factory.poll_once(timeout=0)
    drain(factory)
    assert intake.seen == ["ведмідь і вулик", "Так, в чергу"]
    assert bot.answered == [("cb", TAKEN)] and bot.dropped == [55]
    assert bot.sent[-1] == "У черзі №1."
    factory.poll_once(timeout=0)  # nothing pending any more: a stale button
    drain(factory)
    assert bot.answered[-1] == ("cb", STALE) and len(intake.seen) == 2


def test_logged_out_asks_and_a_tap_checks_claude(tmp_path):
    checks = []
    bot = FakeBot([[button("a:login")], [button("a:later")]])
    factory = Factory(
        bot, root=tmp_path, clock=lambda: NOW, wall=FakeWall(), check_brain=lambda: checks.append(1)
    )

    def logged_out():
        raise BrainAuthError()

    factory.run_job(Job("script", logged_out))
    assert bot.asked == [(AUTH_MESSAGE, LOGIN)]
    factory.poll_once(timeout=0)
    drain(factory)
    assert checks == [1] and bot.sent[-1] == BACK
    factory.poll_once(timeout=0)
    drain(factory)
    assert checks == [1] and bot.answered[-1] == ("cb", "Добре, чекаю.")


def test_still_logged_out_asks_again(tmp_path):
    def still_out():
        raise BrainAuthError()

    bot = FakeBot([[button("a:login")]])
    factory = Factory(bot, root=tmp_path, clock=lambda: NOW, wall=FakeWall(), check_brain=still_out)
    factory.poll_once(timeout=0)
    drain(factory)
    assert bot.asked == [(AUTH_MESSAGE, LOGIN)] and BACK not in bot.sent
