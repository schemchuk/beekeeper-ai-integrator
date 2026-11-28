"""Brain T11: his messages go to his brain's inbox; the factory keeps no speech base."""

import json
import re
from pathlib import Path

from beekeeper.factory.handover import PROJECT, Handover, inbox_path
from beekeeper.factory.service import Factory
from test_factory_service import NOW, FakeBot, FakeEars, FakeWall, drain, text, voice_note

ROOT = Path(__file__).resolve().parents[1]


def notes(inbox: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(inbox.glob("*.json"))]


def test_give_writes_one_whole_file_per_message(tmp_path):
    box = tmp_path / "inbox"
    path = Handover(box).give("  А було таке.  ", NOW, 7)
    assert path is not None and path.parent == box and path.suffix == ".json"
    assert notes(box) == [
        {
            "text": "А було таке.",
            "project": PROJECT,
            "how": "typed",
            "at": "2026-11-26T12:30:00+01:00",
            "ref": "7",
        }
    ]
    assert not list(box.glob(".*"))  # no temporary file left behind


def test_commands_and_empty_messages_are_not_handed_over(tmp_path):
    box = tmp_path / "inbox"
    assert Handover(box).give("/start", NOW, 1) is None
    assert Handover(box).give("   ", NOW, 2) is None
    assert not box.exists()


def test_a_failed_write_never_stops_the_message(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert Handover(blocker / "inbox").give("слово", NOW, 3) is None


def test_inbox_path_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("BRAIN_INBOX", str(tmp_path))
    assert inbox_path() == tmp_path
    monkeypatch.delenv("BRAIN_INBOX")
    assert inbox_path() == Path.home() / ".local/share/brain/work/inbox"


def test_factory_hands_texts_and_transcripts_to_the_brain(tmp_path):
    box = tmp_path / "brain-inbox"
    bot = FakeBot([[text(1, "Бджола мала, а мед носить"), voice_note(uid=8, caption="на четвер")]])
    factory = Factory(
        bot,
        root=tmp_path,
        clock=lambda: NOW,
        wall=FakeWall(),
        transcriber=FakeEars(),
        handover=Handover(box),
    )
    factory.poll_once(timeout=0)
    drain(factory)
    assert sorted((n["text"], n["how"], n["ref"]) for n in notes(box)) == [
        ("А було таке: ведмідь заснув у вулику.", "voice", "8"),
        ("Бджола мала, а мед носить", "typed", "1"),
        ("на четвер", "typed", "8"),
    ]
    assert not (tmp_path / "voice").exists()


def test_no_write_to_voice_left_in_the_code():
    """T11 done-when: nothing in the factory code writes to `voice/` any more. Only the
    TTS reference recordings in `voice/samples/` (local, gitignored) are read."""
    for path in (ROOT / "src").rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            for hit in re.findall(r"(?<![\w/])voice/[\w./-]*", line):
                assert hit.startswith("voice/samples/"), f"{path.name}: {line.strip()}"
