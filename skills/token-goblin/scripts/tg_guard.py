#!/usr/bin/env python3
"""TokenGoblin Hoard Guard: verify that an optimized text kept what matters.

Compares an ORIGINAL text with an OPTIMIZED (or summarized) version and
reports anything important that went missing:

  * missing atoms      - numbers, versions, paths, URLs, identifiers, flags,
                         env vars, quoted strings, inline code
  * dropped constraints - constraint / security sentences whose key words no
                         longer appear anywhere in the optimized text
  * negation flips     - a constraint that said "never/don't/no" now matches a
                         sentence with no negation (meaning may be inverted)

Verdicts:
  PASS    nothing important detected as lost
  REVIEW  something may have been weakened; a human/Claude should check
  FAIL    a protected item was lost or a negation was dropped

Exit codes: 0 = PASS or REVIEW, 1 = FAIL (with --strict, REVIEW also exits 1),
2 = usage error.

The guard is deliberately conservative: it can raise false alarms, and it
cannot prove meaning is preserved. It catches the common, costly mistakes.

Usage:
    python3 tg_guard.py original.md optimized.md
    python3 tg_guard.py original.md optimized.md --json
    python3 tg_guard.py original.md optimized.md --allow "Python 3.8"
"""

import argparse
import re
import sys
from typing import Dict, List, Sequence

from tg_common import content_words, emit_json, preview, read_text, split_sentences
from tg_protect import (
    classify_sentence,
    extract_atoms,
    extract_protected_sentences,
    has_negation,
)

KEPT_SENTENCE_COVERAGE = 0.6   # best single sentence covers this share of key words
KEPT_GLOBAL_COVERAGE = 0.8     # or the whole text covers this share (restructured)
_CRITICAL_ATOMS = {"url", "path", "env_or_const", "cli_flag", "inline_code", "quoted", "version"}


def _atom_present(atom: Dict, optimized: str, optimized_lower: str) -> bool:
    value = atom["value"]
    if value in optimized:
        return True
    kind = atom["kind"]
    if kind == "number":
        digits = re.sub(r"[^\d.]", "", value.replace(",", "")).strip(".")
        if not digits:
            return False
        haystack = optimized.replace(",", "")
        return re.search(r"(?<![\d.])" + re.escape(digits) + r"(?![\d])", haystack) is not None
    if kind in ("quoted", "inline_code"):
        return value.lower() in optimized_lower
    if kind == "url":
        return value.rstrip("/") in optimized
    return False


_MARKER_RE = re.compile(
    r"\b(?:must(?:n't| not)?|never|always|only|do not|don't|should(?:n't| not)?|cannot|can't|"
    r"not|no|avoid|ensure|required?|at most|at least|no more than|exactly|without)\b", re.I)


def focus_words(sentence: str, n: int = 4) -> List[str]:
    """The content words right after the first rule marker: the action the
    rule is about ("never *log* the *password*")."""
    m = _MARKER_RE.search(sentence)
    tail = sentence[m.end():] if m else sentence
    words = []
    for w in content_words(tail):
        if w not in words:
            words.append(w)
        if len(words) >= n:
            break
    return words


def _key_set(sentence: str) -> List[str]:
    seen = []
    for w in content_words(sentence):
        if w not in seen:
            seen.append(w)
    return seen


def verify(original: str, optimized: str, allow: Sequence[str] = ()) -> Dict:
    """Run every check and return a structured result."""
    allow_lower = [a.lower() for a in allow]

    def allowed(text: str) -> bool:
        # Matches either way: --allow "Python 3.8" covers the atom "3.8" and
        # any sentence that contains "python 3.8".
        tl = text.lower().strip()
        return any(a and (a in tl or (len(tl) >= 2 and tl in a)) for a in allow_lower)

    findings: List[Dict] = []
    opt_lower = optimized.lower()

    # 1. Atoms
    atoms = extract_atoms(original)
    protected = extract_protected_sentences(original)
    protected_lines = {p["line"] for p in protected}
    # Lines collapsed by `goblin clean --apply` (log spam) are summarized by
    # an omission marker; atoms that only varied inside such a run are
    # reported once as info instead of as losses.
    from tg_clean import OMISSION_MARKER_RE, _template
    orig_lines = original.splitlines()
    collapsed_templates = set()
    if OMISSION_MARKER_RE.search(optimized):
        collapsed_templates = {_template(ln) for ln in optimized.splitlines() if ln.strip()}
    collapsed_hits = 0
    for atom in atoms:
        if allowed(atom["value"]) or _atom_present(atom, optimized, opt_lower):
            continue
        src = orig_lines[atom["line"] - 1] if atom["line"] - 1 < len(orig_lines) else ""
        if collapsed_templates and _template(src) in collapsed_templates:
            collapsed_hits += 1
            continue
        in_protected = atom["line"] in protected_lines
        severity = "critical" if (in_protected or atom["kind"] in _CRITICAL_ATOMS) else "warning"
        findings.append({
            "type": "missing_atom",
            "severity": severity,
            "kind": atom["kind"],
            "value": atom["value"],
            "line": atom["line"],
            "message": "{} `{}` (line {}) is not in the optimized text".format(
                atom["kind"].replace("_", " "), atom["value"], atom["line"]),
        })

    # 2. Constraints and negations
    opt_sentences = [(ln, s, set(_key_set(s))) for ln, s in split_sentences(optimized)]
    opt_all_words = set(content_words(optimized))
    for item in protected:
        sent = item["text"]
        if allowed(sent):
            continue
        keys = _key_set(sent)
        if not keys:
            continue
        best_cov, best = 0.0, None
        for ln, s, kw in opt_sentences:
            cov = sum(1 for k in keys if k in kw) / len(keys)
            if cov > best_cov:
                best_cov, best = cov, (ln, s)
        global_cov = sum(1 for k in keys if k in opt_all_words) / len(keys)
        is_security = "security" in item["tags"]
        orig_negated = "negation" in item["tags"]

        # Focus check: one optimized sentence holds every focus word of the
        # rule (and, for negated rules, also a negation).
        focus = focus_words(sent)
        focus_hit = None
        if focus:
            for ln, s, kw in opt_sentences:
                if all(f in kw for f in focus):
                    if not orig_negated or has_negation(s) or _negation_nearby(optimized, ln):
                        focus_hit = (ln, s)
                        break
                    if focus_hit is None:
                        best, best_cov = (ln, s), max(best_cov, KEPT_SENTENCE_COVERAGE)
        if focus_hit is not None:
            continue

        if best_cov >= KEPT_SENTENCE_COVERAGE or global_cov >= KEPT_GLOBAL_COVERAGE:
            if orig_negated and best is not None and best_cov >= KEPT_SENTENCE_COVERAGE \
                    and not has_negation(best[1]) and not _negation_nearby(optimized, best[0]):
                findings.append({
                    "type": "negation_flip",
                    "severity": "critical",
                    "line": item["line"],
                    "original": sent,
                    "optimized": best[1],
                    "message": "Original says \"{}\" but the closest optimized sentence has no "
                               "negation: \"{}\". Meaning may be inverted.".format(
                                   preview(sent, 70), preview(best[1], 70)),
                })
            elif best_cov < KEPT_SENTENCE_COVERAGE:
                findings.append({
                    "type": "constraint_restructured",
                    "severity": "info",
                    "line": item["line"],
                    "original": sent,
                    "coverage": round(global_cov, 2),
                    "message": "Constraint seems preserved but spread across sentences: \"{}\"".format(
                        preview(sent, 80)),
                })
            continue

        if "emphasis_only" in item["tags"] and not is_security:
            severity = "info"   # e.g. "It is very important that you..." (emphasis, not a rule)
        else:
            severity = "critical" if (is_security or orig_negated or global_cov < 0.4) else "warning"
        findings.append({
            "type": "dropped_constraint",
            "severity": severity,
            "line": item["line"],
            "original": sent,
            "coverage": round(max(best_cov, global_cov), 2),
            "message": ("Emphasis-only sentence removed (usually fine): \"{}\"".format(preview(sent, 90))
                        if severity == "info" else
                        "Constraint may be lost (line {}, {:.0%} of its key words survive): \"{}\"".format(
                            item["line"], max(best_cov, global_cov), preview(sent, 90))),
        })

    if collapsed_hits:
        findings.append({
            "type": "collapsed_repetition",
            "severity": "info",
            "count": collapsed_hits,
            "message": "{} varying values inside collapsed repetitive lines (log spam) were "
                       "summarized by an omission marker.".format(collapsed_hits),
        })

    criticals = sum(1 for f in findings if f["severity"] == "critical")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    verdict = "FAIL" if criticals else ("REVIEW" if warnings else "PASS")
    return {
        "verdict": verdict,
        "critical": criticals,
        "warnings": warnings,
        "checked": {"atoms": len(atoms), "protected_sentences": len(protected)},
        "findings": findings,
    }


def _negation_nearby(text: str, line_no: int) -> bool:
    """Accept negations expressed in a heading/lead-in line just above,
    e.g. "Never:" followed by a bullet list."""
    lines = text.splitlines()
    for idx in range(max(0, line_no - 4), line_no - 1):
        candidate = lines[idx].strip()
        if candidate.endswith(":") and has_negation(candidate):
            return True
    return False


def format_report(result: Dict, limit: int = 25) -> str:
    icon = {"PASS": "✅", "REVIEW": "⚠️", "FAIL": "❌"}[result["verdict"]]
    out = ["\U0001FA99 TokenGoblin · Hoard Guard",
           "{} Verdict: {}  ({} critical, {} warnings; checked {} atoms, {} protected sentences)".format(
               icon, result["verdict"], result["critical"], result["warnings"],
               result["checked"]["atoms"], result["checked"]["protected_sentences"])]
    order = {"critical": 0, "warning": 1, "info": 2}
    ordered = sorted(result["findings"], key=lambda x: (order[x["severity"]], x.get("line", 0)))
    for f in ordered[:limit]:
        out.append("  [{}] {}: {}".format(f["severity"].upper(), f["type"], f["message"]))
    if len(ordered) > limit:
        out.append("  ... {} more findings (use --json or --limit to see all)".format(len(ordered) - limit))
    if result["verdict"] == "PASS":
        out.append("  The hoard is intact: no protected item detected as lost.")
    elif result["verdict"] == "FAIL":
        out.append("  Restore the items above (or confirm removal with --allow) before using the optimized text.")
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="goblin guard", description=__doc__.split("\n\n")[0])
    p.add_argument("original", help="original text file ('-' for stdin)")
    p.add_argument("optimized", help="optimized / summarized text file")
    p.add_argument("--allow", action="append", default=[],
                   help="text the user explicitly agreed may be removed (repeatable)")
    p.add_argument("--strict", action="store_true", help="exit 1 on REVIEW as well as FAIL")
    p.add_argument("--limit", type=int, default=25, help="max findings to print (text mode)")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)

    result = verify(read_text(args.original), read_text(args.optimized), args.allow)
    if args.json:
        emit_json(result)
    else:
        print(format_report(result, args.limit))
    if result["verdict"] == "FAIL" or (args.strict and result["verdict"] == "REVIEW"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
