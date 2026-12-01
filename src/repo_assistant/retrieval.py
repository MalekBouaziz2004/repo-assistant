"""Simple word overlap and a small BM25 ranker for comparison."""

from collections import Counter
from dataclasses import dataclass
import math
import re
import unicodedata

from .documents import Chunk


@dataclass(frozen=True)
class Hit:
    rank: int
    score: int | float
    chunk: Chunk


def tokens(text: str) -> list[str]:
    """Case-fold, remove accents and split punctuation into word boundaries."""
    normalized = unicodedata.normalize("NFKD", text.casefold())
    without_accents = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.findall(r"[^\W_]+", without_accents, flags=re.UNICODE)


def words(text: str) -> set[str]:
    """Return the distinct normalized words used by the M2/M4 baseline."""
    return set(tokens(text))


def search(question: str, chunks: list[Chunk], limit: int = 3) -> list[Hit]:
    """Rank by the count of unique shared words; break ties by source order."""
    if not question.strip() or not words(question):
        raise ValueError("Bitte eine nicht leere Frage eingeben.")
    if limit < 1:
        raise ValueError("Die Trefferzahl muss größer als 0 sein.")
    query_words = words(question)
    scored = [
        (len(query_words & words(chunk.heading + " " + chunk.text)), chunk)
        for chunk in chunks
    ]
    matched = [(score, chunk) for score, chunk in scored if score > 0]
    matched.sort(key=lambda item: (-item[0], item[1].document_id, item[1].start_line, item[1].chunk_id))
    return [Hit(rank, score, chunk) for rank, (score, chunk) in enumerate(matched[:limit], 1)]


BM25_K1 = 1.5
BM25_B = 0.75


def search_bm25(question: str, chunks: list[Chunk], limit: int = 3,
                k1: float = BM25_K1, b: float = BM25_B) -> list[Hit]:
    """Rank chunks with Okapi BM25 and deterministic source-order tie breaks."""
    if not question.strip() or not words(question):
        raise ValueError("Bitte eine nicht leere Frage eingeben.")
    if limit < 1:
        raise ValueError("Die Trefferzahl muss größer als 0 sein.")
    if k1 <= 0 or not 0 <= b <= 1:
        raise ValueError("BM25 benötigt k1 > 0 und b zwischen 0 und 1.")
    query_terms = words(question)
    token_lists = [tokens(chunk.heading + " " + chunk.text) for chunk in chunks]
    frequencies = [Counter(terms) for terms in token_lists]
    document_frequencies = Counter(term for terms in token_lists for term in set(terms))
    count = len(chunks)
    average_length = sum(map(len, token_lists)) / count if count else 0.0
    if not count or not average_length:
        return []
    scored: list[tuple[float, Chunk]] = []
    for chunk, terms, counts in zip(chunks, token_lists, frequencies):
        length_norm = k1 * (1 - b + b * len(terms) / average_length)
        score = 0.0
        for term in query_terms:
            tf = counts.get(term, 0)
            if not tf:
                continue
            df = document_frequencies[term]
            inverse_frequency = math.log(1 + (count - df + 0.5) / (df + 0.5))
            score += inverse_frequency * (tf * (k1 + 1)) / (tf + length_norm)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: (-item[0], item[1].document_id, item[1].start_line, item[1].chunk_id))
    return [Hit(rank, score, chunk) for rank, (score, chunk) in enumerate(scored[:limit], 1)]


def search_with_method(question: str, chunks: list[Chunk], method: str = "overlap",
                       limit: int = 3) -> list[Hit]:
    """Use one of the existing rankers for a terminal search or answer context."""
    if method == "overlap":
        return search(question, chunks, limit)
    if method == "bm25":
        return search_bm25(question, chunks, limit)
    raise ValueError("Suchmethode muss 'overlap' oder 'bm25' sein.")
