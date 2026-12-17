"""Asking him (his word 2026-12-17, roadmap T63).

"коли боту будь-якому з суміжних проектів потребується дія від мене, нехай він чітко
визначає питання і дає варіанти відповідей, які його влаштують".

Every message of the bot that waits for an action or an answer from him is a question:
short context lines, the last line the question itself ending with "?", and 2-4 different
answers as buttons, one a row, each one the factory takes. His own words stay welcome where
the factory reads them (a "Reply" to a script is an edit, the line after "✏" is a title, the
line after the intake's question is read with the first message). A vague question is
refused here, before anything goes to Telegram.
"""

from __future__ import annotations

from collections.abc import Sequence

ANSWERS = (2, 4)  # how many answers a question offers
ANSWER_LEN = 40  # characters of one answer: readable on a phone button

# One answer: (button label, callback data).
Answer = tuple[str, str]


class AskError(ValueError):
    """A question he could not answer at a glance."""


def check(text: str, answers: Sequence[Answer]) -> None:
    """Refuse a vague question: no question line, too few or too many answers, two alike."""
    lines = [x.strip() for x in text.strip().splitlines() if x.strip()]
    if not lines or not lines[-1].endswith("?"):
        raise AskError("the last line must be the question, ending with '?'")
    low, high = ANSWERS
    if not low <= len(answers) <= high:
        raise AskError(f"a question offers {low}-{high} answers, got {len(answers)}")
    for label, data in answers:
        if not label.strip() or len(label) > ANSWER_LEN:
            raise AskError(f"an answer is 1-{ANSWER_LEN} characters: {label!r}")
        if not data:
            raise AskError(f"the answer {label!r} has no button data")
    if len({_plain(label) for label, _ in answers}) != len(answers):
        raise AskError("the answers must differ")
    if len({data for _, data in answers}) != len(answers):
        raise AskError("two answers press the same button")


def rows(answers: Sequence[Answer]) -> list[list[Answer]]:
    """One answer a row: long labels stay readable on a phone."""
    return [[answer] for answer in answers]


def _plain(label: str) -> str:
    """The label without emoji, marks and case: "✅ Так" and "так" are alike."""
    return "".join(c for c in label.lower() if c.isalnum() or c == " ").strip()
