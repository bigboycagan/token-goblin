"""Protected-content extraction ("the hoard").

Finds the parts of a text that an optimizer must never silently drop:
constraint sentences, security/safety sentences, negations, and exact
"atoms" such as numbers, versions, file paths, URLs, identifiers, CLI flags,
environment variables, quoted strings and inline code.

Used by tg_guard (verify an optimized version), tg_ledger (summaries) and
tg_dupes / tg_clean (mark findings that need human review).
"""

import re
from typing import Dict, List

from tg_common import split_sentences

CONSTRAINT_RE = re.compile(
    r"(?:^|[,;:(]\s*|\b(?:you|please|and|but|then|so|we|i)\s+)(?:do not|don't)\b|"
    r"\b(must(?:n't| not)?|never|always|shall|"
    r"required?|requires|mandatory|only|at least|at most|no more than|"
    r"no less than|no fewer than|exactly|forbidden|prohibited|avoid|ensure|"
    r"cannot|can't|should(?:n't| not)?|without|under no circumstances|"
    r"strictly|limit(?:ed)? to|maximum|minimum|important|critical|"
    r"warning|caution)\b|"
    r"\b(?:under|below|above|over|within|up to|less than|more than|fewer than)\s+[$\u20ac\u00a3]?\d",
    re.I,
)

SECURITY_RE = re.compile(
    r"\b(passwords?|secrets?|api[ _-]?keys?|credentials?|tokens? (?:leak|secret)|"
    r"auth(?:entication|orization|orize|enticate)?|oauth|jwt|encrypt\w*|decrypt\w*|"
    r"hash(?:ed|ing)?|salt(?:ed)?|pii|personal data|gdpr|hipaa|soc ?2|pci(?:-dss)?|"
    r"sanitiz\w*|escap(?:e|ing)|injection|xss|csrf|ssrf|rce|cors|permissions?|"
    r"privileges?|sudo|root access|production|prod\b|staging|delete|drop table|"
    r"truncate|rm -rf|force[- ]push|backups?|privacy|confidential|license|"
    r"compliance|rate[- ]limit\w*|tls|ssl|firewall|vulnerab\w*|cve-\d+|"
    r"safety|unsafe|destructive|irreversible|rollback|migration)\b",
    re.I,
)

NEGATION_RE = re.compile(
    r"\b(not|never|no|none|nor|neither|cannot|without|avoid|forbidden|"
    r"prohibited|disallow\w*|refuse|except)\b|n't\b",
    re.I,
)

_ATOM_PATTERNS = [
    ("url", re.compile(r"https?://[^\s<>\"'`)\]]+")),
    ("inline_code", re.compile(r"`([^`\n]{1,120})`")),
    ("quoted", re.compile(r"\"([^\"\n]{2,120})\"|“([^”\n]{2,120})”")),
    ("path", re.compile(
        r"(?<![\w/.])(?:~?/)?(?:[\w.-]+/)+[\w.*-]+|"
        r"(?<![\w/.-])[\w*-]+\.(?:py|js|jsx|ts|tsx|json|ya?ml|md|toml|go|rs|java|kt|rb|php|"
        r"cs|cpp|cc|c|h|hpp|sh|bash|sql|css|scss|html|env|txt|cfg|ini|lock|xml|csv|"
        r"ipynb|swift|dart|vue|svelte|tf|proto|graphql)\b")),
    ("env_or_const", re.compile(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b")),
    ("cli_flag", re.compile(r"(?<![\w-])--[a-zA-Z][\w-]+")),
    ("identifier", re.compile(
        r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b|\b[a-z]+[A-Z][A-Za-z0-9]*\b|"
        r"\b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b")),
    ("version", re.compile(r"(?<![:\d.])\bv?\d+\.\d+(?:\.\d+)*(?:[-+][\w.]+)?\b")),
    ("number", re.compile(
        r"(?<![\w.])[$€£]?\d[\d,]*(?:\.\d+)?\s?(?:%|ms|s|sec|secs|seconds|"
        r"min|mins|minutes|h|hrs|hours|days|weeks|kb|mb|gb|tb|px|em|rem|k|"
        r"tokens|chars|characters|words|lines|items|requests|rps|qps|x)?(?![\w.])",
        re.I)),
]

# "1." / "2)" at the start of a line are list markers, not facts.
_LIST_MARKER_RE = re.compile(r"^\s*(?:\d+[.)]|[-*+•])\s+")


def _strip_list_marker(line: str) -> str:
    return _LIST_MARKER_RE.sub("", line, count=1)


def extract_atoms(text: str) -> List[Dict]:
    """Return unique exact-match atoms with their kind and first line number."""
    seen = {}
    covered_spans = []
    lines = text.splitlines()
    for line_no, raw in enumerate(lines, start=1):
        line = _strip_list_marker(raw)
        line_is_rule = bool(CONSTRAINT_RE.search(line))
        covered_spans = []
        for kind, rx in _ATOM_PATTERNS:
            for m in rx.finditer(line):
                value = next((g for g in m.groups() if g), None) if m.groups() else None
                value = (value or m.group()).strip().rstrip(".,;:!?")
                if not value:
                    continue
                start, end = m.span()
                # Skip numbers/versions already inside a URL, path, code, etc.
                if kind not in ("url", "inline_code", "quoted") and any(
                    s <= start and end <= e for s, e in covered_spans
                ):
                    continue
                covered_spans.append((start, end))
                if kind == "number" and len(value.replace(",", "")) <= 1 \
                        and not value.endswith("%") and not line_is_rule:
                    # Outside rules, single digits are too ambiguous to require
                    # verbatim ("1" vs "one"). Inside rules ("max 3 attempts")
                    # they are protected.
                    continue
                key = (kind, value)
                if key not in seen:
                    seen[key] = {"kind": kind, "value": value, "line": line_no}
    return list(seen.values())


EMPHASIS_RE = re.compile(r"\b(?:very |really |extremely )?(important|critical|crucial|warning|caution)\b", re.I)


def classify_sentence(sentence: str) -> List[str]:
    tags = []
    if CONSTRAINT_RE.search(sentence):
        tags.append("constraint")
        if not CONSTRAINT_RE.search(EMPHASIS_RE.sub(" ", sentence)):
            tags.append("emphasis_only")
    if SECURITY_RE.search(sentence):
        tags.append("security")
    if NEGATION_RE.search(sentence):
        tags.append("negation")
    return tags


def extract_protected_sentences(text: str) -> List[Dict]:
    """Sentences that carry constraints or security meaning."""
    out = []
    for line_no, sent in split_sentences(text):
        tags = classify_sentence(sent)
        if "constraint" in tags or "security" in tags:
            out.append({"line": line_no, "text": sent, "tags": tags})
    return out


def is_protected(text: str) -> bool:
    return bool(CONSTRAINT_RE.search(text) or SECURITY_RE.search(text))


def has_negation(text: str) -> bool:
    return bool(NEGATION_RE.search(text))
