# CLI Reference

Entry point: `python3 scripts/goblin.py <command> [options]`. Every module
can also run on its own (`python3 scripts/tg_guard.py ...`). Python 3.8+,
standard library only. Every command supports `--help` and `--json`.
Use `-` as a file name to read stdin.

## estimate
```
goblin.py estimate [FILES...] [--text TEXT] [--measure] [--model ID] [--json]
```
Prints an ESTIMATE with a range per input. `--measure` adds a MEASURED count
via the Anthropic count_tokens API when the `anthropic` package and
credentials are available (default model `claude-opus-5-5`).

## clean
```
goblin.py clean FILE [--apply] [--out PATH] [--json]
```
Finds filler, duplicates, conflicts, log spam, encoded blobs, minified lines,
ANSI codes and whitespace noise. `--apply` writes a cleaned copy using only
safe mechanical fixes (to stdout, or `--out`).

## dupes
```
goblin.py dupes FILE [--threshold 0.75] [--json]
```
Exact duplicates, near duplicates, repeated paragraphs, and CONFLICTS
(near-identical instructions with different numbers, negation or opposite
terms).

## guard
```
goblin.py guard ORIGINAL OPTIMIZED [--allow TEXT ...] [--strict] [--limit N] [--json]
```
Verdict PASS / REVIEW / FAIL. Exit code 1 on FAIL (and on REVIEW with
`--strict`), 0 otherwise. `--allow` accepts removals the user approved.

## report
```
goblin.py report ORIGINAL OPTIMIZED [--calls N] [--price-per-mtok P] [--measure] [--model ID] [--json]
```
Savings receipt: before/after estimates with ranges, saved tokens and
percent, optional projection over N calls and money at YOUR price, guard
verdict, change summary. Exit code 1 if the guard verdict is FAIL.

## ledger
```
goblin.py ledger SOURCE [--check SUMMARY] [--limit N] [--json]
```
Extracts constraints, decisions, open items, errors and exact values.
`--check` verifies a summary against them (exit 1 on FAIL).

## codemap
```
goblin.py codemap ROOT --task TEXT [--budget 20000] [--include-tests] [--emit] [--json]
```
Ranks files for the task and packs FULL / OUTLINE / MENTION within the
budget. `--emit` prints a paste-ready Markdown bundle.

## Exit codes
- 0: success (guard PASS/REVIEW)
- 1: guard/ledger FAIL (or REVIEW with `--strict`)
- 2: usage error
