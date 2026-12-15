# Known Limitations

TokenGoblin is designed to be useful *and* honest. This page lists what it
cannot do, so you can decide how much to trust each result.

## Token estimates

- **Not a tokenizer.** Claude's tokenizer is not published. The estimator
  approximates BPE-style piece counts and applies per-content calibration
  factors (prose, code, mixed, CJK). It always reports a range.
- **Uncalibrated against the live API in this release.** The factors come
  from commonly reported tokenizer differences, not from measurements made by
  this project. Treat absolute numbers as rough; relative comparisons between
  two versions of the same text are more reliable.
- **Model generations differ.** Newer Claude tokenizers (Opus 4.7 and later)
  can produce noticeably more tokens for the same text than older ones. The
  estimator does not model specific versions; use `--measure --model <id>`.
- **Measured mode needs credentials.** `--measure` requires the `anthropic`
  package and API credentials. Measured counts include message-wrapper
  overhead.
- **Images, PDFs, tool definitions and system-prompt overhead** are not
  estimated. Only text you pass in is counted.

## Hoard Guard (safety verification)

- **Lexical, not semantic.** It checks words, values and negation, not
  meaning. It can:
  - miss a rule that was rewritten with entirely different words;
  - miss subtle meaning changes ("should" → "may");
  - raise false alarms when a rule is legitimately rephrased with synonyms or
    split across several sentences.
- **Single-digit numbers** are only protected inside rule sentences, to avoid
  noise from list numbering.
- **Tone, persona and style** changes are not checked.
- **English-first.** Constraint, negation and security keyword lists are
  English. Atom checks (numbers, paths, URLs, identifiers) work for any
  language.

A PASS means "no protected item was detected as lost", not "guaranteed
equivalent". The skill instructs Claude to re-read every result.

## Context Cleaner and Duplicate Detector

- Filler patterns are a curated English list; some "filler" can carry
  intended emphasis, which is why many patterns are marked REVIEW.
- Near-duplicate detection uses word overlap; paraphrases with different
  vocabulary are not detected.
- Conflict detection looks for differing numbers, negation and a short list
  of opposite terms. Logical conflicts expressed differently are missed.
- `--apply` only performs mechanical fixes. Log-spam collapsing is lossy by
  design (it keeps the first and last line and a count); do not use it on
  logs where every line matters.

## Treasure Map (code context)

- Ranking is keyword-based (paths, symbols, content, import neighbors), not
  semantic search or a call graph.
- Import resolution covers common Python and JavaScript/TypeScript patterns
  plus C includes; other languages get no dependency boost.
- Outlines use per-language regular expressions, not parsers.
- `.gitignore`/`.goblinignore`/`.claudeignore` support is simplified: no
  negation (`!`) patterns, no nested ignore files.

## Summaries

- The ledger finds constraints, decisions, open items and errors by
  keywords; implicit decisions ("ok, let's do that") may be missed.
- The ledger check verifies that listed items survive; it cannot judge
  whether the summary is otherwise accurate or complete.

## Skill behavior

- The rewriting itself is performed by Claude following the playbook, so
  quality depends on the model and the conversation.
- The evaluation prompts in `evals/evals.json` require a model and are not
  run in CI. The deterministic scripts are fully tested.
