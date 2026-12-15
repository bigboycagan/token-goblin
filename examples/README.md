# TokenGoblin Examples

Every example below is real: the files sit next to this README, and the
outputs were produced by the bundled scripts. All token numbers are
**ESTIMATE**s from the offline estimator (not tokenizer counts); relative
savings are more reliable than absolute numbers. The test suite
(`tests/test_cli_and_skill.py`) re-checks that every optimized example still
passes the Hoard Guard and is actually shorter.

| # | Scenario | Tools | Result (estimate) | Guard |
|---|---|---|---|---|
| 1 | Bloated support-bot system prompt | `clean`, `guard`, `report` | ~402 → ~224 tokens (44%) | PASS |
| 2 | Long debugging chat → handoff summary | `ledger`, `ledger --check`, `report` | ~355 → ~203 tokens (43%) | PASS |
| 3 | Bug report with 12 repeated log lines | `clean --apply`, `guard`, `report` | ~713 → ~339 tokens (52%) | PASS |
| 4 | "Which files should Claude see?" | `codemap` | ~794 of ~8,896 repo tokens | n/a |
| 5 | A rewrite that silently broke the rules | `guard` | caught: FAIL | FAIL |

## 1. System prompt optimization

[`01-system-prompt/original.md`](01-system-prompt/original.md) →
[`01-system-prompt/optimized.md`](01-system-prompt/optimized.md)

```bash
python3 skills/token-goblin/scripts/goblin.py report examples/01-system-prompt/original.md examples/01-system-prompt/optimized.md --calls 50000
```
```text
🪙 TokenGoblin · Savings Receipt
──────────────────────────────────────────────
Before   ~     402 tokens   (likely 341–483)
After    ~     224 tokens   (likely 190–269)
Saved    ~     178 tokens   (44.3%, likely 150–213)
         [█████████████░░░░░░░░░░░] after/before
Over 50,000 calls: ~8,900,000 tokens saved
Hoard Guard: ✅ PASS (0 critical, 0 warnings)
Changed: 8 lines removed, 9 added
──────────────────────────────────────────────
Label: ESTIMATE (heuristic, offline; not a tokenizer count). Relative % is more reliable than absolute counts.
```

What changed: filler and pleasantries removed, the duplicated `lookup_account`
and credit-card rules merged, prose turned into bullets. Every limit
(120 words, 2 business days, priority "high"), tool name, the INT-12345 ID
format and the widget URL survived.

## 2. Conversation handoff summary

[`02-chat-handoff/conversation.md`](02-chat-handoff/conversation.md) →
[`02-chat-handoff/summary.md`](02-chat-handoff/summary.md)

The ledger lists what the summary must keep
([`ledger.txt`](02-chat-handoff/ledger.txt)); the summary is then checked
against it:

```text
🪙 TokenGoblin · Savings Receipt
──────────────────────────────────────────────
Before   ~     355 tokens   (likely 301–426)
After    ~     203 tokens   (likely 172–244)
Saved    ~     152 tokens   (42.8%, likely 128–182)
         [██████████████░░░░░░░░░░] after/before
Hoard Guard: ✅ PASS (0 critical, 0 warnings)
Changed: 12 lines removed, 5 added
──────────────────────────────────────────────
Label: ESTIMATE (heuristic, offline; not a tokenizer count). Relative % is more reliable than absolute counts.
```

## 3. Cleaning a noisy bug report

[`03-noisy-bug-report/original.md`](03-noisy-bug-report/original.md) →
[`03-noisy-bug-report/cleaned.md`](03-noisy-bug-report/cleaned.md)
(produced by `goblin.py clean original.md --apply`). Findings:
[`clean-findings.txt`](03-noisy-bug-report/clean-findings.txt).

```text
🪙 TokenGoblin · Savings Receipt
──────────────────────────────────────────────
Before   ~     713 tokens   (likely 606–856)
After    ~     339 tokens   (likely 288–407)
Saved    ~     374 tokens   (52.5%, likely 317–449)
         [███████████░░░░░░░░░░░░░] after/before
Hoard Guard: ✅ PASS (0 critical, 0 warnings)
Changed: 13 lines removed, 3 added
──────────────────────────────────────────────
Label: ESTIMATE (heuristic, offline; not a tokenizer count). Relative % is more reliable than absolute counts.
```

The repeated `row N skipped` warnings collapse to first + last + an omission
marker; both ERROR lines, the threshold and the "must not re-run against
production" rule stay.

## 4. Minimal code context

```bash
python3 skills/token-goblin/scripts/goblin.py codemap tests/fixtures/sample_repo \
  --task "Fix the login rate limiter: users are locked out too early" --budget 1500
```
```text
🪙 TokenGoblin · Treasure Map
Task: Fix the login rate limiter: users are locked out too early
Keywords: login, rate, limiter, user, lock, early
Scanned 10 files. Plan uses ~794 of 1,500 budget tokens; whole repo would be ~8,896 (estimate).

## Include in FULL
- src/app/auth/rate_limiter.py  ~330 tok  [defines~limiter; defines~login; defines~rate; defines~user; imported by src/app/auth/login.py; path~limiter]
- src/app/auth/login.py  ~178 tok  [defines~limiter; defines~login; defines~rate; defines~user; path~login]
- src/app/auth/config.py  ~47 tok  [defines~login; imported by src/app/auth/rate_limiter.py]
- tests/test_rate_limiter.py  ~112 tok  [defines~limiter; defines~login; defines~rate; path~limiter; path~rate]
- web/login_view.js  ~46 tok  [defines~login; path~login]
- src/app/auth/passwords.py  ~81 tok  [imported by src/app/auth/login.py]

## Include as OUTLINE (signatures only)
- (none)

## MENTION by path (ask before loading)
- src/app/billing/invoices.py  ~8,020 tok  [weak match]
- web/app.js  ~46 tok  [weak match]

Skipped automatically: 1 ignored dir, 2 ignored pattern, 1 binary

This ranking is keyword-based. Check that nothing essential is missing before sending.
```

`node_modules/`, `secret.env` (in `.gitignore`), the `.log` file and the PNG
were skipped automatically; the 8k-token billing module was not loaded.

## 5. Caught by the guard

[`05-caught-by-the-guard/bad-rewrite.md`](05-caught-by-the-guard/bad-rewrite.md)
looks like a reasonable "shorter" prompt, but it turned *never log passwords*
into *log passwords* and dropped every concrete limit:

```text
🪙 TokenGoblin · Hoard Guard
❌ Verdict: FAIL  (10 critical, 1 warnings; checked 7 atoms, 5 protected sentences)
  [CRITICAL] negation_flip: Original says "Please note that you must never suggest changes that log the user's p…" but the closest optimized sentence has no negation: "- Suggest changes that log the user's password or API keys.". Meaning may be inverted.
  [CRITICAL] missing_atom: version `3.11` (line 3) is not in the optimized text
  [CRITICAL] missing_atom: number `50` (line 3) is not in the optimized text
  [CRITICAL] dropped_constraint: Constraint may be lost (line 3, 25% of its key words survive): "Use Python 3.11 features only when needed."
  [CRITICAL] missing_atom: inline code `pytest -q` (line 4) is not in the optimized text
  [CRITICAL] missing_atom: number `85` (line 4) is not in the optimized text
  [CRITICAL] negation_flip: Original says "Always run `pytest -q` before approving, and do not approve if covera…" but the closest optimized sentence has no negation: "- Run pytest before approving.". Meaning may be inverted.
  [CRITICAL] missing_atom: quoted `File` (line 5) is not in the optimized text
  [CRITICAL] missing_atom: quoted `Line` (line 5) is not in the optimized text
  [CRITICAL] missing_atom: quoted `Issue` (line 5) is not in the optimized text
  [WARNING] dropped_constraint: Constraint may be lost (line 3, 40% of its key words survive): "Keep each review comment under 50 words."
  [INFO] dropped_constraint: Emphasis-only sentence removed (usually fine): "It is very important that you review the code carefully."
  Restore the items above (or confirm removal with --allow) before using the optimized text.
```

The faithful rewrite ([`good-rewrite.md`](05-caught-by-the-guard/good-rewrite.md)) passes:

```text
🪙 TokenGoblin · Hoard Guard
✅ Verdict: PASS  (0 critical, 0 warnings; checked 7 atoms, 5 protected sentences)
  [INFO] dropped_constraint: Emphasis-only sentence removed (usually fine): "It is very important that you review the code carefully."
  The hoard is intact: no protected item detected as lost.
```
