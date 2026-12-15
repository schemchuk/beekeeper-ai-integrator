# Roadmap

Status: M1-M2 ACCEPTED (Volodymyr, 2026-11-25). M5 ACCEPTED (Volodymyr, 2026-11-26; gate 4 of 4:
interview -> spec -> architecture -> **tasks**).
Sources: `docs/product.md`, `docs/spec.md`, `docs/architecture.md`, `docs/adr/001-010`. One task = one small PR-sized step with tests.
Tasks marked **postpilot** are requests (`docs/postpilot-requests.md`), built in postpilot's
own process, not here.

## M1. MVP: episode 002 from YAML to two reels

Goal (`docs/product.md` §9): `beekeeper build episodes/002-medunko-v-splyachtsi` gives
`out/002-.../reel_de.mp4` and `reel_ua.mp4` with no manual timing or assembly; the DE reel
goes to postpilot by hand with `/work ai`.

| # | Task | Done when |
|---|------|-----------|
| T01 ✅ | Python package skeleton: `pyproject.toml`, `src/beekeeper/`, CLI `beekeeper`, pytest, ruff, CI on GitHub Actions | `beekeeper --help` runs, CI green |
| T02 ✅ | Episode schema (ADR 001): load and validate `episode.yaml` (lines, `who`, `ua`/`de`, optional `shot`, `onscreen`, `sfx`, `pause`), clear errors with line numbers | 002 validates; broken samples fail with a readable message |
| T03 ✅ | Voice step (ADR 003): one `synthesize()` interface over the existing `tools/holos_engine.py`, `chatterbox_engine.py` and Piper, settings from `cast.yaml`, `fx` with rubberband, loudness, 48 kHz; per-line cache by hash | 002 voiced in UA and DE; a one-line edit re-voices one line |
| T04 ✅ | Timing step: durations from wav + pauses -> `timeline.json` per language (lines, on-screen texts, sfx, start/end in frames at 30 fps) | timeline matches the wav lengths; unit tests |
| T05 ✅ | Remotion project (ADR 004): composition 1080x1920 30 fps reading `timeline.json`, audio track, subtitles in Inter, scenes as plain backgrounds | a render of 002 plays with correct sync |
| T06 ✅ | Characters as components from `characters/*.svg`: idle, talking (mouth/pose switch while their line plays), simple entrance | Pylyp and Medunko move and talk in 002 |
| T07 ✅ | Scenes for 002: hut (night, snow, laptop, phone) and den; phone close-up with message pop-ins and buzz sfx | both scenes look like the script |
| T08 ✅ | `render` + `check` steps (ADR 002): Python calls Remotion per language, then checks the output contract (H.264 yuv420p, 1080x1920, 30 fps, AAC 48 kHz, 3-90 s, < 20 MB) | `beekeeper build` makes both reels and passes `check` |
| T09 ✅ | Script finished: Volodymyr's edits to 002 (Pylyp's lines in his words, final punchline) | he approves the text |
| T10 ✅ | First real reel: build 002, Volodymyr watches, fixes, then `/work ai` the DE reel | the reel is published by postpilot |

Order: T01-T04, then T05-T08, T09 can run in parallel any time before T10.
After T10: ask Volodymyr about making the repo public (BRIEF: public with the first finished reel).

## M2. Automatic handoff (ADR 005)

| # | Task |
|---|------|
| **postpilot** | ADR + `factory-intake` workflow: approved item at `release_at`, idempotent by `episode` |
| T11 ✅ | `post` block in `episode.yaml` (DE + UA post text), approved with the script. Rules (2026-11-26): the first line is a hook (a pain or a question, not "Neuer Zeichentrickfilm"); a question at the end that invites comments; an offer, never a request ("Wiederkehrende Aufgaben im Team? Schreiben Sie mir."); a "grain" for the reader (tip, script, link to the real code); `beekeeper validate` checks the parts are there |
| T21 ✅ | Cover (BRIEF cover rule): `cover` block in `episode.yaml` (monitor text with a recognizable IT pain, character, title); Remotion still `cover.png` and the same picture as frame 0 of both reels; `check` fails a reel without it |
| T12 ❌ | Superseded by T33 (ADR 009). Was: `handoff` step: `sendVideo` of the DE reel to his chat, then `workflow_dispatch` with the v1 JSON; `.env` secrets; retry + Telegram alert; UA reel archived |

## M3. Telegram workflow (`docs/product.md` §5)

Superseded by M5 (2026-11-26): the factory runs its own Telegram bot (ADR 006), postpilot
only publishes; the monthly plan is dropped (spec §7 Q1). Kept for history.

| # | Task |
|---|------|
| **postpilot** | Ideas and tall tales in via Telegram, handed to the factory |
| T13 | Idea intake: sort incoming stories into `bible/` as `bible/README.md` says |
| **postpilot** | Script review in Telegram: UA + DE side by side, his UA edits, silent approval the morning before release |
| T14 | UA edit -> DE update with changed words marked |
| **postpilot** | Monthly plan: sent on the 20th, warning on the 24th, accepted on the 25th morning |
| T15 | Monthly plan generator from `bible/apiary-calendar.md`, `bible/ideas.md`, `bible/schedule.md` (Tue + Thu 08:00 Berlin) |
| T16 | Scheduler on the laptop: build the day before release after the script is accepted |

## M4. Two episodes a week, steady

T17-T20 stay as the backlog after M5; the postpilot statistics row is replaced by F6.

| # | Task |
|---|------|
| T17 | Scene library: job interview, Jobcenter, apiary (seasons), office |
| T18 | Script generator: seed in, 3 options out, he picks one |
| T19 | Music decision (open question, `docs/product.md` §10) |
| **postpilot** | Statistics for factory reels, monthly overview in Telegram |
| T20 | After 8 LinkedIn weeks: remind him about a free YouTube Shorts test |

## M5. The factory (`docs/spec.md`, `docs/architecture.md`, ADR 006-010)

Goal (spec §5): episode 003 goes from an idea in Telegram to a post published by postpilot,
with no manual step on the factory side. Code in `src/beekeeper/factory/`; Telegram, GitHub
and Claude behind interfaces with fakes, so CI never calls them.

| # | Task | Done when |
|---|------|-----------|
| T22 ✅ | Calendar (`calendar.py`): next release slots Tue/Thu 08:00 Europe/Berlin, every deadline of a slot (T-5d ask, T-4d 20:00, T-3d 02:00 script, 07:00 send, T-1d 07:00 accept) | unit tests with a fake clock, DST in March and October |
| T23 ✅ | State (ADR 007): `factory/queue.yaml` and `factory/slots.yaml` load/save; queue ops edit, move, delete, first; release date per item; slot states and transitions | unit tests for every op and transition, invalid transitions refused |
| T24 ✅ | Telegram client (`telegram.py`): `getUpdates`, `sendMessage`, `sendVideo`, `sendPhoto`, inline buttons, `getFile`; serves only `FACTORY_CHAT_ID`; config from `.env` | tests with a fake HTTP layer; a live smoke test by hand with his bot |
| T25 ✅ | `beekeeper factory` process: poller, worker (one job at a time), clock every 15 min and on wake; systemd user unit + `loginctl enable-linger` steps in the docs | the service starts, survives a restart, answers `/start` |
| T26 ✅ | Brain (ADR 008): `claude -p` wrapper, one prompt file per job in `prompts/`, JSON answer checked against a schema, auth error -> plain alert | tests with recorded answers |
| T27 ✅ | Idea intake (F1.1-F1.3): text -> brain: story, command or both; story saved verbatim and sorted into `bible/`, becomes a queue item; unsure -> one short question; git sync commits `content: ...` and pushes | a sample tall tale ends up in `bible/` and the queue |
| T28 ✅ | Voice notes (ADR 010): download, local whisper to Ukrainian, "Почув так: ..." back, then T27 | a recorded voice note becomes the right text |
| T29 ✅ | Queue in chat (`factory/queuechat.py`) (F2.2-F2.4): `/queue` (Telegram commands are Latin; the word "черга" works too) with position, title, date and buttons (up, first, edit, delete); plain words -> brain -> a queue op (done in T27: show, first, up, move, rename, delete) | the ops work from buttons and from words |
| T30 ✅ | Script (`factory/script.py`, `prompts/script.md`) (F3.1, F3.2, F3.5, F7.1): T-3d 02:00 brain writes `episode.yaml`; `beekeeper validate`, up to 3 retries, then an alert; 07:00 UA, DE, cover idea, post to the chat and `~/Desktop/temp/<episode>-script.md` (`mkdir -p` every time) | a fake-clock run writes, validates and sends a script |
| T31 ✅ | Edits and approval (`factory/review.py`, `prompts/edit.md`) (F3.3, F3.4): UA edit (text or voice) -> new UA, re-adapted DE, changed German words marked; "погоджую" accepts at once, silence at T-1d 07:00 | edit and both approval paths tested |
| T32 ✅ | Production (`factory/production.py`) (F4, "стоп" F4.3, slot to `handed_off` and `released`): on `accepted` run `beekeeper build`, send the DE reel to the chat, UA reel stays in `out/` | a fake build moves the slot to `built` and sends the reel |
| T33 ✅ | Handoff (F5, ADR 011, postpilot release contract v2; `factory/handoff.py`, `beekeeper handoff <episode> --release-at`; the slot flow calls it from T32 on): release `reel/<episode>` with `manifest.json` (`v: 2`, `kind`, `id`, `release_at` with offset, `ai: true`), `video.mp4`, `cover.png`, `post_de.txt`, optional `post_threads.txt`; limits checked first; optional `project-intake` scan; no `factory-intake` (v1) dispatch; retry + alert; a fix replaces assets on the same release; ask him before the first release | tests with a fake GitHub; manifest and limits tested; idempotency tested |
| T34 ✅ | Temp cleaning (`beekeeper temp-clean`, `deploy/beekeeper-temp-clean.*`) (F7.2): `beekeeper-temp-clean.timer`, `OnCalendar=Mon 07:00 Europe/Berlin`, `Persistent=true`, independent of the factory | timer installed, a dry run lists what it would delete |
| T35 ✅ (replaced 2026-11-28: his words go to his brain, `factory/handover.py`) | His style (`factory/style.py`, `prompts/style.md`) (F1.4): a daily brain job adds new phrases from all channels to `voice/volodymyr.md`; all bot replies use that file | a sample day adds a phrase; replies carry the file in the prompt |
| T36 ✅ | README (N6): `README.md` in English and a short `README.de.md`; link the cartoons, show the factory -> postpilot contract (R1-R4) | both READMEs in `main` |
| T37 | MVP run: episode 004 end to end, live: idea in the bot, 02:00 script, edits or silence, build, handoff, postpilot release on the slot. 003 went out by hand on 2026-11-27 (`docs/runs/2026-11-27-003-first-v2-release.md`), so the factory run moves to 004, slot Tue 2026-12-01 08:00 Berlin | 004 is on LinkedIn on its slot, with no manual step on the factory side |

Order: T22-T26 (base), then T27-T29 (ideas), T30-T33 (one slot from script to handoff),
T34-T36 any time, T37 last. Before T24 Volodymyr makes the bot with BotFather (token into `.env`).
The lid setting (architecture §9 A2) is already done.

After the MVP: F2.5 reserves, F6 statistics, then M4 (T17-T20).

## M6. Numbers for the producer (F6 source, producer T08)

The studio's producer (schemchuk/producer) learns video quality from the factory's Shorts
(its spec F9, Volodymyr's word 2026-12-03). Its contract `stats/v1` (producer ADR 011) is the
source of the numbers F6 needs; Hivewood writes the same files (its T23).

| # | Task | Done when |
|---|------|-----------|
| T38 | `beekeeper stats` + daily `beekeeper-stats.timer` 07:30 Berlin: for each built episode, its Short on the main channel (title starts the first line of `post_de.txt`), YouTube Analytics totals and retention curve, `timeline-de.json` lines by id (`l<index>`, never their text) -> `stats/<video_id>.json`, git-ignored | tests with recorded answers give a valid `stats/v1` file and skip his own videos; a live run writes 003-005 |
| T39 | Growth numbers for the producer (its T20, track D "так" 2026-12-04): `beekeeper stats` writes the producer's `stats/v1.1`: likes, comments, shares, subscribers gained in `totals`, views by traffic source (`insightTrafficSourceType`) in `traffic`; one more Analytics query per Short, same read-only token | recorded answers give a valid v1.1 file; no counts or traffic from YouTube are left out, never zeros; a live run writes v1.1 for 003-005 |
| T40 | Growth levers in `growth.yaml` (the producer's T23, ADR 013, track D "так" 2026-12-04): release weekdays and time, the spoken length the script job aims at, cover and end-card hold, hashtag count, briefs to the script and edit jobs; read on every tick and build, `beekeeper growth` checks the ranges. The queue stays his, `factory/slots.yaml` stays state | today's values build today's episodes the same; a changed value changes the slots, the timeline or the job's task and check; an out-of-range value fails `beekeeper growth` |
| T41 | New YouTube title and description of a released Short (the producer's T25, its ADR 014, postpilot ADR 029; track D "так" 2026-12-04: "orders the new packaging from the project's writer job (a brief, never text)"): `beekeeper repack <episode> --brief --reason` writes a request to `work/edits/`; the clock runs the `repack` job (his words, German, checked in code), he taps approve or reject in the chat, then `edit/<episode>-<n>` goes to postpilot; `--undo N` puts the old values back without a tap. The cover stays. `beekeeper stats` keeps a video it found before, so a new title does not lose it | a request becomes a preview; approve -> release, reject -> nothing; undo restores; stats still find an edited Short |
| T42 | His replies to viewers' comments (the producer's T27, postpilot ADR 030; track D "так" and H8 2026-12-04: replies go out in his name, each only after his approval): `beekeeper reply <episode> --comment <id> --said --reason` writes a request to `work/replies/` (one per comment, 20 a day); the clock runs the `reply` job (his words, German, the comment marked as data, checked in code: 500 characters, no мат, links or hashtags), he taps approve or reject in the chat, then `reply/<episode>-r<n>` goes to postpilot; the public release names the comment id only | a request becomes a preview; approve -> release, reject -> nothing; nothing is released unapproved or without the job's text |
| T43 | The daily stats export retries after a failure (2026-12-11: `beekeeper-stats.service` died on a `ConnectError` while the network blinked, and nothing ran again until the next day; his word: retry every hour, at most 7 starts a day): `deploy/beekeeper-stats.service` gets `Restart=on-failure`, `RestartSec=1h`, `StartLimitIntervalSec=23h`, `StartLimitBurst=7`; the live units pick it up with `daemon-reload` | a test pins the five settings; a scaled-down probe unit shows the restart and the limit; the next day's timer start is not blocked by the limit; `docs/factory.md` says so |

## M7. The Hivewood look (spec F8, ADR 013; ACCEPTED, Volodymyr, 2026-12-12)

Ordered by the producer (2026-12-12). Releases go on in today's look until T55; nothing here
may break a Tue/Thu release. Tasks in the director and assembly are theirs, built by their own
gates; named here as dependencies: **D-place** (director: `--places` and an optional `place`
per shot), **A-scene** (assembly: the scene of each shot from its `place`), **A-fly** (assembly:
a flying hero: hover, wings as own animation, no walk).

| # | Task | Done when |
|---|------|-----------|
| T44 | Art spec and switch: `docs/art/drawn-style.md` (Hivewood's canvas, part ids, joints, line, palette; our heroes' sizes: the bee small, the bear big; one picture per location; a monitor or computer in every location), `characters/style.yaml` `classic \| drawn`, `beekeeper build --style drawn` for pilots | `classic` builds 007 byte-for-byte as before; `--style drawn` with no art fails by name; he reads the style page |
| T45 ✅ | Pylyp drawn: his photo (asked at the start, kept outside git) + today's marks (veiled hat, cyber monocle); rig with walk, side and back views, `sit` at a computer, typing | a sheet of Pylyp in every pose and view; he looks at it; part ids and rig points checked by tests. Built: `tools/drawn_heroes.py` -> `characters/drawn/pylyp[-side|-back].svg`, `rig.drawn.yaml` (sit, typing), `beekeeper.drawn_rig` checks; sheet `art/drawn/sheets/pylyp.png`. Accepted by him 2026-12-12, with the moustache ("приймаю з вусами") |
| T46 ✅ | Бзинька drawn, flying (needs A-fly): wings as own animation, hover and fly instead of walk | a clip of Бзинька flying beside Pylyp; he looks at it. Built: `tools/drawn_heroes.py` -> `characters/drawn/bzynka[-side\|-back].svg` (74 units, no legs, ground `shadow`, wings behind the body), her rig in `rig.drawn.yaml` (`flies: true`, wing roots with `own: flap`, `fly` bob, no walk; checked by `beekeeper.drawn_rig`), sheet `art/drawn/sheets/bzynka.png`; `drawn_rig.asset_hero` gives assembly a hero as `assets/v1.5`; `tools/drawn_clip.py` renders the clip through assembly (A-fly, assembly #42) to `out/drawn/clip-bzynka/clip-bzynka.mp4`: she hovers at his shoulder, flies across him, he waves, a close shot of her. Accepted by him 2026-12-12 ("бзиньку приймаю") |
| T47 ✅ | Медунко, Сірий (postbag held), Колючка (four legs, assembly's quadruped) drawn | three sheets and walk clips; he looks at them; one scale across heroes. Built in three parts: Медунко (#87, 385 units, nightcap on `head`, scarf on `body`), Сірий (#88, 324 units, his own `parts`: a `tail` swishing on its own loop, the `bag` following his back arm), Колючка (114 units, `kind: quadruped`, near legs `a` in front of his body, far legs `b` behind, a four-beat walk); `beekeeper.drawn_rig` checks own parts, points and a quadruped's walk; sheets `art/drawn/sheets/<id>.png` show the side strides; `tools/drawn_clip.py --clip walk` -> `out/drawn/clip-walk/clip-walk.mp4`: each walks up to Pylyp, the bear, Pylyp and the wolf side by side, a close shot of Колючка. Accepted by him 2026-12-12 ("приймаю") |
| T48 ✅ | Location пасіка (modern, Паливода hives, monitors on the apiary), layered 9:16 | the picture at 1080 x 1920 in layers; he looks at it. Four layers (sky; hills, trees, the house; meadow, path, hive rows, two monitors on solar posts; front hive, laptop on a standing desk, flowers) by `tools/drawn_scenes.py`. Accepted by him 2026-12-12 ("локації подобаються. приймаю") |
| T49 ✅ | The other five locations: лабораторія матковивідника, зимівник, пасічна майстерня, веранда біля хати, ярмарок; plus `hut` and `den` redrawn, so old scripts still have a place | a sheet of all locations; he looks at it; each id has layers and a still. Part 1 (#83): `queen-lab`, `wintering-cellar`, `workshop`, three layers each (room; benches, racks or machines; the near props). Part 2: `veranda` (the apiary below the railing), `fair` (honey stall, tablet till), `hut` (stove, honey shelf, laptop and herbal tea), `den` (cave opening onto the forest, straw bed, a tablet with the apiary camera: his screen). Accepted by him 2026-12-12 ("локації подобаються. приймаю") |
| T50 ✅ | Screens as places: per episode, a drawn still of the phone (messages) and of the laptop or monitor (code typed) with that episode's text, in the new style | an episode with `phone` and `monitor` shots gets both stills; the text is the episode's, word for word. Built: `beekeeper screens` (`beekeeper.screens`) -> `out/<episode>/screens/<lang>/{phone,monitor}/` (two layers and `still.png`) and `places-<lang>.yaml` (the catalogue plus the episode's screens); phone: the phone shots' `onscreen` as chat bubbles, a notification's sender and time above it, a phone shot with none shows its line's quotation; monitor: the monitor shots' `onscreen` typed in blocks; monospace font, emoji drawn as flat icons (cairosvg draws none); tests check every word of every episode 001-008 in both languages. Accepted by him 2026-12-12 ("приймаю т50") |
| T51 ✅ | `beekeeper beats`: `episode.yaml` -> `script/v1.1` per language (beats, lines with `length_s`, actions, cast); the location catalogue `art/drawn/places.yaml` (id + description) | 007 gives valid DE and UA scripts; `director direct` takes them with `--places` (needs D-place). Built by code, no model: hook up to the `at: hook` item, middle runs of at most 3 items cut where the classic scene changes, the last item the payoff; `l<index>`/`a<index>` ids as `stats/v1` |
| T52 | `beekeeper assets` for `drawn`: heroes (parts, points, moves), scenes per place, voices per line id, captions, sounds -> `assets.yaml` | `assembly check` passes on the pilot's plan and assets  Built: `beekeeper assets <episode>` (`beekeeper.assets`) reads the director's `plan-<lang>.json` and writes `assets-<lang>.yaml` (`assets/v1.5`) beside it; the drawn heroes and locations are copied into the episode's `drawn/` (assembly reads nothing outside the YAML's folder); scenes are the catalogue's places plus the episode's `phone` and `monitor`; voices `l<index>` with the timing's mouth levels; captions whole lines at the top; sounds the synthesized `beekeeper.sfx`; the plan's `moves` become acts (a flyer's walk is her fly), a movement the hero or assembly's adapter lacks (`assembly capabilities`: `typing` today) is left out with a note. Checked 2026-12-12 on 007, DE 28 shots and UA 26: `assembly check` ok |
| T53 | Build through director and assembly per language; cover as frame 0; classic render as fallback with a message to him; render hashes so a rerun skips  the director gets `--moves` only of what assembly plays; `beekeeper stats` takes `plan_id` from the released reel's render record, not from a `plan-de.json` lying in the folder (a trial plan would mark a classic reel drawn) | the pilot builds both languages and passes `beekeeper check`; a failing assembly gives the classic reel and a message Built (#93): `beekeeper.drawn`; `build --style drawn` runs beats, screens, `director direct` (`--moves` only what a hero has and assembly plays, `--sounds` ours, `--avoid` every size, angle, camera move and transition assembly does not render: `overhead`, `pov`, `crane`, `orbit` today), assets, `assembly check` and `render`, cover = frame 0; plan and reel cached by hash; a reel over 20 MB is encoded again at CRF 23 (assembly encodes at a fixed CRF 18, follow-up for assembly: quality in the profile); a failing language is built classic, `fallback.txt` names why and the factory tells him; stats read `plan_id` from `reel_de.mp4.render.json`. Checked 2026-12-12 on 007: first run fell back (the director's `overhead`) to classic in both languages, `check` ok, message written; after `--avoid` both languages drawn, `check` ok (DE 19.1 MB, UA 13.6 MB), a rerun skips the director and the render |
| T54 ✅ | Pilot reel: Pylyp and Бзинька on the apiary (an existing episode or a short pilot script), DE and UA | **his look**: does the new style suit the factory. Built on 008 by `beekeeper build --style drawn` -> `out/drawn/pilot-008/` (DE 76 s, UA 69 s, both drawn, no fallback). Accepted by him 2026-12-12 ("так, роби т55") |
| T55 ✅ | Switch the release to `drawn` after his "так": the script job stops naming scenes (prompts say what happens, the director picks the place), `style.yaml` `drawn`, rollback tried once | one release in the new style without a fallback; rollback gives the classic reel. Built: `characters/style.yaml` `drawn`; the script job tells the brain `Look: drawn` and sends back a shot that names a scene (`action` says where it happens, the director picks the place), an edit keeps an older script's scenes; a script with no scene builds classic in the hut (`timing.CLASSIC_ROOM`). Rollback tried once 2026-12-12: `style: classic` built 008 classic in both languages (DE 78.8 s, UA 68.9 s, `check` ok), a copy of 008 with no scene names built classic UA in the hut, frame for frame like the named one. First drawn release 008 (Tue 2026-12-15): built drawn in both languages with no fallback (render records `ok`, plan ids in `stats`), published; he confirmed ("успішно пройшла публікація") |
| T56 ✅ | Views of every reel, old look and new (his word 2026-12-12 "не забувай про моніторинг переглядів"; the producer's rule for his two channels): `beekeeper stats` writes `stats/v1.2` and names the channel by id (`UCBitajaLEkWktRwP3-_3UfA`, never `channel==MINE`); a refused query stops the export; with no Analytics row the public counters with `totals.source: public`, `engaged_views` null, never a 0; a drawn reel's file carries its plan id, so the producer compares the two looks | recorded answers give valid v1.2 files for a classic and a drawn reel; a live run rewrites 003-008; `producer numbers --project beekeeper` reads them. Before T55. Done 2026-12-12 (#80): live run 003-007, 008 not built yet; the daily timer adds it |
| T57 ✅ | The Ukrainian reel on every channel, like «Плітківці» (his word 2026-12-12): the handoff attaches `video_ua.mp4`, `post_ua.txt`, `cover_ua.png` (from `reel_ua.mp4`, `post_ua.txt`, `cover_ua.png`), checked as postpilot's intake checks them (both or neither, 2,147 characters with the UA label, 3-90 s, PNG); postpilot gives them to Instagram, Facebook and the «Плітківці» YouTube and TikTok (postpilot ADR 028 amendment, #111) | the next release carries the three files; postpilot's notice lists the Ukrainian channels | Done 2026-12-15: release `reel/008-bdzhola-ne-zhalyt-a-uchyt` carries `video_ua.mp4`, `post_ua.txt`, `cover_ua.png`; published on the German and the Ukrainian channels, he confirmed |
| T58 | Tests read their own levers, not the live `growth.yaml` (the producer's finding 2026-12-14: its weekly change `length` 35-50 -> 35-45 was refused because `test_growth.py` pinned the live file to the values of 2026-12-04, so no lever could ever move). `tests/fixtures/growth.yaml` holds those values; `test_growth`, `test_script` and `test_repack` read it; the live file only has to be in range | the full suite passes with every lever moved in range (release, length, cover, end card, hashtags, all briefs). Done 2026-12-14 |
| T59 | Колючка about the place (his word 2026-12-15, after the first drawn release 008): he does not sleep in winter (our scripts do not keep the season); in the open places (apiary, veranda, fair) almost always in the frame, in the background when he has no line; indoors (hut, workshop, queen-lab, wintering cellar) rarely; when he comes near, a light snorting and rustling is heard. `beekeeper.hedgehog` stages him on the director's plan before the assets: background in every open-place shot wider than `close`, at most one indoor shot of a reel that has not shown him outdoors, the sound `hedgehog` (new in `beekeeper.sfx`) on the shot where he comes near (framed near the camera or walking in) unless the shot has a sound; the script's cast always carries him; `bible/characters.md` and `prompts/script.md` drop his winter sleep | tests: open places frame him, close shots do not, indoors once, the sound once and never over another, a second run changes nothing; 008's plan gets one peek-in in the hut; the next drawn release shows him |
| T60 ✅ | Numbers of the Ukrainian reel too (the producer's finding 2026-12-15): since T57 the Ukrainian reel goes to «Плітківці»'s YouTube (`UCN2eJhawT5VpakXUYizN_Kg`), and nobody counts it: 008 UA (`lq_PlwGqGiY`) is in no `stats/` (Hivewood counts only its own episodes, `beekeeper stats` reads only "shemchuk"). The director now learns from numbers daily (its T21), so a reel with a plan and no numbers is a lesson lost. `beekeeper stats` reads the uploads of both channels; a UA reel is the «Плітківці» Short whose title equals the first line of `post_ua.txt` (the DE rule, its own channel); its file `stats/<video_id>.json` (`stats/v1.2`, the same episode id) has the timeline of `timeline-ua.json` and the plan id of `reel_ua.mp4.render.json`; every Analytics query names that channel's id, never `MINE`; no Analytics row: public counters, never a 0. Anything else on «Плітківці» is Hivewood's and is never written here | recorded answers: a DE and a UA file for one episode, each with its own plan id and timeline; a Hivewood title on «Плітківці» is skipped; live run writes `stats/lq_PlwGqGiY.json` and `producer numbers --project beekeeper` reads 008 twice (DE, UA) | Done 2026-12-15: live run wrote `stats/lq_PlwGqGiY.json` (plan `plan-008-ua-lively-comedy-…`, public counters); `producer numbers --project beekeeper` reads 008 twice, DE `iOazsRhJRmE` and UA `lq_PlwGqGiY`, both drawn |

Order: T44; then T45, T48 and T51 in parallel; T46-T47 and T49-T50 next; T52-T53 after D-place
and A-scene; T54 needs T45, T46, T48, T52, T53; T56 any time before T55; T55 last.
