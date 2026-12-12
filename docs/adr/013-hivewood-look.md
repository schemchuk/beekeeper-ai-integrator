# 013. The Hivewood look: drawn art, director, assembly

Status: ACCEPTED (Volodymyr, 2026-12-12, spec F8, interview round 5).

## Context

He wants the factory's cartoons to look like Hivewood's. Today the factory draws two scenes in
code (`hut`, `den`), shows heroes from the waist up and renders with its own Remotion project
(ADR 004); the scene of every line comes from `episode.yaml`. Hivewood went through the same
change (its ADR 008-009, track E): drawn SVG heroes with a rig (parts, joints, walk, views),
layered 9:16 locations, a `script/v1.1` handed to the director, a `shotplan/v1` and an
`assets.yaml` rendered by assembly (`~/.local/share/assembly`, adapter remotion-2d), its own
render as the fallback.

## Options

1. Redraw heroes and scenes inside the factory's own Remotion project. The art would match,
   the camera and staging would not; two renderers to keep alike.
2. **Use the studio's director and assembly like Hivewood**, with drawn art of our own world.
3. Copy Hivewood's code into the factory. Two copies of the same logic, against the brain's
   rule to share what several projects need.

## Decision

Option 2.

1. **Art.** `characters/drawn/` (hero SVGs + `rig.drawn.yaml`, Hivewood's part ids and joints)
   and `art/drawn/scenes/<id>/` (layers + still) drawn by AI in Hivewood's manner; one picture
   per location, no times of day. `characters/style.yaml` (`classic | drawn`, default `classic`)
   switches; `classic` builds byte-for-byte as today. His photo for Pylyp stays outside git.
2. **Script to director.** `beekeeper beats` writes `script/v1.1` from `episode.yaml` (beats,
   lines with `length_s` from the voiced DE and UA clips, actions, cast). The build calls
   `director direct` with `--places` (the location catalogue: id + one-line description),
   `--moves` (the rig's movements that assembly lists) and `--avoid` (what assembly lacks), as
   Hivewood's T52 does. One plan per language: the lines differ in length.
3. **Place per shot.** The director names a place for each shot; assembly draws that scene per
   shot. Both are new there (director task "place per shot", assembly task "scene per shot"),
   built by their own gates; Hivewood may use them later.
4. **Screens.** The phone and laptop close-ups become per-episode places: the factory draws a
   still of the screen with the episode's text and adds it to the catalogue of that episode.
5. **Cover.** `cover.png` stays the factory's (cover rule: glowing monitor, a hero, the title),
   drawn from the new art; the build puts it as frame 0 of the assembly video.
6. **Fallback.** Any assembly or director failure renders today's classic reel and tells him;
   the release never waits.
7. **No copied code.** What both projects need (the rig-to-assets writer, the build's
   `--avoid`/`--moves` logic) is checked against assembly's consumer kit first; if it is not
   there it is proposed to assembly, not copied from Hivewood.

## Consequences

- New dependencies: the director's and assembly's live clones; their tasks come first.
- Бзинька flies: needs a flying hero in assembly (hover, wings as own animation, no walk).
- The script job stops choosing scenes in the drawn style; it writes what happens and where
  it can happen, the director picks.
- Renders get slower (two directed plans per episode); fine for a nightly job.
