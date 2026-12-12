"""What assembly needs to draw an episode in the drawn style (spec F8, ADR 013; T52).

`beekeeper assets` writes `out/<id>-<slug>/assets-<lang>.yaml` (`assets/v1.5`) for the
director's plan of that language (`plan-<lang>.json`, `director direct --places --moves
--sounds`). Assembly reads every file relative to that YAML and never outside its folder, so
the drawn heroes and locations are copied into the episode's folder (`drawn/`); the voices,
sounds and screens are there already.

- `heroes`: every hero of the drawn rig (`beekeeper.drawn_rig.asset_hero`): parts, points,
  movements, views.
- `acts`: the plan's `moves`, one act each, on the plan's shot. A walk of the flyer is her
  `fly`, a fly of a walker his `walk`; a movement the hero does not have, or assembly's
  adapter does not play (`assembly capabilities`: `typing` today), is left out and named in
  the notes, never silently.
- `scenes`: every location of `art/drawn/places.yaml`, its layers far to near and its still;
  and the episode's own screens (`beekeeper screens`, T50: `phone`, `monitor`).
- `voice`: one entry per spoken line, id `l<index>` (the script's and `stats/v1`'s), its
  text word for word, its WAV and the mouth levels the classic timing computed.
- `sounds`: the synthesized effects (`beekeeper.sfx`), id = name, as the director was told.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from beekeeper import drawn_rig, sfx

ROOT = Path(__file__).resolve().parents[2]
ASSEMBLY = Path(os.environ.get("ASSEMBLY_HOME", Path.home() / ".local/share/assembly"))
CONTRACT = "assets/v1.5"
PROJECT = "beekeeper"
PROFILE = {
    "aspect": "9:16",
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "captions": "line",
    "captions_at": "top",
}
HEROES = "characters/drawn"
SCENES = "art/drawn/scenes"
CATALOGUE = "art/drawn/places.yaml"
SWAP = {"walk": "fly", "fly": "walk"}  # the same going somewhere, for a flyer or a walker
OWN = {"licence": "own", "commercial": True}
SCENE_RIGHTS = {"source": "drawn in code (tools/drawn_scenes.py)", **OWN, "ai_generated": True}
SCREEN_RIGHTS = {"source": "drawn in code (beekeeper screens)", **OWN, "ai_generated": True}
VOICE_RIGHTS = {"source": "synthesized speech (beekeeper voices)", **OWN, "ai_generated": True}
SOUND_RIGHTS = {"source": "synthesized in code (beekeeper.sfx)", **OWN, "ai_generated": False}


class AssetsError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass
class Built:
    path: Path
    notes: list[str] = field(default_factory=list)


def _json(path: Path, what: str) -> dict[str, Any]:
    if not path.is_file():
        raise AssetsError([f"{path}: no {what}"])
    return json.loads(path.read_text(encoding="utf-8"))


def _scene(scene_id: str, folder: Path, ep_dir: Path, rights: dict) -> dict[str, Any]:
    rel = folder.relative_to(ep_dir).as_posix()
    layers = sorted(folder.glob("layer-*.svg"))
    if not layers or not (folder / "still.png").is_file():
        raise AssetsError([f"{folder}: scene {scene_id!r} needs its layers and still.png"])
    return {
        "id": scene_id,
        "image": f"{rel}/still.png",
        "layers": [{"image": f"{rel}/{p.name}"} for p in layers],
        **rights,
    }


def scenes(ep_dir: Path, lang: str, root: Path = ROOT) -> list[dict[str, Any]]:
    """The catalogue's locations, copied to `drawn/scenes/`, then the episode's screens."""
    out = []
    for place in yaml.safe_load((root / CATALOGUE).read_text(encoding="utf-8")):
        target = ep_dir / "drawn/scenes" / place["id"]
        shutil.copytree(root / SCENES / place["id"], target, dirs_exist_ok=True)
        out.append(_scene(place["id"], target, ep_dir, SCENE_RIGHTS))
    screens = ep_dir / "screens" / lang
    for name in ("phone", "monitor"):
        if (screens / name).is_dir():
            out.append(_scene(name, screens / name, ep_dir, SCREEN_RIGHTS))
    return out


def heroes(rig: dict, ep_dir: Path, root: Path = ROOT) -> list[dict[str, Any]]:
    """Every drawn hero, its SVGs copied to `drawn/heroes/`."""
    folder = ep_dir / "drawn/heroes"
    folder.mkdir(parents=True, exist_ok=True)
    for svg in (root / HEROES).glob("*.svg"):
        shutil.copy(svg, folder / svg.name)
    return [
        drawn_rig.asset_hero(rig, hero, lambda p: "drawn/heroes/" + Path(p).name)
        for hero in rig["heroes"]
    ]


def played(assembly: Path = ASSEMBLY) -> set[str]:
    """The movements assembly's adapter plays (`assembly capabilities --json`)."""
    run = ["uv", "run", "-q", "--project", str(assembly), "assembly", "capabilities", "--json"]
    try:
        done = subprocess.run(run, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        raise AssetsError([f"{assembly}: `assembly capabilities` failed: {e}"]) from e
    return set(json.loads(done.stdout)["movements"])


def acts(
    plan: dict, hero_moves: dict[str, set[str]], plays: set[str]
) -> tuple[list[dict], list[str]]:
    """The plan's moves as assembly's acts; what cannot be played goes to the notes."""
    out, notes = [], []
    for shot in plan["shots"]:
        for move in shot.get("moves") or []:
            who, name = move["who"], move["move"]
            has = hero_moves.get(who, set()) & plays
            if name not in has and SWAP.get(name) in has:
                name = SWAP[name]
            if name not in has:
                notes.append(f"shot {shot['id']}: {who} {move['move']!r} is not played, left out")
                continue
            act = {"hero": who, "move": name, "shot": shot["id"]}
            if "from" in move and "to" in move:
                act.update({"from": move["from"], "to": move["to"]})
            out.append(act)
    return out, notes


def voice(timeline: dict, ep_dir: Path) -> list[dict[str, Any]]:
    """One entry per spoken line of the voiced timeline, its mouth levels kept."""
    out, missing = [], []
    for line in timeline["lines"]:
        speech = line.get("speech")
        if not speech:
            continue
        if not (ep_dir / speech["audio"]).is_file():
            missing.append(f"{ep_dir / speech['audio']}: no voice: run `beekeeper voices`")
        item = {
            "id": f"l{line['index']}",
            "who": line["who"],
            "text": speech["text"],
            "audio": speech["audio"],
            **VOICE_RIGHTS,
        }
        if speech.get("mouth"):
            item["mouth"] = {"fps": timeline["fps"], "levels": speech["mouth"]}
        out.append(item)
    if missing:
        raise AssetsError(missing)
    return out


def sounds(ep_dir: Path) -> list[dict[str, Any]]:
    paths = sfx.write_sfx(set(sfx.LIBRARY), ep_dir)
    return [{"id": name, "audio": path, **SOUND_RIGHTS} for name, path in paths.items()]


def build(
    ep_dir: Path, lang: str, plays: set[str], root: Path = ROOT
) -> tuple[dict[str, Any], list[str]]:
    """The assets document for `plan-<lang>.json`, and notes on what was left out."""
    plan = _json(ep_dir / f"plan-{lang}.json", "plan: run `director direct` on the script")
    timeline = _json(ep_dir / f"timeline-{lang}.json", "timeline: run `beekeeper timing`")
    rig = drawn_rig.load(root)
    if found := drawn_rig.problems(root):
        raise AssetsError(["the drawn rig is not ready:", *found])
    cast = heroes(rig, ep_dir, root)
    moved, notes = acts(plan, {h["id"]: set(h["moves"]) for h in cast}, plays)
    doc = {
        "contract": CONTRACT,
        "project": PROJECT,
        "profiles": {"reel": PROFILE},
        "heroes": cast,
        "scenes": scenes(ep_dir, lang, root),
        "voice": voice(timeline, ep_dir),
        "sounds": sounds(ep_dir),
        "acts": moved,
    }
    return doc, notes


def write(ep_dir: Path, lang: str, plays: set[str], root: Path = ROOT) -> Built:
    doc, notes = build(ep_dir, lang, plays, root)
    path = ep_dir / f"assets-{lang}.yaml"
    path.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return Built(path, notes)
