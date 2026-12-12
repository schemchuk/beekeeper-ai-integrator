"""Short clips of the drawn heroes on the drawn apiary, rendered by assembly, for him to look at
(T46: Бзинька flying beside Pylyp; T47: Медунко, Сірий and Колючка walking). Not reels: no voice,
no captions, no cover.

    uv run python tools/drawn_clip.py [--clip bzynka|walk] [--assembly ~/VS_Code_projects/studio/team/assembly]

Writes `out/drawn/clip-<name>/` (git-ignored): the heroes' SVGs and the apiary's layers copied
in, `assets.yaml` (assets/v1.5, the heroes by `beekeeper.drawn_rig.asset_hero`), `plan.json`
(shotplan/v1), then `assembly check` and `assembly render` -> `clip-<name>.mp4`. `bzynka`: she
hovers at his shoulder, flies across him, he waves to her, a close shot of her. `walk`: each of
the three walks across the apiary beside Pylyp, then the bear, Pylyp and the wolf side by side
(one scale), Медунко waving his "Добрий день", and a close shot of Колючка.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from beekeeper import drawn_rig  # noqa: E402

OUT = ROOT / "out/drawn"
SCENE = ROOT / "art/drawn/scenes/apiary"
DEPTHS = {"sky": 1, "far": 0.6, "apiary": 0.3, "near": 0}
ASSEMBLY = Path.home() / "VS_Code_projects/studio/team/assembly"


def shot(
    n: int, start: float, length: float, size: str, frame: list, action: str, end: bool = False
) -> dict:
    return {
        "id": f"s{n}",
        "beat_id": f"b{n}",
        "start_s": start,
        "length_s": length,
        "size": size,
        "angle": "eye",
        "move": "static",
        "frame": frame,
        "action": action,
        "transition": "end" if end else "cut",
    }


def _bzynka() -> tuple[list, list]:
    shots = [
        shot(
            1,
            0,
            3,
            "wide",
            [{"who": "pylyp", "where": "left"}, {"who": "bzynka", "where": "center"}],
            "Бзинька hovers at Pylyp's shoulder, her wings beating.",
        ),
        shot(
            2,
            3,
            3,
            "wide",
            [{"who": "pylyp", "where": "center"}, {"who": "bzynka", "where": "right"}],
            "Бзинька flies across in front of Pylyp, right to left.",
        ),
        shot(
            3,
            6,
            2.5,
            "wide",
            [{"who": "pylyp", "where": "left"}, {"who": "bzynka", "where": "center"}],
            "Pylyp waves to her; she hovers and looks around.",
        ),
        shot(
            4,
            8.5,
            2,
            "close",
            [{"who": "bzynka", "where": "center"}],
            "Close on Бзинька, hovering.",
            end=True,
        ),
    ]
    acts = [
        {"hero": "bzynka", "move": "fly", "shot": "s2", "from": "right", "to": "left"},
        {"hero": "pylyp", "move": "wave", "shot": "s3"},
        {"hero": "bzynka", "move": "look_around", "shot": "s3"},
    ]
    return shots, acts


def _walk() -> tuple[list, list]:
    def pair(who: str, at: str, him: str) -> list:
        return [{"who": who, "where": at}, {"who": "pylyp", "where": him}]

    shots = [
        shot(1, 0, 3.5, "wide", pair("medunko", "left", "right"), "Медунко walks up to Pylyp."),
        shot(2, 3.5, 3.5, "wide", pair("siryi", "right", "left"), "Сірий walks up to Pylyp."),
        shot(3, 7, 3, "wide", pair("koliuchka", "left", "right"), "Колючка trots up to Pylyp."),
        shot(
            4,
            10,
            3,
            "wide",
            [
                {"who": "medunko", "where": "left"},
                {"who": "pylyp", "where": "center"},
                {"who": "siryi", "where": "right"},
            ],
            "The bear, Pylyp and the wolf side by side; Медунко waves.",
        ),
        shot(
            5,
            13,
            2.5,
            "close",
            [{"who": "koliuchka", "where": "center"}],
            "Close on Колючка.",
            True,
        ),
    ]
    acts = [
        {"hero": "medunko", "move": "walk", "shot": "s1", "from": "left", "to": "center"},
        {"hero": "siryi", "move": "walk", "shot": "s2", "from": "right", "to": "center"},
        {"hero": "koliuchka", "move": "walk", "shot": "s3", "from": "left", "to": "center"},
        {"hero": "medunko", "move": "wave", "shot": "s4"},
        {"hero": "koliuchka", "move": "look_around", "shot": "s5"},
    ]
    return shots, acts


CLIPS = {
    "bzynka": (("pylyp", "bzynka"), _bzynka, "t46"),
    "walk": (("pylyp", "medunko", "siryi", "koliuchka"), _walk, "t47"),
}


def plan(name: str = "bzynka") -> dict:
    shots = CLIPS[name][1]()[0]
    last = shots[-1]
    return {
        "contract": "shotplan/v1",
        "id": f"plan-{CLIPS[name][2]}-clip-{name}",
        "script_id": f"{CLIPS[name][2]}-clip-{name}",
        "style": "lively-comedy",
        "made_at": "2026-12-12T12:00:00Z",
        "length_s": last["start_s"] + last["length_s"],
        "format": {"aspect": "9:16"},
        "shots": shots,
    }


def assets(rig: dict, name: str = "bzynka") -> dict:
    layers = sorted(SCENE.glob("layer-*.svg"))
    rights = {k: rig["rights"][k] for k in ("licence", "commercial", "ai_generated")}
    return {
        "contract": "assets/v1.5",
        "project": "beekeeper",
        "profiles": {"clip": {"aspect": "9:16", "width": 1080, "height": 1920, "fps": 30}},
        "heroes": [
            drawn_rig.asset_hero(rig, h, lambda p: "heroes/" + Path(p).name) for h in CLIPS[name][0]
        ],
        "acts": CLIPS[name][1]()[1],
        "scenes": [
            {
                "id": "apiary",
                "image": "scenes/apiary/still.png",
                "layers": [
                    {"image": f"scenes/apiary/{p.name}", "depth": DEPTHS[p.stem.split("-", 2)[2]]}
                    for p in layers
                ],
                "source": "drawn in code (tools/drawn_scenes.py)",
                **rights,
            }
        ],
    }


def build(out: Path, name: str = "bzynka") -> tuple[Path, Path]:
    rig = drawn_rig.load(ROOT)
    if found := drawn_rig.problems(ROOT):
        raise SystemExit("the drawn rig is not ready:\n" + "\n".join(found))
    if out.exists():
        shutil.rmtree(out)
    (out / "heroes").mkdir(parents=True)
    for hero in CLIPS[name][0]:
        for svg in (ROOT / "characters/drawn").glob(f"{hero}*.svg"):
            shutil.copy(svg, out / "heroes" / svg.name)
    shutil.copytree(SCENE, out / "scenes/apiary")
    assets_path, plan_path = out / "assets.yaml", out / "plan.json"
    assets_path.write_text(
        yaml.safe_dump(assets(rig, name), allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    plan_path.write_text(
        json.dumps(plan(name), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return plan_path, assets_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--assembly", type=Path, default=ASSEMBLY, help="assembly's clone")
    parser.add_argument("--clip", choices=sorted(CLIPS), default="bzynka", help="which clip")
    parser.add_argument("--no-render", action="store_true", help="write and check only")
    args = parser.parse_args()
    out = OUT / f"clip-{args.clip}"
    plan_path, assets_path = build(out, args.clip)
    run = ["uv", "run", "--project", str(args.assembly), "assembly"]
    subprocess.run([*run, "check", str(plan_path), str(assets_path)], check=True)
    if not args.no_render:
        video = out / f"clip-{args.clip}.mp4"
        subprocess.run(
            [*run, "render", str(plan_path), str(assets_path), "-o", str(video), "--wait", "600"],
            check=True,
        )
        print(video.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
