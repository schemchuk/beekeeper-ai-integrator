# Beekeeper AI Integrator

Uses Volodymyr's brain: his rules for coding agents (language, gates, git, safety, his words)
come into every Claude Code session from the brain plugin. Agents without the plugin (Codex)
read `~/.local/share/brain/rules/*.md` at session start. This file holds project facts only;
where it says more than the brain, this file wins here.

- Start by reading BRIEF.md: goal, agreed decisions, TTS and video notes, output requirements.
- Prefer Python for the pipeline.
- Project memory lives in the repo: `bible/` (characters, gags, episode log). His own words
  (phrases, sayings, how he speaks) live in his private brain, never in this public repo:
  save them with the brain plugin (skill `brain:save-words`). The factory bot hands his
  Telegram messages to the brain by itself (`factory/handover.py`).
- Stories he drops in chat: his words go to the brain, the world goes to `bible/` as
  `bible/README.md` describes (verbatim story file, calendar, characters, ideas).
  Episodes follow the beekeeper's calendar (`bible/apiary-calendar.md`).
- Asking him (his word 2026-12-17, T63): every bot message that needs his action is one
  question (last line ends with "?") with 2-4 answers as buttons the factory acts on
  (`factory/ask.py`, `Telegram.ask`); a vague question is refused unsent.
