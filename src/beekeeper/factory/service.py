"""`beekeeper factory`: the one long-running process of the factory (ADR 006).

Three loops in one process, so there is one writer of `factory/*.yaml` and no locks:

- poller (main thread): long-polls Telegram, answers quick things at once, hands the rest
  to the worker;
- worker (thread): runs jobs one at a time (whisper, Claude, build, handoff in later tasks);
  a failed job becomes a plain alert in the chat;
- clock (thread): ticks every 15 minutes and right after the laptop wakes up, and queues a
  `tick` job; deadline handlers are registered by the tasks that need them (T30-T33).

Every text he sends is first saved verbatim to `work/factory/inbox/` (local, never
committed: the repo is public), so nothing he tells the bot is lost; then the intake job
(T27) sorts it and the file is removed. If sorting fails, the file stays for the next Claude
session.

A voice note (T28, ADR 010) is downloaded to `work/factory/voice/` (never committed),
transcribed by local whisper, shown back ("Почув так: ...") and then handled like a text.

The queue in the chat (T29): `/queue` or "черга" shows it with buttons, no brain; a button
press edits that message; after "✏" his next message is the new title, not an idea.

Edits and approval (T31): a bare "погоджую" accepts the waiting script at once, a "Reply"
to the script message is an edit of that script; anything else goes to the intake, whose
brain may still call it an edit or an approval. The clock accepts in silence at T-1d 07:00.

Production (T32): the clock builds an accepted slot, sends the DE reel and hands it off to
postpilot; "стоп" (typed or spoken) before the release stops it, no brain.

His words (brain T11): every text and transcript is also handed to his brain
(`handover`), which saves his words and confirms them in its own chat. The factory keeps no
speech base of its own.
"""

from __future__ import annotations

import logging
import queue
import signal
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from beekeeper import growth

from . import calendar
from .answers import SlotAnswers
from .ask import Answer
from .brain import Brain, BrainAuthError, BrainError
from .brain import Job as BrainJob
from .calendar import BERLIN
from .gitsync import GitSync
from .handover import Handover
from .intake import Intake, question_answers
from .production import Production, is_stop
from .queuechat import QueueChat, View, is_show
from .repack import Repack
from .reply import Replies
from .review import NOTHING_OPEN, Review, is_approve
from .script import Scripts
from .telegram import Telegram, TelegramError, Update
from .transcribe import TranscribeError, Transcriber, Whisper

log = logging.getLogger("beekeeper.factory")

WORK_DIR = Path("work/factory")
INBOX = WORK_DIR / "inbox"
AUDIO = WORK_DIR / "voice"
TICK_EVERY = 15 * 60  # seconds
CLOCK_STEP = 30  # seconds between wall-clock checks; a wake-up is noticed within this
POLL_TIMEOUT = 25  # seconds; keeps a stop request (SIGTERM) answered quickly

GREETING = (
    "Фабрика на місці. Пиши ідеї й побрехеньки: зберігаю дослівно, кладу в біблію і в "
    "чергу. /queue або «черга» покаже чергу з кнопками. Голосові теж слухаю."
)
COMMANDS = (("queue", "Черга ідей"), ("start", "Що вміє фабрика"))
SAVED = "Записав дослівно. Розберу в біблію на найближчому сеансі."
TAKEN = "Записав, розбираю."
NOT_SORTED = (
    "Не зміг розібрати: {error}. Повідомлення лежить дослівно в work/factory/inbox/, "
    "нічого не пропало."
)
SAVED_VOICE = "Голосове зберіг. Розшифрую на найближчому сеансі."
LISTENING = "Слухаю..."
HEARD = "Почув так: {text}"
NOT_HEARD = "Не розчув голосове: {error}. Запис лежить у work/factory/voice/, нічого не пропало."
LOGIN = [("✅ Зробив /login", "a:login"), ("⏸ Пізніше", "a:later")]
BACK = "Claude на місці, пишу й розбираю далі."
STALE = "Ця кнопка вже не активна."


def now_berlin() -> datetime:
    return datetime.now(BERLIN)


@dataclass(frozen=True)
class Job:
    name: str
    run: Callable[[], None]


class Offset:
    """The next Telegram update id to ask for, kept in `work/factory/offset` (local only)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> int | None:
        try:
            return int(self.path.read_text().strip())
        except (FileNotFoundError, ValueError):
            return None

    def save(self, value: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(f"{value}\n")
        tmp.replace(self.path)


class Factory:
    def __init__(
        self,
        bot: Telegram,
        root: Path = Path("."),
        clock: Callable[[], datetime] = now_berlin,
        wall: Callable[[], float] = time.time,
        intake: Intake | None = None,
        transcriber: Transcriber | None = None,
        queue_chat: QueueChat | None = None,
        review: Review | None = None,
        production: Production | None = None,
        handover: Handover | None = None,
        repack: Repack | None = None,
        replies: Replies | None = None,
        answers: SlotAnswers | None = None,
        check_brain: Callable[[], object] | None = None,
    ) -> None:
        self.bot = bot
        self.answers = answers
        self.check_brain = check_brain
        self.repack = repack
        self.replies = replies
        self.handover = handover
        self.review = review
        self.production = production
        self.queue_chat = queue_chat
        self.intake = intake
        self.transcriber = transcriber
        self.root = root
        self.clock = clock
        self.wall = wall
        self.offset = Offset(root / WORK_DIR / "offset")
        self.jobs: queue.Queue[Job | None] = queue.Queue()
        self.stopping = threading.Event()
        self.tick_handlers: list[Callable[[datetime], None]] = []
        self._last_tick: float | None = None

    # --- incoming -------------------------------------------------------------------

    def handle(self, update: Update) -> None:
        """Quick work only: anything slow goes to the worker as a job."""
        log.info("update %s: %s", update.update_id, update.kind)
        if update.kind == "text" and self.handover:
            self.handover.give(update.text, self.clock(), update.update_id)
        if update.kind == "text" and update.text.strip().split("@")[0] == "/start":
            self.bot.send_message(GREETING)
        elif update.kind == "text" and self.queue_chat and is_show(update.text):
            self.submit(Job("queue", self.show_queue))
        elif update.kind == "text" and self.queue_chat and self.queue_chat.editing() is not None:
            self.submit(Job("rename", lambda: self.rename(update.text)))
        elif update.kind == "text" and self.production and is_stop(update.text):
            self.submit(Job("stop", self.stop_slot))
        elif update.kind == "text" and self.review and is_approve(update.text):
            self.submit(Job("approve", lambda: self.approve(update.text, update.reply_to)))
        elif update.kind == "text" and self.intake:
            path = self.save_text(update.text, update.update_id)
            self.bot.send_message(TAKEN)
            self.submit(
                Job(
                    f"intake {update.update_id}",
                    lambda: self.take_in(update.text, update.update_id, path, update.reply_to),
                )
            )
        elif update.kind == "text":
            self.save_text(update.text, update.update_id)
            self.bot.send_message(SAVED)
        elif update.kind == "voice" and self.transcriber:
            self.bot.send_message(LISTENING)
            self.submit(Job(f"voice {update.update_id}", lambda: self.hear(update)))
        elif update.kind == "voice":
            self.submit(Job(f"voice {update.update_id}", lambda: self.save_voice(update)))
        elif update.kind == "button" and self.repack and update.data.startswith("e:"):
            self.submit(Job(f"button {update.data}", lambda: self.press_edit(update)))
        elif update.kind == "button" and self.replies and update.data.startswith("c:"):
            self.submit(Job(f"button {update.data}", lambda: self.press_reply(update)))
        elif update.kind == "button" and self.queue_chat and update.data.startswith("q:"):
            self.submit(Job(f"button {update.data}", lambda: self.press(update)))
        elif update.kind == "button" and self.answers and update.data.startswith("s:"):
            self.submit(Job(f"button {update.data}", lambda: self.press_slot(update)))
        elif update.kind == "button" and self.intake and update.data.startswith("i:"):
            self.submit(Job(f"button {update.data}", lambda: self.press_intake(update)))
        elif update.kind == "button" and update.data.startswith("a:"):
            self.submit(Job(f"button {update.data}", lambda: self.press_login(update)))
        elif update.kind == "button":
            self.bot.answer_button(update.callback_id, "Ця кнопка ще не працює")

    def save_text(self, body: str, uid: int, source: str = "Verbatim") -> Path:
        stamp = self.clock().strftime("%Y-%m-%d-%H%M")
        path = self.root / INBOX / f"{stamp}-telegram-{uid}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"# Telegram, {self.clock().isoformat(timespec='minutes')}\n\n"
            f"{source} from the factory bot (not sorted yet).\n\n{body}\n",
            encoding="utf-8",
        )
        log.info("saved text to %s", path)
        return path

    def take_in(self, body: str, uid: int, path: Path, reply_to: int | None = None) -> None:
        assert self.intake is not None
        if self.queue_chat and self.queue_chat.editing() is not None:  # a voice note after "✏"
            self.rename(body)
            path.unlink(missing_ok=True)
            return
        if self.production and is_stop(body):  # a spoken "стоп"
            path.unlink(missing_ok=True)
            self.stop_slot()
            return
        try:
            reply = self.review.route(body, reply_to, self.clock()) if self.review else None
            if reply is None:
                reply = self.intake.process(body, uid, self.clock())
        except BrainAuthError:
            raise
        except BrainError as e:
            log.error("intake %s: %s", uid, e)
            self.alert(NOT_SORTED.format(error=e))
            return
        path.unlink(missing_ok=True)
        if self.queue_chat and getattr(self.intake, "showed", False):
            self.show(View(reply, self.queue_chat.view(self.clock()).buttons))
        elif reply and getattr(self.intake, "asked", None):  # its question, with answers
            self.ask(reply, self.intake.asked)
        elif reply:  # an edit sends the new script itself
            self.bot.send_message(reply)

    # --- his buttons under a question (T63) ------------------------------------------

    def _answered(self, update: Update, toast: str) -> None:
        """Stop the spinner and take the buttons off the answered question."""
        self.bot.answer_button(update.callback_id, toast)
        if update.message_id is not None:
            try:
                self.bot.drop_buttons(update.message_id)
            except TelegramError as e:  # too old to edit: the buttons stay, no harm
                log.warning("could not drop buttons of %s: %s", update.message_id, e)

    def press_slot(self, update: Update) -> None:
        """A button under a script, a reel or a step that gave up."""
        assert self.answers is not None
        toast, said = self.answers.press(update.data, self.clock())
        self._answered(update, toast)
        if said:
            self.bot.send_message(said)

    def press_intake(self, update: Update) -> None:
        """An answer to the intake's question: read with the first message, as if typed."""
        assert self.intake is not None
        pending = self.intake.load_pending()
        answers = question_answers(pending) if pending else []
        label = next((label for label, data in answers if data == update.data), None)
        if label is None:
            self._answered(update, STALE)
            return
        self._answered(update, TAKEN)
        path = self.save_text(label, update.update_id, source="Button answer")
        self.take_in(label, update.update_id, path)

    def press_login(self, update: Update) -> None:
        """ "Зробив /login": a tiny brain job shows whether Claude is back."""
        if update.data != "a:login" or self.check_brain is None:
            self._answered(update, "Добре, чекаю.")
            return
        self._answered(update, "Перевіряю.")
        self.check_brain()  # logged out still: run_job asks again
        self.bot.send_message(BACK)

    def ask(self, text: str, answers: list[Answer]) -> None:
        """A question to him (T63); like `alert`, a send failure is only logged."""
        try:
            self.bot.say(text, answers)
        except TelegramError:
            log.exception("could not send the question")

    # --- the script waiting for approval (T31), "стоп" (T32) ---------------------------

    def stop_slot(self) -> None:
        assert self.production is not None
        self.bot.send_message(self.production.stop(self.clock()))

    def approve(self, body: str, reply_to: int | None) -> None:
        assert self.review is not None
        reply = self.review.route(body, reply_to, self.clock())
        self.bot.send_message(reply or NOTHING_OPEN)

    # --- the queue in the chat (T29) --------------------------------------------------

    def show(self, view: View) -> None:
        self.bot.send_message(view.text, buttons=view.buttons or None)

    def show_queue(self) -> None:
        assert self.queue_chat is not None
        self.show(self.queue_chat.view(self.clock()))

    def rename(self, body: str) -> None:
        assert self.queue_chat is not None
        self.show(self.queue_chat.finish_edit(body, self.clock()))

    def press(self, update: Update) -> None:
        """A queue button: answer the spinner, then redraw the pressed message."""
        assert self.queue_chat is not None
        try:
            view = self.queue_chat.press(update.data, self.clock())
        except Exception:
            self.bot.answer_button(update.callback_id, "Не вийшло")
            raise
        self.bot.answer_button(update.callback_id, view.toast)
        if update.message_id is None:
            self.show(view)
            return
        try:
            self.bot.edit_message(update.message_id, view.text, view.buttons)
        except TelegramError as e:  # too old to edit, deleted: a fresh message instead
            log.warning("could not edit message %s: %s", update.message_id, e)
            self.show(view)

    def save_voice(self, update: Update) -> Path:
        stamp = self.clock().strftime("%Y-%m-%d-%H%M")
        path = self.root / AUDIO / f"{stamp}-telegram-{update.update_id}.ogg"
        self.bot.download(update.file_id, path)
        log.info("saved voice note to %s", path)
        self.bot.send_message(SAVED_VOICE)
        return path

    def hear(self, update: Update) -> None:
        """Voice note -> whisper -> "Почув так: ..." -> the same way as a text."""
        assert self.transcriber is not None
        stamp = self.clock().strftime("%Y-%m-%d-%H%M")
        audio = self.root / AUDIO / f"{stamp}-telegram-{update.update_id}.ogg"
        self.bot.download(update.file_id, audio)
        log.info("saved voice note to %s", audio)
        try:
            heard = self.transcriber.transcribe(audio, update.duration)
        except TranscribeError as e:
            log.error("voice %s: %s", update.update_id, e)
            self.alert(NOT_HEARD.format(error=e))
            return
        body = f"{heard}\n\n{update.text.strip()}" if update.text.strip() else heard
        self.bot.send_message(HEARD.format(text=body))
        if self.handover:
            self.handover.give(heard, self.clock(), update.update_id, how="voice")
            if update.text.strip():
                self.handover.give(update.text, self.clock(), update.update_id)
        path = self.save_text(body, update.update_id, source=f"Whisper transcript of {audio.name}")
        if self.intake:
            self.take_in(body, update.update_id, path, update.reply_to)
        else:
            self.bot.send_message(SAVED)

    # --- worker ---------------------------------------------------------------------

    def press_edit(self, update: Update) -> None:
        """An edit button (T41): answer the spinner, drop the buttons, then act."""
        assert self.repack is not None
        toast = self.repack.press(update.data, update.message_id, self.clock())
        self.bot.answer_button(update.callback_id, toast)

    def press_reply(self, update: Update) -> None:
        """A reply button (T42): answer the spinner, then act."""
        assert self.replies is not None
        toast = self.replies.press(update.data, update.message_id, self.clock())
        self.bot.answer_button(update.callback_id, toast)

    def submit(self, job: Job) -> None:
        self.jobs.put(job)

    def run_job(self, job: Job) -> None:
        log.info("job %s: start", job.name)
        try:
            job.run()
        except BrainAuthError as e:
            log.error("job %s: claude is logged out", job.name)
            self.ask(str(e), LOGIN)
        except Exception as e:
            log.exception("job %s failed", job.name)
            self.alert(f"Не вдалося: {job.name}. Причина: {e}. Спробую ще раз пізніше.")
        else:
            log.info("job %s: done", job.name)

    def worker(self) -> None:
        while True:
            job = self.jobs.get()
            if job is None:
                return
            self.run_job(job)

    def alert(self, text: str) -> None:
        try:
            self.bot.send_message(text)
        except TelegramError:
            log.exception("could not send the alert")

    # --- clock ----------------------------------------------------------------------

    def clock_step(self) -> bool:
        """Queue a tick if 15 minutes of wall time have passed (or never ticked).

        Wall time, not a sleep counter: after a suspend the wall clock has jumped, so the
        next step after wake-up ticks at once and the handlers catch up due deadlines.
        """
        current = self.wall()
        if self._last_tick is not None and current - self._last_tick < TICK_EVERY:
            return False
        self._last_tick = current
        self.submit(Job("tick", self.tick))
        return True

    def tick(self) -> None:
        moment = self.clock()
        for handler in self.tick_handlers:
            handler(moment)

    def clock_loop(self) -> None:
        while not self.stopping.is_set():
            self.clock_step()
            self.stopping.wait(CLOCK_STEP)

    # --- poller ---------------------------------------------------------------------

    def poll_once(self, timeout: int = POLL_TIMEOUT) -> int:
        """One long poll; handles each update and saves the offset after it. Count."""
        offset = self.offset.load()
        updates, next_offset = self.bot.get_updates(offset, timeout=timeout)
        for update in updates:
            try:
                self.handle(update)
            except Exception as e:  # one bad update must not stop the bot (or loop it)
                log.exception("update %s failed", update.update_id)
                self.alert(f"Не зміг обробити повідомлення: {e}")
            self.offset.save(update.update_id + 1)
        if next_offset != offset and next_offset:
            self.offset.save(next_offset)
        return len(updates)

    def run(self) -> None:
        worker = threading.Thread(target=self.worker, name="worker", daemon=True)
        clock = threading.Thread(target=self.clock_loop, name="clock", daemon=True)
        worker.start()
        clock.start()
        log.info("factory started")
        backoff = 5
        while not self.stopping.is_set():
            try:
                self.poll_once()
                backoff = 5
            except TelegramError as e:
                # No network after a wake-up, Telegram down: wait and try again.
                log.warning("poll failed: %s; again in %s s", e, backoff)
                self.stopping.wait(backoff)
                backoff = min(backoff * 2, 300)
        self.jobs.put(None)
        worker.join(timeout=60)
        log.info("factory stopped")

    def stop(self, *_: object) -> None:
        self.stopping.set()


class Levers:
    """A clock handler: the release rhythm from `growth.yaml` (T40), read on every tick.

    A broken file keeps the last good rhythm and is told once, until it changes.
    """

    def __init__(self, root: Path, alert: Callable[[str], None]):
        self.root = root
        self.alert = alert
        self.told: list[str] = []

    def tick(self, now: datetime | None = None) -> None:
        try:
            levers = growth.load(self.root)
        except growth.GrowthError as e:
            if e.problems != self.told:
                self.told = e.problems
                log.error("growth.yaml: %s", "; ".join(e.problems))
                self.alert("growth.yaml зламаний, лишаю попередній ритм: " + e.problems[0])
            return
        self.told = []
        calendar.use(calendar.Rhythm(weekdays=levers.weekdays, at=levers.release))


def main() -> int:
    from .telegram import load_config

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(threadName)s: %(message)s")
    # httpx logs every request URL at INFO, and the bot token is part of the URL.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    try:
        config = load_config()
    except TelegramError as e:
        log.error("%s", e)
        return 1
    root = Path(".")
    git = GitSync(root)
    with Telegram(config) as bot:
        review = Review(Brain(root), send=bot.say, root=root, git=git)
        factory = Factory(
            bot,
            root=root,
            intake=Intake(Brain(root), root, git, review=review),
            transcriber=Whisper(),
            queue_chat=QueueChat(root, git),
            review=review,
            handover=Handover(),
        )
        production = Production(
            bot.send_video, alert=factory.alert, root=root, git=git, ask=factory.ask
        )
        factory.production = production
        try:
            bot.set_commands(COMMANDS)
        except TelegramError as e:
            log.warning("command menu not set: %s", e)
        scripts = Scripts(Brain(root), send=bot.say, alert=factory.alert, root=root, git=git)

        def retry(step: str, k: str) -> str:
            return scripts.retry(k) if step == "script" else production.retry(step, k)

        factory.answers = SlotAnswers(root, review, production, retry)
        factory.check_brain = lambda: Brain(root).ask(
            BrainJob("hello", timeout=120), "Скажи, що мозок фабрики на місці."
        )
        factory.repack = Repack(Brain(root), send=bot.send_message, root=root)
        levers = Levers(root, factory.alert)
        levers.tick()
        handlers = [git.retry, levers.tick, scripts.tick, review.tick, production.tick]
        handlers.append(factory.repack.tick)
        factory.replies = Replies(Brain(root), send=bot.send_message, root=root)
        handlers.append(factory.replies.tick)
        factory.tick_handlers += handlers
        signal.signal(signal.SIGTERM, factory.stop)
        signal.signal(signal.SIGINT, factory.stop)
        factory.run()
    return 0
