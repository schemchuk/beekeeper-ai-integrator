# Running the factory bot

The factory is one process, `beekeeper factory`, run as a systemd **user** service
(ADR 006, `docs/architecture.md` §5). Secrets come from `.env` in the repo folder
(`FACTORY_BOT_TOKEN`, `FACTORY_CHAT_ID`; never in git).

## Install (once)

```zsh
cd ~/VS_Code_projects/beekeeper-ai-integrator
uv pip install -e ".[dev,tts]"        # .venv/bin/beekeeper and the voices (torch, HolosTTS, Chatterbox)
# never `uv sync`: it drops what pyproject.toml does not list; re-run this line instead
mkdir -p ~/.config/systemd/user
ln -sf "$PWD/deploy/beekeeper-factory.service" ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now beekeeper-factory
loginctl enable-linger "$USER"        # runs without an open session, starts at boot
```

The weekly temp clean (F7.2) is a separate timer, independent of the bot:

```zsh
ln -sf "$PWD/deploy/beekeeper-temp-clean.service" "$PWD/deploy/beekeeper-temp-clean.timer" \
  ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now beekeeper-temp-clean.timer
```

It empties `~/Desktop/temp/` every Monday 07:00 Berlin; `Persistent=true` makes it run at
the next start if the laptop was off. `beekeeper temp-clean --dry-run` lists what would go;
`systemctl --user list-timers beekeeper-temp-clean` shows the next run.

The daily numbers for the producer (T38) are a third timer, also independent of the bot:

```zsh
ln -sf "$PWD/deploy/beekeeper-stats.service" "$PWD/deploy/beekeeper-stats.timer" \
  ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now beekeeper-stats.timer
```

Every day 07:30 Berlin `beekeeper stats` writes `stats/<video_id>.json` (contract `stats/v1.2`
of [the producer](https://github.com/schemchuk/producer), ignored by git) for each built
episode whose Short is on the main channel "shemchuk": the Short's title must start the
first line of `out/<episode>/post_de.txt`, so his own videos stay out. It reads
`YOUTUBE_ANALYTICS_*` (read-only consent, producer H3) and `YOUTUBE_API_KEY` from `.env`.
Every Analytics query names the channel by id, never `channel==MINE` (his two channels share
one Google account); a refused query (HTTP 401/403) stops the export. A Short with no
Analytics row yet gets the public counters (`totals.source: public`, `engaged_views` null). A
drawn reel's file carries the id of the director's plan it was rendered from, read from
assembly's render record `out/<episode>/reel_de.mp4.render.json` (T56, T53); a classic render
removes that record. The Ukrainian reel counts too (T60): its Short on «Плітківці»
(`UCN2eJhawT5VpakXUYizN_Kg`) is found by the first line of `post_ua.txt` and gets its own file
with the same episode id, the timeline of `timeline-ua.json` and the plan id of
`reel_ua.mp4.render.json`; its queries name «Плітківці»'s id. Every other video there is
Hivewood's and is never written. A drawn build that had to fall back to the classic look for a language
writes `out/<episode>/fallback.txt`, and the factory tells him in the chat before the reel.

Before each start the unit waits up to 10 minutes for DNS (`ExecStartPre`, `getent hosts
www.googleapis.com`): a user unit cannot order itself after the system's `network-online.target`,
so the wait lives in the unit. If the wait runs out, the start fails and the retry below applies.

If a run fails (the network blinked, `ConnectError`), systemd starts it again an hour later:
`Restart=on-failure`, `RestartSec=1h`, at most 7 starts in 23 hours (the timer's start and 6
retries, 07:30 .. 13:30 Berlin; T43). After the 7th failure the unit stays failed and the
next day's timer starts it again. A unit changed in the repo is live after
`systemctl --user daemon-reload`.

## Everyday

```zsh
systemctl --user status beekeeper-factory      # running?
journalctl --user -u beekeeper-factory -f      # its log
systemctl --user restart beekeeper-factory     # after a code change
systemctl --user disable --now beekeeper-factory   # switch it off
```

`Restart=always`: if the process dies, systemd starts it again after 10 seconds.

## What it does now

- `/start` -> a greeting.
- Any text -> handed to his brain (`factory/handover.py`, below) and saved verbatim to
  `work/factory/inbox/` (local, never committed) first ("Записав, розбираю."), then the
  intake brain job (T27, `prompts/intake.md`) decides: story, command, both, or unsure.
  - story: the factory writes it word for word to `bible/stories/<date>-telegram-<id>.md`
    (local, gitignored: his verbatim words stay on this machine and in his brain),
    the brain adds the seed to `bible/ideas.md` (and new facts to the calendar or
    characters), the idea goes to the end of `factory/queue.yaml`; the reply says its
    place and release date;
  - command: show the queue, put an idea first, up, to a place, rename, delete;
  - unsure: one short question with 2-4 answers as buttons (T63); a tap or his next
    message is read together with the first. A vague brain question (no "?", not 2-4
    answers) is replaced by the default one ("Побрехенька, в чергу" / "Команда для черги").
  Then the inbox file is removed and the factory commits `content: ...` (only `bible/` and
  `factory/`) and pushes. If sorting fails, the message stays in `work/factory/inbox/` for
  the next Claude session.
- Voice notes (T28, ADR 010) -> "Слухаю..." at once; the worker downloads the note to
  `work/factory/voice/` (local, never committed), local whisper (`medium`, `uk`, CPU)
  transcribes it, the bot shows "Почув так: ..." and then handles the text like a typed
  one (inbox, intake). A caption goes with the text. If whisper fails or hears nothing,
  the audio stays in `work/factory/voice/` and he gets a plain alert. `FACTORY_WHISPER_MODEL`
  in the unit environment switches the model (e.g. `large-v3`).
- `/queue` (in the bot's command menu) or "черга" / "покажи чергу" (T29) -> the queue at
  once, no brain: position, title, release date, and per idea the buttons ⬆ (up), ⏫
  (first), ✏ (new title) and 🗑 (delete, asks once more). A press redraws the same message.
  After ✏ the bot asks "Як назвати …?" with "Лишити як є" and "🗑 Викинути з черги"; his
  next message, typed or spoken, is the new title (not an idea); "відміна" keeps the old one; the pending edit lives in `work/factory/edit.yaml`. Every change is
  committed (`content: queue: ...`). A queue shown after a worded request gets the buttons
  too.
- The clock ticks every 15 minutes and right after a wake-up and runs the deadline jobs.
- Script (T30, `factory/script.py`, `prompts/script.md`): at T-3d 02:00 (or the first
  tick after it, while the slot is open) the head of the queue gets its release slot and
  the brain writes `episode.yaml`. The brain answers the YAML as text; the factory writes
  `episodes/<nnn>-<slug>/episode.yaml` (the task names the look, `Look: drawn`), runs the `beekeeper validate` checks plus its own
  (id, slug, release, known sfx; the look of `characters/style.yaml`: in `drawn` no shot names
  a scene, the director picks the place and `action` says where it happens; in `classic` only
  the drawn scenes `hut`/`den`) and gives a failing script back
  with its problems, up to 3 tries. A failed round is an alert; the next tick tries again,
  at most 3 rounds per slot (`work/factory/script-rounds.yaml`), then the idea stays in
  the queue and a Claude session is needed. A passing script binds the idea to the slot
  (`scripted`) and is committed with `episodes/`. At T-3d 07:00 (or the first tick after)
  the bot sends UA, DE, cover idea and the DE post, writes the same to
  `~/Desktop/temp/<episode>-script.md` (`mkdir -p` every time) and the slot is `sent`.
- Edits and approval (T31, `factory/review.py`, `prompts/edit.md`): while a script is
  `sent`, a "Reply" to the script message (typed or spoken) is an edit of it; any other
  message goes to the intake, whose brain may call it `edit` or `approve` (a new tale stays
  a story). An edit: the brain rewrites `episode.yaml` (UA as he says, DE re-adapted), the
  factory runs the night-script checks (up to 3 tries; a failure keeps the old script and
  says so), sends the new script with the changed German words marked `*like this*`,
  updates `~/Desktop/temp/<episode>-script.md` and commits; the slot stays `sent` and the
  new message is the one to reply to. A bare "погоджую" (also "згоден", "приймаю",
  `/approve`) accepts at once, no brain; silence: the clock accepts at T-1d 07:00 and says
  so in one line. Both commit `script accepted (...)` and the slot is `accepted`.
- Production (T32, `factory/production.py`): on the first tick after `accepted` the worker
  runs `beekeeper build episodes/<episode>` in a child process (both languages, up to
  90 min), sends the DE reel to the chat for a look (the UA reel stays in `out/`) and the
  slot is `built`; then the handoff (T33) creates `reel/<episode>` with `release_at` = the
  slot and the slot is `handed_off`; after the release time it is `released`. A failed
  build or handoff is an alert and is tried again on the next tick, 3 rounds per step
  (`work/factory/production-rounds.yaml`). While the build runs, other messages wait in
  the worker's line.
- "Стоп" (also `stop`, `/stop`, "зупини"; typed or spoken, no brain) before the release
  stops the next slot on its way out (`sent` to `handed_off`): an existing release is
  deleted with its tag, the slot is `stopped`, the idea goes back to the head of the queue.
- His words go to his brain (replaces T35's `style` job and `voice/volodymyr.md`): every
  text and transcribed voice note becomes one JSON file in the brain's inbox,
  `~/.local/share/brain/work/inbox/` (`BRAIN_INBOX` overrides it). The brain bot finds his
  words there, saves them and confirms "записав: …" in its own chat. If the brain is down,
  the files wait; the factory goes on. Nothing of his speech is committed here.
- The intake, script and edit jobs get his own words read from the brain's entries at run
  time (`factory/speech.py`, `BRAIN_DATA` overrides `~/.local/share/brain`).
- Flavoured lines (brain T17, ADR 012, `factory/flavour.py`): the script and edit jobs
  also get the brain's folk library (`folk/` of the data clone: free items with ids, мат
  left out, `rights: quoted` items as manner samples without ids). Each flavoured spoken
  line carries `flavour: his` or `flavour: "folk:<id>"`; after every script and edit the
  factory checks the shares (`factory/flavour.yaml`: Pylyp 60% his / 40% library, other
  heroes 30/70, ±1 line), at most 2 `edge` lines, no мат (by mark and by text), no quoted
  item verbatim, and for a new script both marks present. A broken rule goes back to the
  brain like any other problem. By hand: `uv run beekeeper flavour episodes/<episode>`.
- The Telegram offset is kept in `work/factory/offset` (local), so a restart does not
  answer old messages again.
- Asking him (T63, his word 2026-12-17, `factory/ask.py`): every message that waits for his
  action is a question: context lines, the last line the question ending with "?", and 2-4
  different answers as buttons (one a row, up to 40 characters), each one the factory acts
  on. `Telegram.ask` refuses a vague question before anything is sent. The questions and
  their buttons (`factory/answers.py`, data `s:<act>:<release YYYYMMDDHHMM>`):
  - the script for approval and "правку не вніс": ✅ Погоджую / 🛑 Стоп, не випускати
    (a "Reply" with an edit stays his own answer);
  - the built reel: ✅ Випускай / 🛑 Стоп, не випускати (stops that slot);
  - a script, build or handoff that gave up after 3 rounds: 🔁 Спробуй ще раз (forgets the
    rounds of that slot and step, the next tick tries again) / 🛑 Стоп (build, handoff) /
    ⏸ Чекай сеансу з Claude;
  - Claude logged out: ✅ Зробив /login (a tiny `hello` job checks it; still out, he is
    asked again) / ⏸ Пізніше;
  - the intake's question (above), the queue's ✏ and 🗑, the producer's title edit and
    comment reply (✅ / ↩️).
  An answered question loses its buttons; a button whose slot has moved on says "Ця кнопка
  вже не активна." and changes nothing.

## The factory commits to `main`

The service runs from this folder and commits content to `main` by itself (A3). It commits
only while the folder is on `main`: on another branch its changes wait in the working tree
and go in with the next sync. So code work happens in a separate worktree, and this folder
stays on `main`:

```zsh
git worktree add ../bk-<task> -b feat/<task>    # work there, PR, merge
git worktree remove ../bk-<task>
git pull && systemctl --user restart beekeeper-factory   # here, after the merge
```

A rejected push is rebased on `origin/main` once and pushed again; whatever is still not
pushed goes with the clock's next tick.
