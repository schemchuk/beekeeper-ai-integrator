# 012. Flavoured lines: his words and the folk library

Status: ACCEPTED (Volodymyr, 2026-11-29, rules settled for brain task T17).

## Context

Heroes' lines were written from his own words only (`factory/speech.py`). His brain now also
holds a folk library (`folk/` in the data clone: sayings, jokes, folk words, each with a
source, `rights` public-domain/quoted and `rude` none/edge/mat). He wants the heroes to speak
like a дід, a баба, a кум, with his words first and the library second, and the shares kept,
not left to the model's mood.

## Decision

1. **Mark.** A flavoured spoken line (a saying, a turn, a joke, лайка) carries
   `flavour: his` or `flavour: "folk:<id>"`, one source per line. Plain lines carry nothing.
   `beekeeper validate` checks only the form of the mark.
2. **Prompt.** The script and edit jobs get the folk library with the prompt, like his words
   (the jobs run with `--strict-mcp-config`, no MCP): free items with ids; мат never; `quoted`
   items only as samples of manner, without ids.
3. **Check.** After every script and edit `factory/flavour.py` checks: shares on flavoured
   lines (`factory/flavour.yaml`: Pylyp 60% his / 40% library, other heroes 30/70, a share may
   miss by `slack` = 1 line, since a script has a handful of flavoured lines); at most
   `edge_max` = 2 `edge` lines; no `mat` item and no obscene root in any Ukrainian text (the
   brain's swear guard pattern; folk words on the edge of a foul pass); no `quoted` item
   marked or verbatim (short items whole, longer ones by any 6 words in a row); unknown ids.
   A new script also needs both marks. Broken rules go back to the brain as problems, like
   any other check (3 tries per round).
4. **Edits** keep the rules but do not need both marks: lines he dictates may stay plain.

## Consequences

- Older episodes (001-004) have no marks and still pass; they are not rewritten.
- The numbers are reviewed with him after three episodes, in `factory/flavour.yaml` only.
- The prompt grows by the library (about 70 KB of text); fine for a nightly job.
- Without the brain on the machine a `folk:` mark is a problem, so scripts fall back to his
  words, and a new script cannot pass until the brain is back.
