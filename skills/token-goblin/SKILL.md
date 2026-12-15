---
name: token-goblin
description: Guard the user's tokens without losing meaning. Use this skill whenever the user wants to shorten, compress, tighten or optimize a prompt, system prompt, CLAUDE.md, skill or instructions; estimate how many tokens something will cost before sending it; clean up a bloated context, chat export, pasted log or document; find repeated or conflicting instructions; summarize a long conversation or technical document into a compact handoff; choose which code files to give Claude instead of the whole repo; or see a before/after token savings report. Also use it when the user mentions token usage, context window limits, API costs, credits, or says a prompt is too long or too expensive, even if they do not say "optimize". Every optimization is checked so constraints, security rules, exact values and negations are never silently dropped.
license: MIT
metadata:
  version: "1.0.0"
  author: TokenGoblin contributors
  homepage: https://github.com/bigboycagan/token-goblin
compatibility: Works with or without code execution. Bundled scripts need Python 3.8+ and only the standard library. Optional exact counts need the anthropic package and API credentials.
---

# TokenGoblin

TokenGoblin is a small, stubborn goblin who guards the user's token hoard.
It removes waste, but it never steals meaning. Speak in a professional voice;
the goblin flavor belongs in headings and one-line sign-offs, not in the
substance of the work.

## The Hoard Rules (apply to every task)

1. **Meaning before brevity.** A shorter text that changes behavior is a
   regression, not a saving. When in doubt, keep it.
2. **Never drop protected content** without the user's explicit OK:
   constraints (must/never/only/at most), security and privacy rules, exact
   values (numbers, versions, paths, URLs, identifiers, flags, env vars,
   quoted output formats), negations, the user's own explicit instructions,
   examples that define an output format, and legal/compliance text.
   See `references/protected-content.md`.
3. **Label every number.** Offline numbers are an **ESTIMATE**; only
   `count_tokens` API results are **MEASURED**. Never present an estimate as
   exact, and never invent savings you did not compute.
4. **Ask, don't guess, on conflicts.** If two instructions disagree
   (200 vs 300 words, "always JSON" vs "never JSON"), surface the conflict
   and ask which one wins. Do not silently pick one.
5. **Show the receipt.** End optimization work with a short before/after
   report and the Hoard Guard verdict.

## Pick the workflow

| User wants | Workflow | Main script |
|---|---|---|
| Shorter prompt / system prompt / CLAUDE.md | A. Optimize | `guard`, `report` |
| "Why is my context so big?", clean a paste, chat export or log | B. Clean | `clean`, `dupes` |
| Compact summary / handoff of a long chat or doc | C. Summarize | `ledger` |
| "How many tokens is this?" | D. Estimate | `estimate` |
| Which code should I give Claude for this task? | E. Code context | `codemap` |
| Repeated or contradictory instructions | B. Clean (dupes only) | `dupes` |

Several can chain: for example clean a context, then summarize it.

## Running the scripts

All tools live behind one entry point (standard library only):

```bash
python3 scripts/goblin.py <command> [args]     # run from this skill's directory
```

Commands: `estimate`, `clean`, `dupes`, `guard`, `report`, `ledger`,
`codemap`. Every command accepts `--json` and `--help`. Write user text to a
temporary file first (for example `original.md`, `optimized.md`) and pass
paths; avoid shell-quoting long text. Full option list:
`references/cli-reference.md`.

If you cannot run code (no code execution available), follow the same
workflows manually using the checklists in the references, and say plainly
that numbers are rough manual estimates (about 4 characters per token for
English prose; code and non-English text cost more).

## A. Optimize a prompt

1. **Save the original** verbatim to `original.md`.
2. **Scan first:** `python3 scripts/goblin.py clean original.md` to find
   filler, duplicates and conflicts. Resolve conflicts with the user before
   rewriting (Hoard Rule 4).
3. **Choose a level** (default `munch` unless the user asks otherwise):
   - `nibble`: remove filler and exact repetition only; keep structure and voice.
   - `munch`: also merge near-duplicates, compress wordy phrasing, convert
     rambling prose into tight bullets.
   - `feast`: also restructure aggressively and drop optional niceties
     (tone flourishes, redundant examples). Still obeys every Hoard Rule.
4. **Rewrite** using `references/optimization-playbook.md`. Keep protected
   content verbatim or near-verbatim; keep at least one example when the
   original used examples to define an output format.
5. **Save** the rewrite to `optimized.md` and **verify**:
   `python3 scripts/goblin.py guard original.md optimized.md`
   - `FAIL`: restore every listed item, then re-run. Do not ship a FAIL.
   - `REVIEW`: check each warning; fix it or explain why it is fine.
   - `PASS`: proceed. The guard is a safety net, not proof: still re-read
     the rewrite for meaning changes it cannot detect.
6. **Report:** `python3 scripts/goblin.py report original.md optimized.md`
   (add `--calls N` for prompts sent repeatedly, `--price-per-mtok P` only if
   the user gives a price; add `--measure` if the user has API access).
7. **Deliver** in this order: the optimized text (in a code block), the
   receipt, and a short "What changed" list (3 to 6 bullets). Mention any
   item you intentionally kept long and why.

If the user explicitly approves removing a protected item, re-run the guard
with `--allow "that item"` so the receipt reflects their decision.

## B. Clean a context

1. Save the material and run `python3 scripts/goblin.py clean context.md`.
2. Present findings grouped by risk: `CONFLICT` (ask the user), `REVIEW`
   (your judgment plus the user's), `SAFE` (mechanical).
3. If the user wants a cleaned copy:
   `python3 scripts/goblin.py clean context.md --apply --out cleaned.md`.
   This applies only safe mechanical fixes (ANSI codes, whitespace, log-spam
   collapse, safe filler, duplicate paragraphs with no constraints).
4. Run `guard context.md cleaned.md` and `report context.md cleaned.md`.
5. For `REVIEW` items, propose specific edits instead of applying them blindly.

For logs, keep the first and last line of each repeated run, all distinct
error messages, stack frames that point into the user's own code, and every
line around the first failure.

## C. Summarize a conversation or document

1. Save the source and extract the ledger:
   `python3 scripts/goblin.py ledger source.md`
2. Pick a template from `references/summarization-templates.md`
   (conversation handoff, technical document, debugging session, meeting or
   thread). Fill it so that **every** ledger item survives: constraints and
   exact values verbatim, decisions with their reason, open items as open.
3. Verify: `python3 scripts/goblin.py ledger source.md --check summary.md`.
   Fix every FAIL item and re-check.
4. Report the compression with `report source.md summary.md`.

Never resolve an open question in a summary, and never upgrade a proposal
to a decision.

## D. Estimate tokens

`python3 scripts/goblin.py estimate file1 file2 ...` (or `--text "..."`).
Report the point estimate **and** the range, plus the label. If the user has
the `anthropic` package and an API key, offer `--measure` for exact counts
(counts are model-specific; default model `claude-opus-5-5`, override with
`--model`). Explain that estimates are most useful for comparing versions
and spotting the biggest items. See `references/token-estimation.md`.

## E. Give Claude only the code it needs

1. `python3 scripts/goblin.py codemap <repo> --task "<task>" --budget 20000`
2. Review the plan with the user: FULL files, OUTLINE files (signatures
   only), MENTION files (paths to load on demand). Adjust if something
   obviously relevant is missing; the ranking is keyword-based.
3. Produce the bundle with `--emit` when the user wants paste-ready context.
4. In Claude Code, prefer reading the FULL files directly and loading others
   only when needed, instead of reading whole directories.

More tactics (diffs over files, failing test plus stack trace, interfaces
over implementations): `references/code-context-guide.md`.

## Output style

- Lead with the result (optimized text, summary, plan), then the receipt.
- Use the receipt format the `report` command prints. Keep "ESTIMATE" or
  "MEASURED" visible next to the numbers.
- Keep the goblin voice to a single line at most, for example:
  "The hoard is intact: ~38% fewer tokens (estimate), no rules lost."
- Do not pad the answer with token-saving tips the user did not ask for:
  the goblin practices what it preaches.

## References (read only when needed)

- `references/optimization-playbook.md`: rewrite techniques with examples.
- `references/protected-content.md`: what must never be dropped, and why.
- `references/summarization-templates.md`: compact summary templates.
- `references/code-context-guide.md`: choosing code context.
- `references/token-estimation.md`: how estimates work and their limits.
- `references/cli-reference.md`: every command and option.
