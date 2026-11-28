"""How Volodymyr speaks, read from his brain at run time (T11 of the brain).

Jobs that write to him or for Pylyp (`Job.voice`) get his own words with the prompt. They
come from the entries of his brain's data clone on this machine,
`~/.local/share/brain/entries/` (`BRAIN_DATA` overrides the clone), read-only and never
copied into this repo: the repo is public, the brain is private. Without the brain the
prompt says so and the job goes on.
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml

DEFAULT_DATA = Path("~/.local/share/brain")
KINDS = ("phrase", "sentence", "note", "story")
STORY_LIMIT = 600  # characters of a story; the manner shows in the start, the rest is long


def data_path() -> Path:
    value = os.environ.get("BRAIN_DATA")
    return Path(value or DEFAULT_DATA).expanduser()


def _entry(path: Path) -> tuple[str, str, str] | None:
    """(kind, his text, context note) of one entry file; None if it cannot be read."""
    try:
        raw = path.read_text(encoding="utf-8")
        _, head, body = raw.split("---", 2)
        meta = yaml.safe_load(head)
    except (OSError, ValueError, yaml.YAMLError):
        return None
    if not isinstance(meta, dict) or not isinstance(meta.get("text"), str):
        return None
    note = body.strip().splitlines()[0] if body.strip() else ""
    return str(meta.get("kind", "")), meta["text"].strip(), note


def his_words(data: Path | None = None) -> str:
    """His words from the brain as a block for a prompt."""
    root = data if data is not None else data_path()
    lines: list[str] = []
    for kind in KINDS:
        for path in sorted((root / "entries" / kind).glob("*.md")):
            found = _entry(path)
            if found is None:
                continue
            _, text, note = found
            if kind == "story" and len(text) > STORY_LIMIT:
                text = text[:STORY_LIMIT].rstrip() + " …"
            lines.append(f"- [{kind}] «{text}»" + (f" ({note})" if note else ""))
    if not lines:
        return "(his brain is not on this machine; write plainly and warmly)"
    return "\n".join(lines)
