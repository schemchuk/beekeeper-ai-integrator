# Status

Handoff only; task history lives in `docs/roadmap.md`, git and PRs.

Active agent: none.

## Now (2026-12-12 21:02)

- Live checkout: `main` at c05b815 (T55, #95). No open task branches; T50 merged as #90.
- Brain pin d27a319 (brain T20, #91): `.venv` synced to `uv.lock`
  (`uv sync --locked --inexact --extra tts --extra dev`), `brain/free.py` present and
  imports. FreeLLMAPI takes over when Claude is down.
- `beekeeper-factory` restarted 21:02 on that venv, active, first job tick clean.

## Next

- T55: first drawn release, 008, Tue 2026-12-15 08:00; watch it builds without fallback.
- T57: that release carries the Ukrainian reel; postpilot's notice should list UA channels.

## Reminders

- `uv sync` needs the private brain over SSH:
  `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=url.git@github.com:schemchuk/brain.insteadOf GIT_CONFIG_VALUE_0=https://github.com/schemchuk/brain`.
- Use `--inexact`: the venv holds cairosvg's deps (tinycss2) outside the lock; a plain sync
  removes them.
- After a sync that touches the factory's code, `systemctl --user restart beekeeper-factory`.
