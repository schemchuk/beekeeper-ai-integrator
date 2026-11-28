"""His words go to his brain, not into this repo (T11 of the brain, its ADR 006 and 011).

The factory keeps no speech base of its own any more. Every message he sends (a text or a
transcribed voice note) is handed over as one JSON file into the inbox of the brain's data
clone on this machine, `~/.local/share/brain/work/inbox/` (`BRAIN_INBOX` overrides it). The
brain bot takes it from there, finds his words, saves them and says "записав: …" in its own
chat. The file is written under a temporary name and renamed, so the brain never reads half
of it. If the brain is not installed or not running, the files wait; a failed write is
logged and never stops the message.

The inbox is outside this repo: his words are never committed here (the repo is public).
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path

log = logging.getLogger("beekeeper.factory.handover")

PROJECT = "beekeeper-ai-integrator"
DEFAULT_INBOX = Path("~/.local/share/brain/work/inbox")


def inbox_path() -> Path:
    value = os.environ.get("BRAIN_INBOX")
    return Path(value or DEFAULT_INBOX).expanduser()


class Handover:
    def __init__(self, inbox: Path | None = None, project: str = PROJECT) -> None:
        self.inbox = inbox if inbox is not None else inbox_path()
        self.project = project

    def give(self, text: str, at: datetime, uid: int, how: str = "typed") -> Path | None:
        """Hand one message of his to the brain; None if there was nothing to hand over."""
        body = text.strip()
        if not body or body.startswith("/"):
            return None
        note = {
            "text": body,
            "project": self.project,
            "how": how,
            "at": at.isoformat(timespec="seconds"),
            "ref": str(uid),
        }
        name = f"{at.strftime('%Y%m%dT%H%M%S')}-{self.project}-{uid}-{how}"
        try:
            self.inbox.mkdir(parents=True, exist_ok=True)
            tmp = self.inbox / f".{name}.tmp"
            tmp.write_text(json.dumps(note, ensure_ascii=False), encoding="utf-8")
            target = self.inbox / f"{name}.json"
            os.replace(tmp, target)
        except OSError:
            log.exception("could not hand message %s to the brain", uid)
            return None
        return target
