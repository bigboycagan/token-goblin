#!/usr/bin/env python3
"""TokenGoblin Savings Report ("Goblin Receipt").

Compares an ORIGINAL and an OPTIMIZED text: token estimate for each, the
estimated savings (with a range), the Hoard Guard verdict, and a short list
of what changed. Optionally projects savings over N repeated calls (useful for
system prompts) and converts to money ONLY with a price you provide.

Numbers are labelled ESTIMATE unless --measure succeeds, in which case they
are labelled MEASURED. Relative savings (%) are more reliable than absolute
estimates because the same bias applies to both versions.

Usage:
    python3 tg_report.py original.md optimized.md
    python3 tg_report.py original.md optimized.md --calls 10000 --price-per-mtok 4.00
    python3 tg_report.py original.md optimized.md --measure --model claude-opus-5-5
    python3 tg_report.py original.md optimized.md --json
"""

import argparse
import difflib
import sys
from typing import Dict, Optional

from tg_common import emit_json, preview, read_text
from tg_estimate import DEFAULT_MODEL, ESTIMATE_LABEL, MEASURED_LABEL, estimate, measure
from tg_guard import verify


def build_report(original: str, optimized: str, calls: int = 1,
                 price_per_mtok: Optional[float] = None, do_measure: bool = False,
                 model: str = DEFAULT_MODEL) -> Dict:
    before, after = estimate(original), estimate(optimized)
    saved = before["tokens"] - after["tokens"]
    pct = (saved / before["tokens"] * 100) if before["tokens"] else 0.0
    # Range: assume the same tokenizer bias on both sides, so scale the
    # point saving by the profile's range multipliers.
    low = int(saved * (before["low"] / before["tokens"])) if before["tokens"] else 0
    high = int(saved * (before["high"] / before["tokens"])) if before["tokens"] else 0

    report = {
        "label": ESTIMATE_LABEL,
        "kind": "estimate",
        "before": before,
        "after": after,
        "saved_tokens": saved,
        "saved_range": [min(low, high), max(low, high)],
        "saved_percent": round(pct, 1),
        "calls": calls,
        "projected_saved_tokens": saved * calls,
    }
    if do_measure:
        m_before, err1 = measure(original, model)
        m_after, err2 = measure(optimized, model)
        if m_before is not None and m_after is not None:
            report["measured"] = {
                "label": MEASURED_LABEL, "model": model,
                "before": m_before, "after": m_after,
                "saved_tokens": m_before - m_after,
                "saved_percent": round((m_before - m_after) / m_before * 100, 1) if m_before else 0.0,
                "projected_saved_tokens": (m_before - m_after) * calls,
            }
        else:
            report["measure_error"] = err1 or err2
    basis = report.get("measured", {}).get("projected_saved_tokens", report["projected_saved_tokens"])
    if price_per_mtok is not None:
        report["price_per_mtok"] = price_per_mtok
        report["projected_saved_money"] = round(basis / 1_000_000 * price_per_mtok, 4)

    guard = verify(original, optimized)
    report["guard"] = {k: guard[k] for k in ("verdict", "critical", "warnings")}
    report["guard_findings"] = guard["findings"]

    removed, added = [], []
    for line in difflib.unified_diff(original.splitlines(), optimized.splitlines(), lineterm="", n=0):
        if line.startswith("---") or line.startswith("+++") or line.startswith("@@"):
            continue
        if line.startswith("-") and line[1:].strip():
            removed.append(line[1:].strip())
        elif line.startswith("+") and line[1:].strip():
            added.append(line[1:].strip())
    report["changes"] = {"lines_removed": len(removed), "lines_added": len(added),
                         "sample_removed": [preview(x, 80) for x in removed[:5]]}
    return report


def format_receipt(r: Dict) -> str:
    bar_w = 24
    b, a = r["before"]["tokens"], r["after"]["tokens"]
    filled = int(round(bar_w * (a / b))) if b else 0
    bar = "█" * filled + "░" * (bar_w - filled)
    lines = [
        "\U0001FA99 TokenGoblin · Savings Receipt",
        "─" * 46,
        "Before   ~{:>8,} tokens   (likely {:,}–{:,})".format(b, r["before"]["low"], r["before"]["high"]),
        "After    ~{:>8,} tokens   (likely {:,}–{:,})".format(a, r["after"]["low"], r["after"]["high"]),
        "Saved    ~{:>8,} tokens   ({}%, likely {:,}–{:,})".format(
            r["saved_tokens"], r["saved_percent"], r["saved_range"][0], r["saved_range"][1]),
        "         [{}] after/before".format(bar),
    ]
    if r["calls"] > 1:
        lines.append("Over {:,} calls: ~{:,} tokens saved".format(r["calls"], r["projected_saved_tokens"]))
    if "measured" in r:
        m = r["measured"]
        lines.append("MEASURED ({}): {:,} → {:,} tokens, saved {:,} ({}%)".format(
            m["model"], m["before"], m["after"], m["saved_tokens"], m["saved_percent"]))
    elif r.get("measure_error"):
        lines.append("Measurement unavailable: {}".format(r["measure_error"]))
    if "projected_saved_money" in r:
        lines.append("At your price of {} per 1M input tokens: ~{:,.2f} saved (same currency)".format(
            r["price_per_mtok"], r["projected_saved_money"]))
    g = r["guard"]
    icon = {"PASS": "✅", "REVIEW": "⚠️", "FAIL": "❌"}[g["verdict"]]
    lines.append("Hoard Guard: {} {} ({} critical, {} warnings)".format(icon, g["verdict"], g["critical"], g["warnings"]))
    for f in [f for f in r["guard_findings"] if f["severity"] != "info"][:5]:
        lines.append("  - [{}] {}".format(f["severity"], f["message"]))
    lines.append("Changed: {} lines removed, {} added".format(
        r["changes"]["lines_removed"], r["changes"]["lines_added"]))
    lines.append("─" * 46)
    lines.append("Label: " + (MEASURED_LABEL if "measured" in r else ESTIMATE_LABEL) +
                 ". Relative % is more reliable than absolute counts.")
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="goblin report", description="Before/after savings receipt with safety verdict.")
    p.add_argument("original")
    p.add_argument("optimized")
    p.add_argument("--calls", type=int, default=1, help="project savings over N repeated sends")
    p.add_argument("--price-per-mtok", type=float, help="YOUR input price per million tokens (no default)")
    p.add_argument("--measure", action="store_true", help="use the Anthropic count_tokens API if available")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    r = build_report(read_text(args.original), read_text(args.optimized), max(1, args.calls),
                     args.price_per_mtok, args.measure, args.model)
    if args.json:
        emit_json(r)
    else:
        print(format_receipt(r))
    return 1 if r["guard"]["verdict"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
