# Status

Handoff only; task history lives in `docs/roadmap.md`, git and PRs.

Active agent: none.

## Now (2026-12-15)

- Live checkout: `main`. Active agent: none (the producer works on T59 in its own worktree).
- 008 is the first drawn release: built drawn in DE and UA with no fallback, published on the
  German and the Ukrainian channels (he confirmed 2026-12-15). T55 and T57 closed.
- `beekeeper stats` run 09:48: 008 (`iOazsRhJRmE`) has its plan id, the producer counts it
  `drawn`; public counters until Analytics answers.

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
