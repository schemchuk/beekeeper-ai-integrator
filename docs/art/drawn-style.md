# Drawn style: the art spec (T44)

The Hivewood look for our world (spec F8, ADR 013). Drawn by AI in Hivewood's manner
(`hivewood/docs/art/drawn-style.md`): the same canvas, part ids, joints, line and way of
colouring, so assembly draws our heroes the way it draws theirs. World, heroes, voices, words,
both languages, captions and the cover rule stay as they are. T45-T50 draw to this page; he
reads it before T45 starts.

## Heroes

- **Canvas** 300 x 400 (`viewBox="0 0 300 400"`) for every hero, feet (or the ground shadow of
  a flyer) on y = 400, centred on x = 150. The classic heroes have the same canvas.
- **One scale for all** (T47 checks it): one canvas unit is the same size on every hero, so
  heights compare as in the world. Heights from the feet, in canvas units:

  | Hero | id | Height | Build |
  |---|---|---|---|
  | Медунко, bear | `medunko` | about 390 (the biggest; fills the canvas) | standing on hind legs, broad, round belly |
  | Пилип | `pylyp` | about 340 | the human rig, the measure for the others |
  | Сірий, wolf | `siryi` | about 320 | standing on hind legs, lean, stooped |
  | Колючка, hedgehog | `koliuchka` | about 110 | four legs, low and round |
  | Бзинька, bee | `bzynka` | about 70 (the smallest) | flies; hovers at Pylyp's shoulder, body centre near y = 180 |

  The bee is small and the bear is big on every frame: a close shot of Бзинька comes from the
  camera, never from drawing her bigger.
- **Files** `characters/drawn/<id>.svg` (front view), `<id>-side.svg` (looks right; mirrored
  to walk left) and `<id>-back.svg` (away from the viewer, no face parts); the rig of all of
  them in `characters/drawn/rig.drawn.yaml`, as Hivewood's `rig.drawn.yaml`. One group per part,
  found by its `id`; flat vector shapes, no embedded images.
- **Upright rig** (Пилип, Медунко, Сірий), back to front: `leg-back`, `arm-back`, `body`,
  `head`, `leg-front`, `arm-front`; legs may be cut at the knee (`shin-back`, `shin-front`).
  `head` holds `eyes-open`, `eyes-closed`, `mouth-closed`, `mouth-open`, `mouth-wide` and
  whatever turns with the head (Pylyp's veiled hat and cyber monocle, Medunko's nightcap,
  Сірий's postman cap and ears). The front arm is the viewer's right.
- **Joint points** in the rig file, in canvas units: `neck` (where the head ends; the head
  turns round it), `front` and `back` (shoulders), `hip` and `knee` of each leg. A part turns
  round its own joint; a missing point fails by name (T45 test). `head_width` when ears or a
  hat make the head wider than 0.7 of the neck height.
- **Special rigs.**
  - Бзинька flies (needs A-fly): no `leg*` parts; `wing-back` and `wing-front` with a `pivot`,
    beating as an `own` movement; `fly` instead of `walk`; a ground `shadow` group. Antennae
    and the headset mic sit inside `head`. Drawn (T46): back to front `shadow`, `wing-back`,
    `wing-front`, `arm-back`, `body`, `head`, `arm-front` (both wings behind her body, little
    arms for `wave` and `point`); `flies: true` in the rig, wing roots in `points`, `flap` a
    fast beat (6 frames), `fly` a small bob; the side view beats both wings together.
  - Колючка walks on four legs (assembly's quadruped): `leg-front-a/b`, `leg-back-a/b`, the
    spines in `body`, `head` with `muzzle`. Drawn (T47): `kind: quadruped` in the rig, back to
    front `leg-front-b`, `leg-back-b`, `body`, `leg-front-a`, `leg-back-a`, `head` (the `a` pair
    is the near one, the head last so his snout is always in front); no arms; a four-beat walk
    that turns every leg; `front` and `back` are where his fore and hind legs join the body.
  - Сірий holds his postbag: `bag` with `parent: arm-back`, so it stays in the hand. Drawn (T47):
    his own `parts` list in the rig, `tail` first (behind everything, `own: swish`), `bag` right
    after `arm-back`.
- **Movements** start with Hivewood's: `idle talking point shrug laugh walk wave sit carry
  look_around hands_on_hips head_shake`; Pylyp adds `sit` at a computer and `typing` (T45).
- **Line** one outline weight for every hero and scene: 3 units at 300 x 400, round caps and
  joins, a dark warm brown `#3a2a1e`, never pure black. Detail lines (fur, spines, folds,
  embroidery) 1.5 units.
- **Palette** flat fills with one shade tone each. Shared with Hivewood: skin `#e8b88a`
  (shade `#c98e63`), the outline brown. Ours, from today's marks: monitor cyan `#3fd0e0`
  (LEDs, scarf, badges, screen glow), honey amber `#e8a33a`, the monocle's pink `#e86aa6`.
  Each hero's own colours are taken from his classic SVG and listed in the rig file when he is
  drawn (T45-T47); they are not invented.
- **Marks that stay** (bible/characters.md): Пилип's straw hat with the red-black band and
  translucent cyan veil, pink cyber monocle, grey sweater; Бзинька's pink visor, cyan LED
  antennae, headset mic; Медунко's nightcap with pompom and cyan scarf; Сірий's postman cap with
  the envelope badge, mailbag, notched ear; Колючка's honey-tipped spines and cyan
  honeycomb-cross badge (never a red cross).
- **Faces** neutral, glad, surprised, angry; the three mouth shapes as classic.
- **Pylyp from his photo** (T45): asked when T45 starts, used as a reference only, kept outside
  git (never in the repo, never in a commit). Drawn in code by `tools/drawn_heroes.py` (as the
  scenes: flat shapes, the files tested against the tool); `--sheet` writes
  `art/drawn/sheets/<id>.png` with every view and movement (a small hero shown bigger there).
  `tools/drawn_clip.py` renders a short clip of the drawn heroes on the drawn apiary through
  assembly (`--clip bzynka` her flight, `--clip walk` the three others walking) (heroes as `assets/v1.5` by `beekeeper.drawn_rig.asset_hero`), for him to look at. From the photo of 2026-12-12 he
  has a long grey moustache; the photo lives in `~/.local/share/beekeeper/reference/`.

## Locations

- **One picture per location, no times of day.** A winter script shows winter through what is
  in the picture (the зимівник), not through a second picture of the same place.
- **Every location shows monitors and computers**: Pylyp is a beekeeper-automator and inventor.
  At least one screen sits where a hero can stand in front of it.
- **Picture** 9:16, 1080 x 1920 when flattened; the action sits in the middle two thirds.
- **Layers** `art/drawn/scenes/<id>/layer-<n>-<name>.svg`, far to near, each on the same
  1080 x 1920 canvas so assembly can move them for parallax; a flattened `still.png` next to
  them. Drawn in code by `tools/drawn_scenes.py` (flat vector shapes, a fixed seed, the still
  through cairosvg); a test fails when a layer differs from what the tool draws. Line and palette as the heroes, so a hero stands in a scene without a seam.
- **Catalogue** `art/drawn/places.yaml` (T51): `id` and a one-line `about` per location; the
  director picks each shot's place from it (D-place), assembly draws that scene (A-scene).

| id | Location | In the picture | Task |
|---|---|---|---|
| `apiary` | пасіка | a modern apiary, Паливода hives in rows, monitors on posts among the hives, a laptop on a stand | T48 |
| `queen-lab` | лабораторія матковивідника | instrumental insemination stand under a microscope, incubators with displays, a monitor with queen records | T49 |
| `wintering-cellar` | зимівник | a cellar with wintering hives on racks, ventilation ducts, a climate-control panel with a screen | T49 |
| `workshop` | пасічна майстерня | machines, new boxes and frames, a computer driving a machine | T49 |
| `veranda` | веранда біля хати | the veranda with a view of the apiary, table with herbal tea and honey, a laptop | T49 |
| `fair` | ярмарок | a honey stall at a fair, jars and handmade goods, a tablet as the till | T49 |
| `hut` | хата (redrawn) | today's `hut`, so old scripts still have a place | T49 |
| `den` | барліг Медунка (redrawn) | today's `den`, so old scripts still have a place | T49 |

House rules hold in every picture: herbal tea, never coffee; nothing that mocks faith.

The phone and laptop close-ups are per-episode places drawn with that episode's text (T50):
`beekeeper screens` draws `phone` (the messages as chat bubbles; a phone shot with no screen
text shows the quotation in its line) and `monitor` (the monitor shots' screen text typed,
line numbers, the cursor after the last), in a monospace font, emoji as small flat icons,
and adds both to the episode's copy of the catalogue, `out/<episode>/places-<lang>.yaml`.

## The switch

`characters/style.yaml`: `style: classic | drawn`, read by every `beekeeper build`, so the
factory's builds follow it; no file means `classic`; a value other than these two stops the
build by name. `classic` builds exactly today's reel. `beekeeper build --style drawn` makes a
pilot build over the file; with no drawn art it fails and names each missing file (the rig, a
hero not drawn yet, the catalogue). Since T55 (his "так" to the pilot
reel 008, 2026-12-12) the file says `drawn`. Scripts are written without scene names (the
director picks the place, F8.4); an edit keeps an older script's scenes. Rollback is one word
in that file: `classic` builds a script with no scene in Pylyp's hut (`timing.CLASSIC_ROOM`),
an older script in its own scenes; tried once on 008 (T55).
