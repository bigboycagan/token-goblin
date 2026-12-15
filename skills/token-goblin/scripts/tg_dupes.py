#!/usr/bin/env python3
"""TokenGoblin Duplicate Detector.

Finds repeated and near-repeated instructions, sentences and paragraphs, and
flags near-duplicates that DISAGREE (different numbers or negation), which are
usually conflicting instructions rather than harmless repetition.

Never deletes anything by itself. Each finding says whether it is safe to
collapse or needs review because it contains a constraint.

Usage:
    python3 tg_dupes.py prompt.md
    python3 tg_dupes.py prompt.md --threshold 0.7 --json
"""

import argparse
import re
import sys
from collections import defaultdict
from typing import Dict, List

from tg_common import code_fence_mask, emit_json, preview, read_text, stem
from tg_estimate import tokens as est_tokens
from tg_protect import NEGATION_RE, is_protected

_BULLET_RE = re.compile(r"^\s*(?:[-*+•>]|\d+[.)]|#+)\s*")
_NUM_RE = re.compile(r"\d[\d,.]*")
MIN_WORDS = 4
# Ignored when comparing sentences for conflicts, so "always X" vs "never X"
# and "under 200 words" vs "under 300 words" are recognised as the same topic.
_POLARITY_WORDS = {"not", "never", "no", "don't", "dont", "do", "always", "must",
                   "should", "avoid", "never", "can't", "cannot", "allow", "deny",
                   "enable", "disable", "include", "exclude"}


def _normalize(text: str) -> str:
    t = _BULLET_RE.sub("", text).lower()
    t = re.sub(r"[^\w\s%$]", " ", t)
    return " ".join(stem(w) for w in t.split())


def _units(text: str) -> List[Dict]:
    """Sentence-level units outside code fences."""
    mask = code_fence_mask(text)
    units = []
    split_re = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'`(])")
    for idx, line in enumerate(text.splitlines()):
        if mask[idx] if idx < len(mask) else False:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        for sent in split_re.split(stripped):
            norm = _normalize(sent)
            wset = set(norm.split())
            if len(wset) >= MIN_WORDS:
                core = {w for w in wset if not w[0].isdigit() and w not in _POLARITY_WORDS}
                units.append({"line": idx + 1, "text": sent.strip(), "norm": norm,
                              "words": wset, "core": core})
    return units


def _paragraphs(text: str) -> List[Dict]:
    paras, buf, start = [], [], None
    mask = code_fence_mask(text)
    for idx, line in enumerate(text.splitlines()):
        if line.strip() and not mask[idx]:
            if start is None:
                start = idx + 1
            buf.append(line)
        else:
            if buf:
                paras.append({"line": start, "text": "\n".join(buf)})
            buf, start = [], None
    if buf:
        paras.append({"line": start, "text": "\n".join(buf)})
    out = []
    for p in paras:
        norm = _normalize(p["text"])
        if len(norm.split()) >= 15:
            p["norm"] = norm
            out.append(p)
    return out


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _conflict_reason(a: str, b: str) -> str:
    nums_a, nums_b = set(_NUM_RE.findall(a)), set(_NUM_RE.findall(b))
    if nums_a != nums_b and (nums_a or nums_b):
        return "different numbers ({} vs {})".format(
            ", ".join(sorted(nums_a)) or "none", ", ".join(sorted(nums_b)) or "none")
    if bool(NEGATION_RE.search(a)) != bool(NEGATION_RE.search(b)):
        return "one says no/never/don't and the other does not"
    opposites = [("always", "never"), ("must", "must not"), ("enable", "disable"),
                 ("include", "exclude"), ("allow", "deny"), ("short", "long"),
                 ("formal", "casual"), ("json", "markdown"), ("yaml", "json")]
    la, lb = a.lower(), b.lower()
    for x, y in opposites:
        if (x in la and y in lb and y not in la) or (y in la and x in lb and x not in la):
            return "opposite terms ({} / {})".format(x, y)
    return ""


def find_duplicates(text: str, threshold: float = 0.75) -> Dict:
    units = _units(text)
    findings: List[Dict] = []

    # Exact duplicates (after normalization)
    groups = defaultdict(list)
    for u in units:
        groups[u["norm"]].append(u)
    exact_norms = set()
    for norm, members in groups.items():
        if len(members) < 2:
            continue
        exact_norms.add(norm)
        unit_tokens = est_tokens(members[0]["text"])
        protected = any(is_protected(m["text"]) for m in members)
        findings.append({
            "type": "exact_duplicate",
            "lines": [m["line"] for m in members],
            "count": len(members),
            "text": preview(members[0]["text"]),
            "est_tokens_wasted": unit_tokens * (len(members) - 1),
            "risk": "review" if protected else "safe",
            "advice": ("Contains a constraint: keep ONE copy in the most relevant place."
                       if protected else "Safe to keep a single copy."),
        })

    # Near duplicates via inverted index (avoids comparing every pair)
    index = defaultdict(list)
    for i, u in enumerate(units):
        for w in u["words"]:
            index[w].append(i)
    max_df = max(3, int(len(units) * 0.3))
    seen_pairs = set()
    for i, u in enumerate(units):
        cands = set()
        for w in u["words"]:
            posting = index[w]
            if len(posting) <= max_df:
                cands.update(j for j in posting if j > i)
        for j in sorted(cands):
            v = units[j]
            if u["norm"] == v["norm"] or (i, j) in seen_pairs:
                continue
            small, big = sorted((len(u["words"]), len(v["words"])))
            if small / big < 0.5:
                continue
            sim = _jaccard(u["words"], v["words"])
            core_sim = _jaccard(u["core"], v["core"])
            conflict = _conflict_reason(u["text"], v["text"]) if core_sim >= threshold else ""
            if sim < threshold and not conflict:
                continue
            seen_pairs.add((i, j))
            only_a = sorted(u["words"] - v["words"])[:6]
            only_b = sorted(v["words"] - u["words"])[:6]
            protected = is_protected(u["text"]) or is_protected(v["text"])
            findings.append({
                "type": "conflict" if conflict else "near_duplicate",
                "lines": [u["line"], v["line"]],
                "similarity": round(sim, 2),
                "text": preview(u["text"]),
                "other": preview(v["text"]),
                "differs_by": {"only_first": only_a, "only_second": only_b},
                "reason": conflict,
                "est_tokens_wasted": 0 if conflict else min(est_tokens(u["text"]), est_tokens(v["text"])),
                "risk": "conflict" if conflict else ("review" if protected else "safe"),
                "advice": ("These instructions disagree ({}). Ask which one is correct; do not guess."
                           .format(conflict) if conflict else
                           "Merge into one sentence that keeps every detail from both."),
            })

    # Repeated paragraphs (catches pasted-twice blocks)
    paras = _paragraphs(text)
    for i in range(len(paras)):
        for j in range(i + 1, len(paras)):
            a, b = paras[i], paras[j]
            if a["norm"] in exact_norms:
                continue
            sim = _jaccard(set(a["norm"].split()), set(b["norm"].split()))
            if sim >= max(threshold, 0.85):
                findings.append({
                    "type": "repeated_block",
                    "lines": [a["line"], b["line"]],
                    "similarity": round(sim, 2),
                    "text": preview(a["text"]),
                    "est_tokens_wasted": min(est_tokens(a["text"]), est_tokens(b["text"])),
                    "risk": "review" if (is_protected(a["text"]) or is_protected(b["text"])) else "safe",
                    "advice": "The same block appears twice; keep the more complete copy.",
                })

    findings.sort(key=lambda f: ({"conflict": 0, "review": 1, "safe": 2}[f["risk"]], -f["est_tokens_wasted"]))
    return {
        "units_checked": len(units),
        "findings": findings,
        "est_tokens_wasted": sum(f["est_tokens_wasted"] for f in findings),
        "conflicts": sum(1 for f in findings if f["risk"] == "conflict"),
    }


def format_report(result: Dict) -> str:
    out = ["\U0001FA99 TokenGoblin · Duplicate Detector",
           "Checked {} sentences. {} findings, {} conflicts, ~{:,} tokens repeated (estimate).".format(
               result["units_checked"], len(result["findings"]), result["conflicts"],
               result["est_tokens_wasted"])]
    for f in result["findings"]:
        lines = ", ".join(str(x) for x in f["lines"])
        label = {"conflict": "CONFLICT", "review": "REVIEW", "safe": "SAFE"}[f["risk"]]
        out.append("\n[{}] {} (lines {}) ~{} tokens".format(label, f["type"], lines, f["est_tokens_wasted"]))
        out.append("   “{}”".format(f["text"]))
        if f.get("other"):
            out.append("   “{}”".format(f["other"]))
        if f.get("reason"):
            out.append("   Why flagged: {}".format(f["reason"]))
        out.append("   → {}".format(f["advice"]))
    if not result["findings"]:
        out.append("No repeated instructions found. Nice and lean.")
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="goblin dupes", description="Detect repeated, near-repeated and conflicting instructions.")
    p.add_argument("file", nargs="?", default="-", help="text file ('-' for stdin)")
    p.add_argument("--threshold", type=float, default=0.75, help="near-duplicate similarity 0-1 (default 0.75)")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    result = find_duplicates(read_text(args.file), args.threshold)
    if args.json:
        emit_json(result)
    else:
        print(format_report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
