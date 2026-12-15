#!/usr/bin/env python3
"""TokenGoblin Token Estimator.

Gives an offline, dependency-free ESTIMATE of how many tokens a piece of text
will use with Claude, with an explicit uncertainty range. It is NOT a
tokenizer: Claude's tokenizer is not published, and token counts differ
between model generations.

When the optional `anthropic` SDK is installed and credentials are configured,
`--measure` asks the official count_tokens endpoint for a MEASURED number
instead. Measured and estimated numbers are always labelled differently.

Usage:
    python3 tg_estimate.py FILE [FILE...]
    cat prompt.txt | python3 tg_estimate.py -
    python3 tg_estimate.py --text "Hello, world!" --json
    python3 tg_estimate.py prompt.md --measure --model claude-opus-5-5
"""

import argparse
import math
import re
import sys
from typing import Dict, Optional, Tuple

from tg_common import emit_json, read_text

ESTIMATE_LABEL = "ESTIMATE (heuristic, offline; not a tokenizer count)"
MEASURED_LABEL = "MEASURED (Anthropic count_tokens API)"
DEFAULT_MODEL = "claude-opus-5-5"

_PIECE_RE = re.compile(
    r"""
     (?P<cjk>[぀-ヿ㐀-䶿一-鿿가-힯豈-﫿])
    |(?P<emoji>[\U0001F000-\U0001FAFF☀-➿])
    |(?P<word>[^\W\d_]+)
    |(?P<num>\d+)
    |(?P<ws>\s+)
    |(?P<sym>.)
    """,
    re.X | re.S | re.UNICODE,
)

_CODE_LINE_RE = re.compile(
    r"""(^\s*(def|class|import|from|function|const|let|var|return|if|for|while|
    public|private|protected|package|func|fn|use|impl|struct|\#include|SELECT|INSERT)\b)
    |([;{}]\s*$)|(=>)|(^\s*[}\])]+[;,]?\s*$)""",
    re.X,
)

# Multipliers applied to the base (GPT-style BPE-like) heuristic. OpenAI-style
# tokenizers are commonly reported to UNDERCOUNT Claude tokens by roughly
# 15-20% on English prose and by more on code and non-English text; newer
# Claude tokenizers (Opus 4.7 and later) can use up to ~35% more tokens than
# older Claude tokenizers. These factors and ranges encode that uncertainty.
# They are deliberately conservative and should be re-calibrated with
# `--measure` whenever you have API access.
_PROFILES = {
    #            factor, low_mult, high_mult
    "prose": (1.18, 0.85, 1.20),
    "code": (1.30, 0.80, 1.25),
    "mixed": (1.25, 0.80, 1.25),
    "cjk": (1.10, 0.70, 1.40),
}


def _word_cost(word: str) -> int:
    n = len(word)
    if not word.isascii():
        return max(1, math.ceil(n / 3))
    cost = 1 if n <= 8 else 1 + math.ceil((n - 8) / 5)
    # camelCase / PascalCase boundaries usually split into separate pieces.
    cost += len(re.findall(r"[a-z][A-Z]", word))
    # ALL-CAPS words tokenize less efficiently than lowercase ones.
    if n > 3 and word.isupper():
        cost += math.ceil(n / 6)
    return cost


def _ws_cost(ws: str) -> int:
    newlines = ws.count("\n")
    spaces = len(ws) - newlines
    if newlines == 0:
        # A single space is normally merged into the following word.
        return 0 if spaces <= 1 else math.ceil((spaces - 1) / 4)
    cost = math.ceil(newlines / 2)
    if spaces > 1:
        cost += math.ceil(spaces / 4)  # indentation
    return cost


def classify(text: str) -> str:
    if not text.strip():
        return "prose"
    cjk = len(re.findall(r"[぀-ヿ㐀-䶿一-鿿가-힯]", text))
    if cjk / max(1, len(text)) > 0.15:
        return "cjk"
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return "prose"
    code_lines = sum(1 for ln in lines if _CODE_LINE_RE.search(ln))
    sym = len(re.findall(r"[{}()\[\];=<>_/\\|*&^%$#@~`]", text))
    sym_ratio = sym / max(1, len(text))
    ratio = code_lines / len(lines)
    if ratio > 0.4 or sym_ratio > 0.08:
        return "code"
    if ratio > 0.15 or sym_ratio > 0.04:
        return "mixed"
    return "prose"


def base_count(text: str) -> int:
    """GPT-style BPE-like piece count (before Claude calibration)."""
    total = 0
    for m in _PIECE_RE.finditer(text):
        kind = m.lastgroup
        piece = m.group()
        if kind == "word":
            total += _word_cost(piece)
        elif kind == "num":
            total += math.ceil(len(piece) / 3)
        elif kind == "ws":
            total += _ws_cost(piece)
        elif kind == "cjk":
            total += 1
        elif kind == "emoji":
            total += 2
        else:
            total += 1
    return total


def estimate(text: str) -> Dict:
    """Return an estimate dict: tokens, low, high, profile, label, chars."""
    profile = classify(text)
    factor, low_m, high_m = _PROFILES[profile]
    base = base_count(text)
    tokens = int(round(base * factor))
    return {
        "label": ESTIMATE_LABEL,
        "kind": "estimate",
        "tokens": tokens,
        "low": int(math.floor(tokens * low_m)),
        "high": int(math.ceil(tokens * high_m)),
        "profile": profile,
        "chars": len(text),
        "words": len(text.split()),
        "naive_chars_div_4": int(math.ceil(len(text) / 4)) if text else 0,
    }


def tokens(text: str) -> int:
    """Point estimate only (convenience for other modules)."""
    return estimate(text)["tokens"]


def measure(text: str, model: str = DEFAULT_MODEL) -> Tuple[Optional[int], Optional[str]]:
    """Measure with the official SDK's count_tokens. Returns (tokens, error).

    Optional: needs `pip install anthropic` and credentials (for example
    ANTHROPIC_API_KEY). The count includes a few tokens of message-wrapper
    overhead.
    """
    try:
        import anthropic  # type: ignore
    except ImportError:
        return None, "the 'anthropic' package is not installed (pip install anthropic)"
    try:
        client = anthropic.Anthropic()
        resp = client.messages.count_tokens(
            model=model, messages=[{"role": "user", "content": text or " "}]
        )
        return int(resp.input_tokens), None
    except Exception as exc:  # report any SDK/API failure and fall back
        return None, "{}: {}".format(type(exc).__name__, exc)


def fmt_estimate(est: Dict) -> str:
    return "~{:,} tokens (likely {:,}–{:,})".format(est["tokens"], est["low"], est["high"])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="goblin estimate",
        description="Estimate (or measure) Claude token usage before you send it.",
    )
    p.add_argument("files", nargs="*", help="files to estimate; '-' for stdin")
    p.add_argument("--text", help="estimate this literal text instead of files")
    p.add_argument("--measure", action="store_true",
                   help="also measure with the Anthropic count_tokens API (optional)")
    p.add_argument("--model", default=DEFAULT_MODEL, help="model id for --measure")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    args = p.parse_args(argv)

    sources = []
    if args.text is not None:
        sources.append(("<text>", args.text))
    for f in args.files:
        sources.append((f, read_text(f)))
    if not sources:
        sources.append(("<stdin>", read_text("-")))

    results = []
    for name, body in sources:
        est = estimate(body)
        row = {"source": name, "estimate": est}
        if args.measure:
            measured, err = measure(body, args.model)
            row["measured"] = (
                {"label": MEASURED_LABEL, "kind": "measured", "tokens": measured, "model": args.model}
                if measured is not None else None
            )
            if err:
                row["measure_error"] = err
        results.append(row)

    if args.json:
        emit_json({"results": results,
                   "total_estimate": sum(r["estimate"]["tokens"] for r in results)})
        return 0

    print("\U0001FA99 TokenGoblin · Token Estimator")
    for r in results:
        est = r["estimate"]
        print("\n{}  [{} profile, {:,} chars]".format(r["source"], est["profile"], est["chars"]))
        print("  {}: {}".format(est["label"], fmt_estimate(est)))
        if "measured" in r:
            if r["measured"]:
                print("  {}: {:,} tokens on {} (includes message wrapper)".format(
                    MEASURED_LABEL, r["measured"]["tokens"], r["measured"]["model"]))
            else:
                print("  Measurement unavailable: {}".format(r.get("measure_error")))
    if len(results) > 1:
        tot = sum(r["estimate"]["tokens"] for r in results)
        print("\nTotal estimate: ~{:,} tokens".format(tot))
    print("\nEstimates can be off by the stated range; use --measure for real counts.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
