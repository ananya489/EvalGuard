"""Deterministic answer-comparison metrics.

Normalization follows the widely used SQuAD convention: lowercase,
remove punctuation and the articles a/an/the, and collapse whitespace.
"""

import math
import re
import string

from collections import Counter
from collections.abc import Sequence


_ARTICLES = re.compile(r"\b(a|an|the)\b")
_PUNCTUATION = str.maketrans("", "", string.punctuation)


def normalize_answer(text: str) -> str:

    text = text.lower()
    text = text.translate(_PUNCTUATION)
    text = _ARTICLES.sub(" ", text)

    return " ".join(text.split())


def tokenize(text: str) -> list[str]:

    return normalize_answer(text).split()


def exact_match(prediction: str, reference: str) -> float:
    """1.0 when the normalized answers are identical, else 0.0."""

    return float(normalize_answer(prediction) == normalize_answer(reference))


def token_f1(prediction: str, reference: str) -> tuple[float, float, float]:
    """Return (f1, precision, recall) over normalized token bags."""

    predicted = tokenize(prediction)
    expected = tokenize(reference)

    if not predicted and not expected:
        return 1.0, 1.0, 1.0

    if not predicted or not expected:
        return 0.0, 0.0, 0.0

    overlap = sum((Counter(predicted) & Counter(expected)).values())

    if overlap == 0:
        return 0.0, 0.0, 0.0

    precision = overlap / len(predicted)
    recall = overlap / len(expected)
    f1 = 2 * precision * recall / (precision + recall)

    return f1, precision, recall


def cosine_similarity(
    first: Sequence[float],
    second: Sequence[float],
) -> float:
    """Raw cosine similarity in [-1, 1]."""

    if len(first) != len(second) or not first:
        raise ValueError("Embeddings must be non-empty and equal length")

    dot = sum(a * b for a, b in zip(first, second))
    norm = math.sqrt(sum(a * a for a in first)) * math.sqrt(
        sum(b * b for b in second)
    )

    if norm == 0 or not math.isfinite(norm):
        raise ValueError("Embeddings must have a non-zero finite norm")

    return max(-1.0, min(1.0, dot / norm))


def similarity_score(cosine: float) -> float:
    """Map cosine similarity to a 0..1 score (negative values become 0)."""

    return max(0.0, min(1.0, cosine))
