"""The episode as the director's script (spec F8, ADR 013, T51).

`beekeeper beats` turns `episode.yaml` into a `script/v1.1` per language: the director
(`schemchuk/director`) plans the shots from it, picking each shot's place from the location
catalogue `art/drawn/places.yaml` (`director direct --places`). The file is built by code,
with no model: the same episode and voices give the same script.

- Every item of `lines` is one event, in order. A spoken line is `l<index>` (the ids of
  `stats/v1`), its text word for word from the episode and its `length_s` from the voiced
  clip in `timeline-<lang>.json`. An item with no speaker is a silent action `a<index>`:
  what is seen, and the screen text in that language.
- Beats: the hook (up to the item marked `at: hook`, else the first), the payoff (the last
  item), and the middle in runs of at most three items, cut where the classic scene changes.
  A beat's summary is the staging of its items (`shot.action`), so the director knows what
  happens; the episode's scene names are not passed as places (F8.4), only as atmosphere.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from beekeeper import hedgehog
from beekeeper.episode import Episode, Line

CONTRACT = "script/v1.1"  # lines carry `length_s` (director T15b)
STYLE = "lively-comedy"  # the director's style (`director styles`), Hivewood's too
ASPECT = "9:16"
LANGUAGE = {"de": "de", "ua": "uk"}  # BCP 47 of the lines
MIDDLE = 3  # most items in one middle beat
SUMMARY_MAX = 500
CONTEXT_MAX = 2000

# Who is who, for the director (bible/characters.md, the marks in docs/art/drawn-style.md).
NAMES = {
    "pylyp": {"ua": "Пилип", "de": "Philipp"},
    "bzynka": {"ua": "Бзинька", "de": "Bsinka"},
    "medunko": {"ua": "Медунко", "de": "Medunko"},
    "siryi": {"ua": "Сірий", "de": "Isegrim"},
    "koliuchka": {"ua": "Колючка", "de": "Pieks"},
}
ABOUT = {
    "pylyp": "Beekeeper turned automation engineer, 57, straight back and an ironic smile;"
    " straw hat with a cyan veil, pink cyber monocle, grey sweater.",
    "bzynka": "A small bee who flies at Pylyp's shoulder, his toughest code reviewer;"
    " pink visor, cyan LED antennae, headset mic.",
    "medunko": "A big polite bear, the neighbour who always asks for honey; nightcap with"
    " a pompom, cyan scarf. In winter he sleeps in his den.",
    "siryi": "An old cunning wolf, the forest postman who brings letters; postman cap with"
    " an envelope badge, mailbag, notched ear.",
    "koliuchka": "A prickly hedgehog on four legs; honey-tipped spines, cyan honeycomb badge."
    " Never asleep, in any season. Almost always about in the open places (the apiary, the"
    " veranda, the fair): in the background when he has no line; indoors only now and then."
    " When he comes near, a light snorting and rustling is heard.",
}
WORLD = {
    "ua": "Світ українського пасічника: Пилип, пасічник, що став інженером з автоматизації,"
    " і його лісові друзі. Мальований 2D-мультфільм, вертикальне відео.",
    "de": "Die Welt eines ukrainischen Imkers: Philipp, Imker und heute"
    " Automatisierungsingenieur, und seine Freunde aus dem Wald. Gezeichneter"
    " 2D-Trickfilm, Hochformat.",
}
SEASONS = {
    "ua": {"spring": "весна", "summer": "літо", "autumn": "осінь", "winter": "зима"},
    "de": {"spring": "Frühling", "summer": "Sommer", "autumn": "Herbst", "winter": "Winter"},
}
SEASON = {"ua": "Пора року", "de": "Jahreszeit"}
SHOWN = {"ua": "Що видно", "de": "Was zu sehen ist"}
SCREEN = {"ua": "На екрані", "de": "Auf dem Bildschirm"}


class BeatsError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Voiced:
    """What the timeline says about one language: seconds per spoken line, the reel's length."""

    lengths: dict[int, float]
    seconds: float


def voiced(ep: Episode, timeline: dict[str, Any], lang: str) -> Voiced:
    """Seconds of each spoken line from `timeline-<lang>.json`; a stale timeline (other
    lines or other words than the episode) fails by name."""
    fps = timeline.get("fps")
    items = timeline.get("lines") or []
    if not fps or len(items) != len(ep.lines):
        raise BeatsError([f"timeline-{lang}.json is stale: run `beekeeper timing` again"])
    lengths: dict[int, float] = {}
    for i, (line, item) in enumerate(zip(ep.lines, items, strict=True)):
        speech = item.get("speech")
        text = line.text.get(lang, "").strip()
        if bool(speech) != bool(text) or (speech and speech["text"].strip() != text):
            raise BeatsError(
                [f"timeline-{lang}.json line {i} is not the episode's: run `beekeeper timing`"]
            )
        if speech:
            lengths[i] = round((speech["end"] - speech["start"]) / fps, 2)
    return Voiced(lengths, round(timeline["duration"] / fps, 2))


def groups(ep: Episode) -> list[tuple[str, list[int]]]:
    """(role, item indexes) of each beat, in order."""
    n = len(ep.lines)
    hook = next((i for i, line in enumerate(ep.lines) if line.shot.get("at") == "hook"), 0)
    out: list[tuple[str, list[int]]] = [("hook", list(range(hook + 1)))]
    middle = list(range(hook + 1, n - 1)) if n - 1 > hook else []
    runs: list[list[int]] = []
    for i in middle:
        scene = ep.lines[i].shot.get("scene")
        last = runs[-1] if runs else None
        if last is None or len(last) >= MIDDLE or ep.lines[last[-1]].shot.get("scene") != scene:
            runs.append([i])
        else:
            last.append(i)
    for k, run in enumerate(runs):
        role = "setup" if k == 0 else "turn" if k == len(runs) - 1 else "build"
        out.append((role, run))
    if n - 1 > hook:
        out.append(("payoff", [n - 1]))
    return out


def _name(who: str, lang: str) -> str:
    return NAMES.get(who, {}).get(lang, who)


def _screen(line: Line, lang: str) -> str:
    texts = [" ".join(t.split()) for t in line.onscreen.get(lang, [])]
    return f"{SCREEN[lang]}: «{' / '.join(texts)}»" if texts else ""


def _sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    return text if text.endswith((".", "!", "?", "»", "…")) else f"{text}."


def _seen(line: Line, lang: str) -> str:
    """What is seen in one item: its staging and its screen text, each a sentence."""
    staging = _sentence(line.shot.get("action") or line.action or "")
    if line.who and staging:
        staging = f"{_name(line.who, lang)}: {staging}"
    return " ".join(p for p in (staging, _sentence(_screen(line, lang))) if p)


def _event(ep: Episode, i: int, lang: str, timing: Voiced) -> dict[str, Any]:
    line = ep.lines[i]
    text = line.text.get(lang, "").strip()
    if line.who and text:
        return {
            "kind": "line",
            "id": f"l{i}",
            "speaker": line.who,
            "text": text,
            "length_s": timing.lengths[i],
        }
    event: dict[str, Any] = {"kind": "action", "id": f"a{i}"}
    if line.who:
        event["who"] = [line.who]
    event["text"] = _seen(line, lang) or "…"
    return event


def _summary(ep: Episode, items: list[int], lang: str) -> str:
    seen = [_seen(ep.lines[i], lang) for i in items]
    text = " ".join(s for s in seen if s)
    if not text:
        text = " ".join(_name(ep.lines[i].who or "", lang) for i in items).strip() or "…"
    return text[: SUMMARY_MAX - 1] + "…" if len(text) > SUMMARY_MAX else text


def context(ep: Episode, lang: str) -> str:
    """The world in a few sentences, the season and the episode's look as atmosphere."""
    parts = [WORLD[lang]]
    if ep.extra.get("season"):
        season = str(ep.extra["season"])
        parts.append(f"{SEASON[lang]}: {SEASONS[lang].get(season, season)}.")
    if ep.scenes:
        parts.append(f"{SHOWN[lang]}: " + " ".join(f"{d.strip()}." for d in ep.scenes.values()))
    text = " ".join(parts)
    return text[: CONTEXT_MAX - 1] + "…" if len(text) > CONTEXT_MAX else text


def script(ep: Episode, lang: str, timeline: dict[str, Any]) -> dict[str, Any]:
    """The `script/v1.1` document of one language."""
    timing = voiced(ep, timeline, lang)
    beats = [
        {
            "id": f"b{n}",
            "role": role,
            "summary": _summary(ep, items, lang),
            "events": [_event(ep, i, lang, timing) for i in items],
        }
        for n, (role, items) in enumerate(groups(ep), start=1)
    ]
    heroes = [line.who for line in ep.lines if line.who]
    cover = ep.cover.who if ep.cover else []
    cast = list(dict.fromkeys(heroes + cover)) or ["pylyp"]
    if hedgehog.WHO not in cast:  # always about, even with no line (T59)
        cast.append(hedgehog.WHO)
    return {
        "contract": CONTRACT,
        "id": f"{ep.id}-{lang}",
        "title": ep.title[lang],
        "language": LANGUAGE[lang],
        "style": STYLE,
        "target": {"length_s": timing.seconds, "format": {"aspect": ASPECT}},
        "context": context(ep, lang),
        "cast": [
            {"id": who, "description": f"{_name(who, lang)}. {ABOUT.get(who, '')}".strip()}
            for who in cast
        ],
        "beats": beats,
    }


def write(ep: Episode, ep_dir: Path, lang: str) -> Path:
    """`out/<id>-<slug>/script-<lang>.json` from the episode and its voiced timeline."""
    path = ep_dir / f"timeline-{lang}.json"
    if not path.exists():
        raise BeatsError([f"{path}: no timeline: run `beekeeper voices` and `timing` first"])
    doc = script(ep, lang, json.loads(path.read_text(encoding="utf-8")))
    out = ep_dir / f"script-{lang}.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out
