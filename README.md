<div align="center">

<img src="assets/logo.svg" width="180" alt="TokenGoblin: a green goblin hugging a gold token" />

# TokenGoblin

**Spend fewer tokens. Lose zero meaning.**

A Claude Skill that trims prompts, cleans context, summarizes long chats and
picks the minimal code context, then *proves* it didn't drop your rules.

[![CI](https://github.com/bigboycagan/token-goblin/actions/workflows/ci.yml/badge.svg)](https://github.com/bigboycagan/token-goblin/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-97CA00.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)](#requirements)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-success)](#requirements)
[![Agent Skill](https://img.shields.io/badge/Claude-Agent%20Skill-D97757)](skills/token-goblin/SKILL.md)
[![Offline](https://img.shields.io/badge/API%20key-not%20required-blue)](#estimates-vs-measurements)

[Install](#installation) · [Features](#features) · [Examples](examples/README.md) · [How it works](#how-it-works) · [Limitations](#limitations)

</div>

---

Most token-saving advice is "be concise". The hard part is being concise
**without** quietly deleting the one line that said *never retry POST
/v1/charges* or *keep answers under 120 words*. TokenGoblin pairs every
optimization with the **Hoard Guard**, a deterministic checker that compares
the before and after and fails loudly if a constraint, exact value or
negation went missing.

```text
🪙 TokenGoblin · Hoard Guard
❌ Verdict: FAIL  (10 critical, 1 warnings; checked 7 atoms, 5 protected sentences)
  [CRITICAL] negation_flip: Original says "...you must never suggest changes that log the user's p…"
             but the closest optimized sentence has no negation: "- Suggest changes that log the
             user's password or API keys.". Meaning may be inverted.
  [CRITICAL] missing_atom: version `3.11` (line 3) is not in the optimized text
  [CRITICAL] missing_atom: inline code `pytest -q` (line 4) is not in the optimized text
  ...
```

## Features

| | Feature | What it does | Command |
|---|---|---|---|
| ✂️ | **Prompt Optimizer** | Rewrites prompts at three levels (`nibble`, `munch`, `feast`) using a documented playbook | Claude + `guard` + `report` |
| 🧹 | **Context Cleaner** | Finds filler phrases, log spam, base64/hex blobs, minified lines, ANSI codes and whitespace noise; `--apply` makes only safe mechanical fixes | `clean` |
| 📜 | **Smart Summarizer** | Extracts a *ledger* of constraints, decisions, open questions, errors and exact values, then checks the summary kept them | `ledger`, `ledger --check` |
| 🔢 | **Token Estimator** | Offline estimate **with a range** and an explicit `ESTIMATE` label; optional `MEASURED` count via Anthropic's `count_tokens` API | `estimate` |
| 👯 | **Duplicate Detector** | Exact, near-duplicate and repeated-paragraph detection, plus **conflict detection** ("under 200 words" vs "under 300 words", "always JSON" vs "never JSON") | `dupes` |
| 🧾 | **Savings Report** | A before/after receipt: estimates, savings range, %, projection over N calls, money only at *your* price, plus the guard verdict | `report` |
| 🗺️ | **Code Context Optimizer** | "Treasure Map": ranks repo files for a task and packs a token budget into FULL / OUTLINE (signatures only) / MENTION tiers | `codemap` |
| 🛡️ | **Safe Optimization** | The Hoard Guard: missing atoms, dropped constraints, negation flips → PASS / REVIEW / FAIL | `guard` |

Everything runs on the Python standard library. No API key, no network, no
paid service is needed for any feature; measured token counts are an optional
extra.

## Why another token skill?

Before building TokenGoblin we surveyed existing open-source token tools for
Claude (December 2026). They fall into four groups, each useful, none covering
this gap:

| Existing approach | Typical focus | What TokenGoblin adds |
|---|---|---|
| Claude Code **setup auditors** | CLAUDE.md size, MCP/tool overhead, session hygiene | Works on *any* text you send (prompts, chats, docs, logs, code), not only the Claude Code setup |
| **Compression checklists** (instruction-only skills) | Telling Claude how to write shorter prompts | A deterministic **verification step**: the guard checks the result instead of trusting it |
| **Benchmark libraries / CLIs** | Measuring savings and answer quality via paid API calls | Fully **offline**; estimates are clearly labelled, measured counts are opt-in |
| **Spend dashboards / observability services** | Tracking spend after the fact | Prevents waste **before** sending: cleaning, conflict detection, minimal code context |

Distinctive pieces: negation-flip detection, conflicting-instruction
detection, ledger-checked summaries, safe auto-cleaning of log spam, and a
budget-packed code-context map with outlines.

> Naming note: there are unrelated projects called "token-goblin" on GitHub
> (a Python benchmarking library and a Go spend service). This repository is
> the Claude Skill and is not affiliated with them, or with Anthropic.

## Installation

### Claude Code (recommended)

Add this repository as a plugin marketplace, then install the plugin:

```text
/plugin marketplace add bigboycagan/token-goblin
/plugin install token-goblin@token-goblin
```

Or install manually by copying the skill folder:

```bash
git clone https://github.com/bigboycagan/token-goblin.git
mkdir -p ~/.claude/skills
cp -r token-goblin/skills/token-goblin ~/.claude/skills/
# or, for one project only: cp -r token-goblin/skills/token-goblin .claude/skills/
```

### Claude apps (claude.ai, desktop, mobile)

1. Download [`dist/token-goblin.zip`](dist/token-goblin.zip) (the zip
   contains one `token-goblin/` folder with `SKILL.md` inside).
2. Upload it as a custom skill, following Anthropic's
   [Using skills in Claude](https://support.claude.com/en/articles/12512180-using-skills-in-claude)
   guide. Custom skills need code execution enabled to run the bundled
   scripts.
3. Without code execution the skill still works: Claude follows the same
   workflows manually and labels its numbers as rough estimates.

### Claude API

Upload the `skills/token-goblin` folder as a custom skill; see the
[Skills API guide](https://docs.claude.com/en/api/skills-guide).

### Command line only

The scripts are useful on their own:

```bash
git clone https://github.com/bigboycagan/token-goblin.git
cd token-goblin
python3 skills/token-goblin/scripts/goblin.py --help
```

## Usage

Once installed, just talk to Claude. The skill triggers on requests about
prompt length, token usage, context size, costs, summaries and code context.

| You say | TokenGoblin does |
|---|---|
| "This system prompt is bloated, make it shorter without changing behavior." | Scan → rewrite (`munch`) → guard → receipt |
| "How many tokens is this file?" | Estimate with range and label; offers `--measure` |
| "Clean up this log before I paste it." | Collapses repeated lines, strips noise, keeps every distinct error |
| "Summarize this chat so I can continue in a new one." | Ledger → handoff template → ledger check |
| "Which files should I give Claude to fix the login rate limiter?" | Treasure Map plan within a token budget |
| "Find repeated instructions in my CLAUDE.md." | Duplicates plus conflicts, with line numbers |

### CLI quick reference

```bash
G="python3 skills/token-goblin/scripts/goblin.py"

$G estimate prompt.md                         # ESTIMATE with a range
$G estimate prompt.md --measure               # + MEASURED (needs `pip install anthropic` + API key)
$G clean context.md                           # findings by risk: CONFLICT / REVIEW / SAFE
$G clean context.md --apply --out cleaned.md  # safe mechanical fixes only
$G dupes CLAUDE.md                            # duplicates and conflicting instructions
$G guard original.md optimized.md             # PASS / REVIEW / FAIL (exit 1 on FAIL)
$G report original.md optimized.md --calls 10000 --price-per-mtok 4
$G ledger chat.md                             # must-keep facts
$G ledger chat.md --check summary.md          # verify a summary
$G codemap ./repo --task "fix login rate limiter" --budget 20000 [--emit]
```

Every command supports `--json` and `--help`. Full reference:
[`skills/token-goblin/references/cli-reference.md`](skills/token-goblin/references/cli-reference.md).

### Example receipt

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

More, with the input files: **[examples/](examples/README.md)** (system
prompt, chat handoff, noisy bug report, code context, and a rewrite the guard
caught).

## How it works

```
           ┌────────────┐   findings    ┌──────────────┐
 input ───▶│ clean/dupes│──────────────▶│ Claude edits │──▶ optimized
           └────────────┘  (conflicts → │  (playbook)  │        │
                 │          ask user)   └──────────────┘        │
                 ▼                                              ▼
           ┌────────────┐            ┌────────────┐      ┌────────────┐
           │  estimate  │───────────▶│   report   │◀─────│   guard    │
           └────────────┘            └────────────┘      └────────────┘
```

- **The Hoard Rules** in [`SKILL.md`](skills/token-goblin/SKILL.md) govern
  Claude's behavior: meaning before brevity, never drop protected content,
  label every number, ask on conflicts, always show the receipt.
- **The Hoard Guard** extracts *atoms* (numbers, versions, paths, URLs,
  identifiers, flags, env vars, quoted strings, inline code) and *protected
  sentences* (constraints, security rules, negations) from the original, then
  checks the optimized text for missing atoms, rules whose focus words
  vanished, and negated rules that now read as positive.
- **Progressive disclosure:** `SKILL.md` stays short; detailed playbooks and
  templates live in `references/` and load only when needed; scripts run
  without being loaded into context.

### Estimates vs measurements

| | ESTIMATE | MEASURED |
|---|---|---|
| Needs | nothing | `pip install anthropic` + API credentials |
| How | offline heuristic calibrated per content type (prose, code, mixed, CJK), with a range | Anthropic `count_tokens` endpoint, model-specific |
| Use for | comparing versions, finding the biggest items, budgeting | exact numbers, billing checks |

TokenGoblin never hardcodes prices (they change and vary by model, caching
and batching). Pass your own with `--price-per-mtok`.

## Repository layout

```
token-goblin/
├── skills/token-goblin/        # the skill (this folder is what gets installed)
│   ├── SKILL.md                # instructions + Hoard Rules + workflows
│   ├── scripts/                # stdlib-only tools (goblin.py entry point)
│   └── references/             # playbook, protected content, templates, guides
├── .claude-plugin/             # Claude Code plugin marketplace manifest
├── dist/token-goblin.zip       # upload-ready skill bundle (built by tools/build_zip.py)
├── examples/                   # real before/after cases with stored outputs
├── evals/evals.json            # model-in-the-loop eval prompts (skill-creator format)
├── tests/                      # unittest suite + fixtures (incl. a sample repo)
├── tools/                      # build_zip.py, render_examples.py
└── docs/                       # limitations, research notes
```

## Requirements

- Python 3.8 or newer (tested on 3.8 through 3.13). Standard library only.
- Optional: the `anthropic` package and API credentials for `--measure`.

## Testing

```bash
cd tests && python3 -m unittest discover -v
```

The suite (84 tests) covers every script, the CLI, `SKILL.md` format rules
(name, description length, allowed frontmatter fields, referenced files
exist), the upload zip being in sync with the skill folder, every example
still passing the guard, and stored example outputs being current. CI runs it
on Python 3.8 to 3.13 on Linux, macOS and Windows.

[`evals/evals.json`](evals/evals.json) holds six realistic prompts with
assertions for evaluating the skill *with a model* (for example with
Anthropic's skill-creator). Those need a model and are not run in CI.

## Limitations

TokenGoblin is honest about what it cannot do. Full details:
[docs/LIMITATIONS.md](docs/LIMITATIONS.md).

- **Estimates are not tokenizer counts.** Claude's tokenizer is not public,
  and counts differ between model generations. Ranges are wide on purpose;
  use `--measure` for exact numbers.
- **The guard is lexical, not semantic.** It catches dropped values, rules
  and negations, but cannot prove two texts mean the same thing, may miss a
  rule rewritten with entirely new words, and can raise false alarms on
  legitimate synonyms. Always re-read the result.
- **English-first heuristics.** Constraint and filler detection are tuned
  for English; other languages get atom checks but weaker rule detection.
- **Code ranking is keyword-based**, not semantic. Files that share no
  vocabulary with the task (wiring, config by name) can be missed.
- **`.gitignore` support is simplified** (no `!` negation patterns).
- **Optimization quality depends on the model.** The scripts verify and
  measure; the rewriting itself is done by Claude following the playbook.

## Contributing

Issues and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
Good first contributions: more filler patterns, non-English constraint
markers, outline support for more languages, and real-world before/after
examples (with permission to share).

## License

[MIT](LICENSE). TokenGoblin is an independent open-source project and is not
affiliated with or endorsed by Anthropic.

<div align="center"><sub>🪙 Every token is treasure. The goblin keeps the hoard; you keep the meaning.</sub></div>
