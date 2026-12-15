# Token Estimation

## Estimates vs measurements

| | ESTIMATE | MEASURED |
|---|---|---|
| Source | `goblin estimate` heuristic, offline | Anthropic `count_tokens` API |
| Needs | nothing (standard library) | `pip install anthropic` + API credentials |
| Accuracy | approximate, with a stated range | exact for the given model |
| Label | `ESTIMATE (heuristic, offline; not a tokenizer count)` | `MEASURED (Anthropic count_tokens API)` |

Always keep the label next to the number when reporting.

## How the estimator works

Claude's tokenizer is not published, so the estimator does not tokenize.
It:
1. Splits text into words, numbers, whitespace, symbols, CJK characters and
   emoji, and assigns each piece a cost similar to common BPE tokenizers
   (long or rare words cost more; camelCase splits; most single spaces are
   free; each symbol costs about one token).
2. Classifies the text as prose, code, mixed or CJK.
3. Applies a per-profile calibration factor, because OpenAI-style tokenizers
   are commonly reported to undercount Claude tokens (roughly 15 to 20% on
   English prose, more on code and non-English text), and returns a range.

| Profile | Factor | Range around the point estimate |
|---|---|---|
| prose | 1.18 | -15% / +20% |
| code | 1.30 | -20% / +25% |
| mixed | 1.25 | -20% / +25% |
| cjk | 1.10 | -30% / +40% |

These constants are conservative defaults, not measurements. Re-calibrate
with `--measure` when you have API access.

## Model differences

Token counts are model-specific. Newer Claude models (Opus 4.7 and later)
use a tokenizer that can produce noticeably more tokens (up to roughly 35%)
for the same text than older models. When comparing costs across models,
measure on each model with `--measure --model <id>`.

## Measured mode

```bash
pip install anthropic
export ANTHROPIC_API_KEY=...        # or any credential the SDK supports
python3 scripts/goblin.py estimate prompt.md --measure --model claude-opus-5-5
```

Measured counts include a few tokens for the message wrapper. Check
Anthropic's current documentation for any pricing or rate limits on the
token-counting endpoint.

## What estimates are good for

- Comparing two versions of the same text (relative savings are more stable
  than absolute counts, because the same bias applies to both).
- Finding the biggest items in a context.
- Budgeting before sending.

Not for: billing reconciliation or exact limit checks. Use measured counts or
the usage numbers returned by the API for those.

## Money

TokenGoblin never hardcodes prices: they change and differ by model,
platform, caching and batch discounts. Pass your own input price with
`goblin report --price-per-mtok`.
