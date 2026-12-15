#!/usr/bin/env python3
"""TokenGoblin Hoard Ledger: the facts a summary must keep.

Before summarizing a long conversation or technical document, extract a
deterministic ledger of items that must survive compression:

  * constraints and security requirements
  * decisions ("we decided", "agreed", "going with")
  * open questions, TODOs and blockers
  * errors and failures
  * exact atoms: numbers, versions, paths, URLs, identifiers, flags

Claude writes the summary around this ledger, then `--check` verifies the
summary against it (using the Hoard Guard).

Usage:
    python3 tg_ledger.py conversation.md                 # print ledger
    python3 tg_ledger.py conversation.md --json
    python3 tg_ledger.py conversation.md --check summary.md
"""

import argparse
import re
import sys
from typing import Dict, List

from tg_common import emit_json, preview, read_text, split_sentences
from tg_estimate import tokens as est_tokens
from tg_guard import format_report, verify
from tg_protect import classify_sentence, extract_atoms

DECISION_RE = re.compile(
    r"\b(decided|decision|agreed|agree on|we(?:'ll| will) (?:go with|use)|going with|"
    r"chose|chosen|settled on|final(?:ized)?:|approved|let's go with|we'll keep|"
    r"conclusion|resolved)\b", re.I)
QUESTION_RE = re.compile(r"(\?\s*$)|\b(TODO|TBD|FIXME|open question|unresolved|"
                         r"pending|blocked|blocker|need to (?:check|confirm|decide)|follow[- ]up)\b", re.I)
ERROR_RE = re.compile(r"\b(error|exception|traceback|failed|failure|crash(?:ed)?|panic|"
                      r"exit code [1-9]\d*|segfault|timeout|timed out|regression|bug)\b", re.I)
SPEAKER_RE = re.compile(r"^\s*(user|human|assistant|claude|ai|system|me|you)\s*:", re.I)


def build_ledger(text: str) -> Dict:
    ledger = {"constraints": [], "decisions": [], "open_items": [], "errors": [], "atoms": []}
    seen = set()
    for line_no, sent in split_sentences(text):
        clean = SPEAKER_RE.sub("", sent).strip()
        if not clean or clean.lower() in seen:
            continue
        tags = classify_sentence(clean)
        item = {"line": line_no, "text": clean}
        bucket = None
        if ("constraint" in tags or "security" in tags) and "emphasis_only" not in tags \
                and not clean.rstrip().endswith("?"):
            bucket = "constraints"
        elif DECISION_RE.search(clean) and len(clean.split()) >= 3:
            bucket = "decisions"
        elif QUESTION_RE.search(clean):
            bucket = "open_items"
        elif ERROR_RE.search(clean):
            bucket = "errors"
        if bucket:
            ledger[bucket].append(item)
            seen.add(clean.lower())
    ledger["atoms"] = extract_atoms(text)
    speakers = {}
    for line in text.splitlines():
        m = SPEAKER_RE.match(line)
        if m:
            speakers[m.group(1).lower()] = speakers.get(m.group(1).lower(), 0) + 1
    ledger["stats"] = {
        "est_tokens": est_tokens(text),
        "turns_by_speaker": speakers,
        "items": sum(len(ledger[k]) for k in ("constraints", "decisions", "open_items", "errors")),
    }
    return ledger


def ledger_text(ledger: Dict) -> str:
    """The ledger as plain text, used as the reference for --check."""
    parts: List[str] = []
    for key in ("constraints", "decisions", "open_items", "errors"):
        parts.extend(i["text"] for i in ledger[key])
    return "\n".join(parts)


def format_ledger(ledger: Dict, max_atoms: int = 40) -> str:
    titles = {"constraints": "Constraints & security (keep verbatim or near-verbatim)",
              "decisions": "Decisions", "open_items": "Open questions / TODOs / blockers",
              "errors": "Errors & failures"}
    out = ["\U0001FA99 TokenGoblin · Hoard Ledger",
           "Source: ~{:,} tokens (estimate), {} ledger items.".format(
               ledger["stats"]["est_tokens"], ledger["stats"]["items"])]
    for key, title in titles.items():
        out.append("\n## {}".format(title))
        if not ledger[key]:
            out.append("- (none found)")
        for item in ledger[key]:
            out.append("- L{}: {}".format(item["line"], preview(item["text"], 140)))
    out.append("\n## Exact values (must appear unchanged in the summary)")
    atoms = ledger["atoms"]
    if not atoms:
        out.append("- (none found)")
    for a in atoms[:max_atoms]:
        out.append("- {}: `{}`".format(a["kind"], a["value"]))
    if len(atoms) > max_atoms:
        out.append("- ... {} more (see --json)".format(len(atoms) - max_atoms))
    return "\n".join(out)


def check_summary(original: str, summary: str) -> Dict:
    ledger = build_ledger(original)
    reference = ledger_text(ledger)
    atom_lines = "\n".join(a["value"] for a in ledger["atoms"])
    return verify(reference + "\n" + atom_lines, summary)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="goblin ledger", description="Extract must-keep facts before summarizing.")
    p.add_argument("file", nargs="?", default="-")
    p.add_argument("--check", metavar="SUMMARY", help="verify a summary against the ledger")
    p.add_argument("--limit", type=int, default=25, help="max findings to print with --check")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    text = read_text(args.file)
    if args.check:
        result = check_summary(text, read_text(args.check))
        if args.json:
            emit_json(result)
        else:
            print(format_report(result, args.limit).replace("Hoard Guard", "Ledger Check"))
        return 1 if result["verdict"] == "FAIL" else 0
    ledger = build_ledger(text)
    if args.json:
        emit_json(ledger)
    else:
        print(format_ledger(ledger))
    return 0


if __name__ == "__main__":
    sys.exit(main())
