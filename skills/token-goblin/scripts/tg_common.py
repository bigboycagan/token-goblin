"""Shared helpers for TokenGoblin scripts.

Standard library only. Python 3.8+.
"""

import json
import re
import sys
from typing import Iterable, List, Optional

VERSION = "1.0.0"

# Words that carry little meaning on their own. Negations and modal
# constraint words are deliberately NOT here: they are handled separately
# because dropping them changes meaning.
STOPWORDS = frozenset(
    """
    a an the and or but if then else of to in on at by for with from into onto
    over under about as is are was were be been being am do does did doing
    have has had having this that these those it its it's i me my we our us
    you your yours he she they them their there here what which who whom whose
    when where why how all any both each few more most other some such own
    same so than too very can will just also please kindly would could should
    may might shall let lets let's get got make made via per etc e.g i.e eg ie
    up out off again further once one two use using used want need like
    really basically actually simply quite rather
    important critical crucial carefully careful extremely
    """.split()
)

CONSTRAINT_MARKERS = frozenset(
    """
    must never always only required require requires mandatory forbidden
    prohibited avoid ensure exactly cannot can't don't do not shall without
    least most limit max min maximum minimum strictly
    """.split()
)

_WORD_RE = re.compile(r"[^\W_]+(?:'[^\W_]+)?", re.UNICODE)


def read_text(path: Optional[str] = None, text: Optional[str] = None) -> str:
    """Return text from an explicit string, a file path, or stdin ('-')."""
    if text is not None:
        return text
    if path in (None, "-"):
        return sys.stdin.read()
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def emit_json(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def stem(word: str) -> str:
    """A deliberately tiny stemmer: enough to match 'tests'/'testing'/'test'."""
    w = word.lower()
    for suffix in ("ing", "ies", "ed", "es", "s"):
        if len(w) > len(suffix) + 3 and w.endswith(suffix):
            if suffix == "ies":
                return w[: -3] + "y"
            return w[: -len(suffix)]
    return w


def words(text: str) -> List[str]:
    return _WORD_RE.findall(text)


def content_words(text: str, extra_stop: Iterable[str] = ()) -> List[str]:
    """Lower-cased, stemmed words that carry meaning."""
    stop = STOPWORDS | CONSTRAINT_MARKERS | frozenset(extra_stop)
    out = []
    for w in words(text):
        lw = w.lower()
        if lw in stop or len(lw) < 2:
            continue
        out.append(stem(lw))
    return out


def split_identifier(name: str) -> List[str]:
    """getUserName / get_user_name / GetUserName -> ['get', 'user', 'name']."""
    parts = re.split(r"[_\-\s./]+", name)
    out: List[str] = []
    for part in parts:
        out.extend(
            p.lower()
            for p in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", part)
            if p
        )
    return out


_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'`(\[])")


def split_sentences(text: str):
    """Yield (line_number, sentence) pairs. Line numbers are 1-based.

    Splits on newlines first, then on sentence punctuation, so bullet lists
    and prose are both handled reasonably.
    """
    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        for sent in _SENT_SPLIT_RE.split(stripped):
            sent = sent.strip()
            if sent:
                yield idx, sent


def code_fence_mask(text: str) -> List[bool]:
    """Return a per-line list: True if the line is inside a ``` fenced block
    (fence lines included)."""
    mask = []
    inside = False
    for line in text.splitlines():
        if line.lstrip().startswith("```") or line.lstrip().startswith("~~~"):
            mask.append(True)
            inside = not inside
            continue
        mask.append(inside)
    return mask


def preview(text: str, width: int = 90) -> str:
    one = " ".join(text.split())
    return one if len(one) <= width else one[: width - 1] + "…"
