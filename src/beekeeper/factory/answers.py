"""His buttons under the questions about a release slot (roadmap T63).

Button data `s:<act>:<slot key>`, the key being the release time `YYYYMMDDHHMM`:

- `ok`: accept the waiting script (the same as "погоджую");
- `stop`: stop that slot (the same as "стоп", but for this release, not the next one);
- `go`: the built reel goes out as planned, nothing changes;
- `retry:<step>`: one more round of a step that gave up (`script`, `build`, `handoff`);
- `wait`: leave it for a session with Claude, nothing changes.

A button whose slot has moved on answers "no longer active" and changes nothing.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from .ask import Answer
from .slots import SLOTS_FILE, Slot, State, load_slots

if TYPE_CHECKING:
    from .production import Production
    from .review import Review

PREFIX = "s"
STEPS = ("script", "build", "handoff")
STALE = "Ця кнопка вже не активна."

ACCEPT = "✅ Погоджую"
STOP = "🛑 Стоп, не випускати"
GO = "✅ Випускай"
RETRY = "🔁 Спробуй ще раз"
WAIT = "⏸ Чекай сеансу з Claude"


def key(release: datetime) -> str:
    return f"{release:%Y%m%d%H%M}"


def forget_rounds(rounds: dict, step: str | None, k: str) -> dict:
    """The failed rounds without those of this step and slot (keys `[step:]<iso time>`)."""

    def hit(name: str) -> bool:
        if step and not name.startswith(f"{step}:"):
            return False
        iso = name[len(step) + 1 :] if step else name
        try:
            return key(datetime.fromisoformat(iso)) == k
        except ValueError:
            return False

    return {name: n for name, n in rounds.items() if not hit(str(name))}


def script_answers(release: datetime) -> list[Answer]:
    """Under a script that waits for his approval."""
    k = key(release)
    return [(ACCEPT, f"{PREFIX}:ok:{k}"), (STOP, f"{PREFIX}:stop:{k}")]


def reel_answers(release: datetime) -> list[Answer]:
    """Under the built reel."""
    k = key(release)
    return [(GO, f"{PREFIX}:go:{k}"), (STOP, f"{PREFIX}:stop:{k}")]


def gave_up_answers(step: str, release: datetime) -> list[Answer]:
    """Under "it did not work out in all rounds"; a built slot can also be stopped."""
    k = key(release)
    answers = [(RETRY, f"{PREFIX}:retry:{step}:{k}"), (WAIT, f"{PREFIX}:wait:{k}")]
    if step != "script":  # no slot yet before the script: nothing to stop
        answers.insert(1, (STOP, f"{PREFIX}:stop:{k}"))
    return answers


Retry = Callable[[str, str], str]  # (step, slot key) -> what to say


class SlotAnswers:
    def __init__(
        self,
        root: Path,
        review: Review | None,
        production: Production | None,
        retry: Retry,
    ) -> None:
        self.root, self.review, self.production, self.retry = root, review, production, retry

    def _slot(self, k: str) -> Slot | None:
        for slot in load_slots(self.root / SLOTS_FILE).items:
            if key(slot.release) == k:
                return slot
        return None

    def press(self, data: str, now: datetime) -> tuple[str, str]:
        """His button: (toast, message for the chat, "" for none)."""
        parts = data.split(":")
        if len(parts) < 3 or parts[0] != PREFIX:
            return STALE, ""
        act, k = parts[1], parts[-1]
        if act == "retry" and len(parts) == 4 and parts[2] in STEPS:
            return "Пробую ще раз.", self.retry(parts[2], k)
        if act == "wait":
            return "Добре, чекаю сеансу.", ""
        slot = self._slot(k)
        if slot is None:
            return STALE, ""
        if act == "ok" and self.review and slot.state == State.SENT:
            return "Погоджено.", self.review.approve(now, str(slot.episode))
        if act == "go" and slot.state in (State.BUILT, State.HANDED_OFF):
            return "Добре, вийде за розкладом.", ""
        if act == "stop" and self.production:
            said = self.production.stop(now, slot.release)
            return "Зупиняю.", said
        return STALE, ""
