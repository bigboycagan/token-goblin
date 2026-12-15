#!/usr/bin/env python3
"""TokenGoblin Context Cleaner.

Scans a prompt, document, chat export or pasted log for token waste:

  * filler phrases     ("I would like you to", "please note that", "in order to")
  * repeated / conflicting instructions (via the Duplicate Detector)
  * log spam           runs of near-identical log lines
  * blobs              base64 / hex / minified lines that Claude cannot use
  * terminal noise     ANSI color codes, trailing whitespace, runs of blank lines

It reports findings with estimated recoverable tokens and a risk level.
With --apply it writes a cleaned copy using ONLY mechanical, low-risk fixes
(whitespace, ANSI codes, log-spam collapse, safe filler removal outside code
and quotes, exact duplicate paragraphs without constraints). It never
rewrites constraints; run the Hoard Guard on the result anyway.

Usage:
    python3 tg_clean.py context.md
    python3 tg_clean.py context.md --apply --out cleaned.md
    python3 tg_clean.py build.log --json
"""

import argparse
import re
import sys
from typing import Dict, List, Tuple

from tg_common import code_fence_mask, emit_json, preview, read_text
from tg_dupes import find_duplicates
from tg_estimate import tokens as est_tokens

# (pattern, replacement, risk). "safe" items may be auto-applied by --apply.
FILLER_PATTERNS: List[Tuple[str, str, str]] = [
    (r"\b(?:please\s+)?note that\s+", "", "safe"),
    (r"\bI would (?:really )?like (?:for )?you to\s+", "", "safe"),
    (r"\bI want you to\s+", "", "safe"),
    (r"\b(?:could|can|would) you (?:please\s+)?(?=\w)", "", "review"),
    (r"\bin order to\b", "to", "safe"),
    (r"\bdue to the fact that\b", "because", "safe"),
    (r"\bat this point in time\b", "now", "safe"),
    (r"\bfor the purpose of\b", "for", "safe"),
    (r"\bin the event that\b", "if", "safe"),
    (r"\bwith (?:regard|regards|respect) to\b", "about", "safe"),
    (r"\ba (?:large|great) number of\b", "many", "safe"),
    (r"\bthe majority of\b", "most", "safe"),
    (r"\bis able to\b", "can", "safe"),
    (r"\bit is (?:very |really |extremely )?important (?:to note )?that\s+", "", "review"),
    (r"\bas an AI(?: language model)?,?\s*", "", "safe"),
    (r"\bI hope (?:this|that|it|all of this|this all) (?:helps|makes sense)[.!]?", "", "safe"),
    (r"\b(?:thank you|thanks)(?: so much| very much)?(?: in advance)?[.!]*", "", "safe"),
    (r"\b(?:please )?let me know if you have any (?:other |further )?questions[.!]?", "", "safe"),
    (r"\b(?:basically|actually|literally|essentially)\b,?\s*", "", "review"),
    (r"\b(?:very|really|quite|extremely)\s+(?=\w)", "", "review"),
    (r"\bkindly\s+", "", "safe"),
    (r"\bfeel free to\s+", "", "review"),
    (r"\bmake sure (?:that )?(?:you )?", "ensure you ", "review"),
]
_FILLER_RE = [(re.compile(p, re.I), r, risk) for p, r, risk in FILLER_PATTERNS]

_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_BLOB_RE = re.compile(r"(?:[A-Za-z0-9+/]{120,}={0,2})|(?:\b[0-9a-fA-F]{64,}\b)")
_TEMPLATE_SUBS = [
    (re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<ts>"),
    (re.compile(r"\b\d{2}:\d{2}:\d{2}(?:[.,]\d+)?"), "<time>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b|\b[0-9a-fA-F]{8,}\b"), "<hex>"),
    (re.compile(r"\d+"), "<n>"),
]
_QUOTE_OR_CODE_RE = re.compile(r"`[^`]*`|\"[^\"]*\"")


OMISSION_MARKER_RE = re.compile(r"\[\.\.\. \d+ similar lines omitted by TokenGoblin \.\.\.\]")


def _template(line: str) -> str:
    t = line.strip()
    for rx, repl in _TEMPLATE_SUBS:
        t = rx.sub(repl, t)
    return t


def _log_runs(lines: List[str], min_run: int = 5) -> List[Tuple[int, int]]:
    """Return (start, end) index pairs (inclusive) of near-identical line runs."""
    runs, i = [], 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        tmpl = _template(lines[i])
        j = i
        while j + 1 < len(lines) and lines[j + 1].strip() and _template(lines[j + 1]) == tmpl:
            j += 1
        if j - i + 1 >= min_run:
            runs.append((i, j))
        i = j + 1
    return runs


def _filler_hits(line: str) -> List[Tuple[str, str, str]]:
    """Find filler in a line, ignoring text inside quotes or backticks."""
    masked = _QUOTE_OR_CODE_RE.sub(lambda m: "\0" * len(m.group()), line)
    hits = []
    for rx, repl, risk in _FILLER_RE:
        for m in rx.finditer(masked):
            hits.append((line[m.start():m.end()], repl, risk))
    return hits


def scan(text: str) -> Dict:
    lines = text.splitlines()
    mask = code_fence_mask(text)
    findings: List[Dict] = []

    # Filler (prose only)
    filler_by_phrase: Dict[str, Dict] = {}
    for idx, line in enumerate(lines):
        if mask[idx]:
            continue
        for phrase, repl, risk in _filler_hits(line):
            key = phrase.lower().strip()
            item = filler_by_phrase.setdefault(key, {
                "type": "filler", "phrase": phrase.strip(), "replacement": repl,
                "lines": [], "risk": risk,
            })
            item["lines"].append(idx + 1)
    for item in filler_by_phrase.values():
        saved = max(0, est_tokens(item["phrase"]) - (est_tokens(item["replacement"]) if item["replacement"] else 0))
        item["est_tokens_recoverable"] = saved * len(item["lines"])
        item["advice"] = ("Replace with “{}”".format(item["replacement"]) if item["replacement"]
                          else "Remove; it adds no instruction.")
        if item["risk"] == "review":
            item["advice"] += " Check it is not carrying emphasis the user wants."
        findings.append(item)

    # Log spam
    for start, end in _log_runs(lines):
        block = "\n".join(lines[start:end + 1])
        count = end - start + 1
        keep = est_tokens(lines[start]) + est_tokens(lines[end]) + 12
        findings.append({
            "type": "log_spam",
            "lines": [start + 1, end + 1],
            "count": count,
            "sample": preview(lines[start]),
            "est_tokens_recoverable": max(0, est_tokens(block) - keep),
            "risk": "safe",
            "advice": "{} near-identical lines: keep the first and last, note the count.".format(count),
        })

    # Blobs and minified lines
    for idx, line in enumerate(lines):
        for m in _BLOB_RE.finditer(line):
            findings.append({
                "type": "blob",
                "lines": [idx + 1],
                "sample": preview(m.group(), 40),
                "est_tokens_recoverable": est_tokens(m.group()),
                "risk": "review",
                "advice": "Encoded data is expensive and unreadable to Claude; replace with a short description.",
            })
        if len(line) > 800 and line.count(" ") < len(line) / 40:
            findings.append({
                "type": "minified_line",
                "lines": [idx + 1],
                "sample": preview(line, 40),
                "est_tokens_recoverable": est_tokens(line),
                "risk": "review",
                "advice": "Very long line with almost no spaces (minified/generated). Send the source or a summary instead.",
            })

    # Terminal and whitespace noise
    ansi = len(_ANSI_RE.findall(text))
    if ansi:
        findings.append({"type": "ansi_codes", "lines": [], "count": ansi,
                         "est_tokens_recoverable": ansi * 3, "risk": "safe",
                         "advice": "Strip terminal color codes."})
    blank_runs = len(re.findall(r"\n[ \t]*\n(?:[ \t]*\n)+", text))
    trailing = sum(1 for ln in lines if ln != ln.rstrip())
    if blank_runs or trailing > 3:
        findings.append({"type": "whitespace", "lines": [], "count": blank_runs + trailing,
                         "est_tokens_recoverable": blank_runs + trailing // 4, "risk": "safe",
                         "advice": "Collapse 3+ blank lines and strip trailing spaces."})

    # Duplicates and conflicts
    dup = find_duplicates(text)
    for f in dup["findings"]:
        f = dict(f)
        f["est_tokens_recoverable"] = f.pop("est_tokens_wasted")
        findings.append(f)

    total = est_tokens(text)
    recoverable_safe = sum(f["est_tokens_recoverable"] for f in findings if f["risk"] == "safe")
    recoverable_all = sum(f["est_tokens_recoverable"] for f in findings if f["risk"] != "conflict")
    order = {"conflict": 0, "review": 1, "safe": 2}
    findings.sort(key=lambda f: (order.get(f["risk"], 3), -f["est_tokens_recoverable"]))
    return {
        "est_total_tokens": total,
        "est_recoverable_safe": recoverable_safe,
        "est_recoverable_with_review": recoverable_all,
        "conflicts": dup["conflicts"],
        "findings": findings,
    }


def apply_safe(text: str) -> str:
    """Apply only mechanical, low-risk fixes. Code fences are left untouched
    except for ANSI codes and trailing whitespace."""
    text = _ANSI_RE.sub("", text)
    lines = [ln.rstrip() for ln in text.splitlines()]

    # Collapse log spam
    out: List[str] = []
    runs = {s: e for s, e in _log_runs(lines)}
    i = 0
    while i < len(lines):
        if i in runs:
            e = runs[i]
            out.append(lines[i])
            out.append("[... {} similar lines omitted by TokenGoblin ...]".format(e - i - 1))
            out.append(lines[e])
            i = e + 1
            continue
        out.append(lines[i])
        i += 1
    lines = out

    # Safe filler removal outside code fences, quotes and backticks
    mask = code_fence_mask("\n".join(lines))
    cleaned = []
    for idx, line in enumerate(lines):
        if not mask[idx] and line.strip():
            line = _apply_filler(line)
        cleaned.append(line)

    # Drop exact duplicate paragraphs that carry no constraint
    from tg_protect import is_protected
    result, seen = [], set()
    for para in "\n".join(cleaned).split("\n\n"):
        key = " ".join(para.split()).lower()
        if key and key in seen and not is_protected(para) and "```" not in para:
            continue
        seen.add(key)
        result.append(para)
    joined = "\n\n".join(result)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip() + "\n"


def _apply_filler(line: str) -> str:
    original = line
    protected_spans = [m.span() for m in _QUOTE_OR_CODE_RE.finditer(line)]
    for rx, repl, risk in _FILLER_RE:
        if risk != "safe":
            continue

        def sub(m, repl=repl):
            if any(s <= m.start() < e for s, e in protected_spans):
                return m.group()
            return repl
        line = rx.sub(sub, line)
        protected_spans = [m.span() for m in _QUOTE_OR_CODE_RE.finditer(line)]
    if line == original:
        return line
    indent = re.match(r"\s*", original).group()
    line = indent + re.sub(r"[ \t]{2,}", " ", line.strip())
    # Re-capitalize sentence starts that lost their first words.
    line = re.sub(r"(^\s*(?:[-*+]|\d+[.)])?\s*|[.!?]\s+)([a-z])",
                  lambda m: m.group(1) + m.group(2).upper(), line)
    return line


def format_report(result: Dict) -> str:
    out = ["\U0001FA99 TokenGoblin · Context Cleaner",
           "Input: ~{:,} tokens (estimate). Recoverable: ~{:,} safely, up to ~{:,} after review. "
           "Conflicts: {}.".format(result["est_total_tokens"], result["est_recoverable_safe"],
                                   result["est_recoverable_with_review"], result["conflicts"])]
    for f in result["findings"]:
        label = {"conflict": "CONFLICT", "review": "REVIEW", "safe": "SAFE"}[f["risk"]]
        where = ""
        if f.get("lines"):
            where = " (line{} {})".format("s" if len(f["lines"]) > 1 else "",
                                         ", ".join(str(x) for x in f["lines"][:8]))
        head = f.get("phrase") or f.get("text") or f.get("sample") or ""
        out.append("\n[{}] {}{} ~{} tokens".format(label, f["type"], where, f["est_tokens_recoverable"]))
        if head:
            out.append("   “{}”".format(preview(head, 80)))
        if f.get("other"):
            out.append("   “{}”".format(f["other"]))
        out.append("   → {}".format(f["advice"]))
    if not result["findings"]:
        out.append("Nothing to clean. This context is already lean.")
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="goblin clean", description="Find (and optionally remove) token waste in context.")
    p.add_argument("file", nargs="?", default="-")
    p.add_argument("--apply", action="store_true", help="write a cleaned copy using only safe fixes")
    p.add_argument("--out", help="where to write the cleaned copy (default: stdout)")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    text = read_text(args.file)

    if args.apply:
        cleaned = apply_safe(text)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(cleaned)
            print("Cleaned copy written to {} (~{:,} → ~{:,} tokens, estimate). "
                  "Run `goblin guard` on it before use.".format(
                      args.out, est_tokens(text), est_tokens(cleaned)), file=sys.stderr)
        else:
            sys.stdout.write(cleaned)
        return 0

    result = scan(text)
    if args.json:
        emit_json(result)
    else:
        print(format_report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
