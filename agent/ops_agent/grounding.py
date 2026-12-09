"""Evidence grounding: a quote counts only if it literally appears in the file it cites.

This is the hallucination guardrail shared by the LLM validator and the evals. A quote may join
verbatim fragments with '...'; every fragment must be found. Matching ignores markdown emphasis,
quote style, whitespace and case, nothing else.
"""

from __future__ import annotations

import re

_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…)\s*")


def normalize(text: str) -> str:
    text = re.sub(r"[`*]", "", text)
    text = text.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"}))
    return re.sub(r"\s+", " ", text).strip().lower()


def is_grounded(quote: str, source_text: str | None) -> bool:
    if not source_text or not quote.strip():
        return False
    haystack = normalize(source_text)
    fragments = [normalize(f).strip(" .") for f in _ELLIPSIS.split(quote)]
    fragments = [f for f in fragments if f]
    return bool(fragments) and all(f in haystack for f in fragments)
