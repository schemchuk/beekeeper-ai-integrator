# Status

Handoff only; task history lives in `docs/roadmap.md`, git and PRs.

Active agent: none.

## Now (2026-12-17): retired

- **The factory is retired (his word 2026-12-17: "реанімовувати фабрику я вважаю невартим";
  producer ADR 015).** `beekeeper-factory.service` is stopped and disabled; no release is
  pending (last tag `reel/008`). Do not start it or tag a release without his word. The
  shemchuk channel is now the producer's own project. `beekeeper-stats.timer` keeps counting
  the published reels. The postpilot project `beekeeper` stays enabled for now only because
  nothing new is tagged; the producer turns it off when it rewires the channel.

## Before (2026-12-15)

- Live checkout: `main`. Active agent: none (the producer works on T59 in its own worktree).
- 008 is the first drawn release: built drawn in DE and UA with no fallback, published on the
  German and the Ukrainian channels (he confirmed 2026-12-15). T55 and T57 closed.
- `beekeeper stats` counts both reels of an episode (T60): DE on "shemchuk", UA on
  «Плітківці». Run 2026-12-15: 008 DE (`iOazsRhJRmE`) and UA (`lq_PlwGqGiY`), each with its
  own plan id; the producer reads 008 twice, both `drawn`; public counters until Analytics
  answers. 003-007 UA are not on «Плітківці» (skipped, named `(ua)`).

- T63 merged (#103), the factory restarted 2026-12-17: every message that waits for him
  is a question with 2-4 answer buttons (`factory/ask.py`); a vague one is refused unsent.
  First live look: the next script for approval (009) comes with ✅ Погоджую / 🛑 Стоп.

## Next

- T59 (Колючка about the place, his word 2026-12-15): the next drawn release (009) shows him
  in the background of the open places, rarely indoors, with his snort when he comes near.
- After a merge that touches the code: `systemctl --user restart beekeeper-factory`.

## Reminders

- `uv sync` needs the private brain over SSH:
  `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=url.git@github.com:schemchuk/brain.insteadOf GIT_CONFIG_VALUE_0=https://github.com/schemchuk/brain`.
- Use `--inexact`: the venv holds cairosvg's deps (tinycss2) outside the lock; a plain sync
  removes them.
- After a sync that touches the factory's code, `systemctl --user restart beekeeper-factory`.
