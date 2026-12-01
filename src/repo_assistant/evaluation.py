"""Repeatable offline Recall@3 against pinned README line references."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from .documents import Chunk
from .retrieval import Hit, search, search_bm25, search_with_method


@dataclass(frozen=True)
class CaseResult:
    question_id: str
    answerable: bool
    matching_rank: int | None
    hits_count: int


@dataclass(frozen=True)
class EvaluationResult:
    cases: list[CaseResult]
    found: int
    answerable: int

    @property
    def recall_at_3(self) -> float:
        return self.found / self.answerable if self.answerable else 0.0


@dataclass(frozen=True)
class ComparisonCase:
    question_id: str
    answerable: bool
    overlap_rank: int | None
    bm25_rank: int | None
    overlap_hits: int
    bm25_hits: int


@dataclass(frozen=True)
class MethodSummary:
    found: int
    answerable: int
    unanswerable: int
    unanswerable_with_hits: int

    @property
    def recall_at_3(self) -> float:
        return self.found / self.answerable if self.answerable else 0.0


@dataclass(frozen=True)
class SearchComparison:
    cases: list[ComparisonCase]
    overlap: MethodSummary
    bm25: MethodSummary


@dataclass(frozen=True)
class RepositoryComparisonCase:
    question_id: str
    repository: str
    category: str
    answerable: bool
    overlap_rank: int | None
    bm25_rank: int | None
    overlap_hits: int
    bm25_hits: int


@dataclass(frozen=True)
class RepositorySearchComparison:
    cases: list[RepositoryComparisonCase]
    overlap: MethodSummary
    bm25: MethodSummary


def git_blob_sha(text: str) -> str:
    data = text.encode("utf-8")
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def load_questions(path: Path, document_path: Path, text: str) -> dict:
    try:
        reference = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Referenzfragen nicht lesbar: {path}") from error
    if reference["document_id"] != document_path.stem or reference["blob_sha"] != git_blob_sha(text):
        raise ValueError("Referenzfragen und README-Version passen nicht zusammen.")
    lines = text.splitlines()
    for case in reference["questions"]:
        for evidence in case["evidence"]:
            start, end = evidence["start_line"], evidence["end_line"]
            if not (1 <= start <= end <= len(lines)) or not any(lines[start - 1:end]):
                raise ValueError(f"Ungültige Belegzeilen in {case['id']}.")
    return reference


def evaluate(reference: dict, chunks: list[Chunk]) -> EvaluationResult:
    cases: list[CaseResult] = []
    for case in reference["questions"]:
        hits = search(case["question"], chunks, limit=3)
        evidence = case["evidence"]
        matching_rank = next((
            hit.rank for hit in hits
            if any(hit.chunk.start_line <= span["start_line"]
                   and hit.chunk.end_line >= span["end_line"] for span in evidence)
        ), None)
        cases.append(CaseResult(case["id"], bool(evidence), matching_rank, len(hits)))
    answerable = sum(case.answerable for case in cases)
    found = sum(case.matching_rank is not None for case in cases if case.answerable)
    return EvaluationResult(cases, found, answerable)


def load_comparison_reference(path: Path) -> dict:
    """Read and validate the multi-repository M5 question set."""
    try:
        reference = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"M5-Referenzfragen nicht lesbar: {path}") from error
    if reference.get("version") != 1 or reference.get("max_chars") != 1200:
        raise ValueError("M5-Referenzfragen haben eine unbekannte Version oder Chunk-Größe.")
    repositories = reference.get("repositories")
    questions = reference.get("questions")
    if not isinstance(repositories, dict) or not repositories or not isinstance(questions, list) or not questions:
        raise ValueError("M5-Referenzfragen benötigen Repositories und Fragen.")
    seen: set[str] = set()
    for case in questions:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str):
            raise ValueError("M5-Frage hat keine gültige Kennung.")
        if case["id"] in seen:
            raise ValueError(f"Doppelte M5-Frage: {case['id']}.")
        seen.add(case["id"])
        if (case.get("language") not in ("de", "en") or not isinstance(case.get("question"), str)
                or type(case.get("answerable")) is not bool or not isinstance(case.get("evidence"), list)):
            raise ValueError(f"Ungültige M5-Frage {case['id']}.")
        if case["answerable"] != bool(case["evidence"]):
            raise ValueError(f"Beantwortbarkeit und Belegangabe widersprechen sich in {case['id']}.")
        for span in case["evidence"]:
            if (not isinstance(span, dict) or span.get("repository") not in repositories
                    or type(span.get("start_line")) is not int or type(span.get("end_line")) is not int
                    or not 1 <= span["start_line"] <= span["end_line"]):
                raise ValueError(f"Ungültiger Beleg in M5-Frage {case['id']}.")
    return reference


def load_m7_reference(path: Path) -> dict:
    """Read the frozen M7 M6-flow question set, separately from M5 references."""
    try:
        reference = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"M7-Referenzfragen nicht lesbar: {path}") from error
    repositories = reference.get("repositories")
    questions = reference.get("questions")
    if (reference.get("version") != 1 or reference.get("max_chars") != 1200
            or reference.get("top_k") != 3 or not isinstance(repositories, dict)
            or not repositories or not isinstance(questions, list) or not questions):
        raise ValueError("M7-Referenzdaten haben eine unbekannte Version oder Suchkonfiguration.")
    for repository, expected in repositories.items():
        if (not isinstance(repository, str) or not isinstance(expected, dict)
                or not all(isinstance(expected.get(key), str) and expected[key]
                           for key in ("path", "commit", "blob_sha"))):
            raise ValueError("Ungültiger gepinnter Dokumentstand in M7-Referenzdaten.")
    seen: set[str] = set()
    for case in questions:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str):
            raise ValueError("M7-Frage hat keine gültige Kennung.")
        if case["id"] in seen:
            raise ValueError(f"Doppelte M7-Frage: {case['id']}.")
        seen.add(case["id"])
        if (case.get("language") not in ("de", "en")
                or case.get("category") not in ("known_failure", "additional")
                or not isinstance(case.get("repository"), str)
                or case["repository"] not in repositories
                or not isinstance(case.get("question"), str) or not case["question"].strip()
                or type(case.get("answerable")) is not bool
                or not isinstance(case.get("evidence"), list)):
            raise ValueError(f"Ungültige M7-Frage {case['id']}.")
        if case["answerable"] != bool(case["evidence"]):
            raise ValueError(f"Beantwortbarkeit und Belegangabe widersprechen sich in {case['id']}.")
        if case["category"] == "known_failure" and case["id"] != "M7-F01":
            raise ValueError("M7 enthält einen unerwarteten bekannten Fehlerfall.")
        for span in case["evidence"]:
            if (not isinstance(span, dict) or span.get("repository") != case["repository"]
                    or type(span.get("start_line")) is not int
                    or type(span.get("end_line")) is not int
                    or not 1 <= span["start_line"] <= span["end_line"]):
                raise ValueError(f"Ungültiger Beleg in M7-Frage {case['id']}.")
    return reference


def validate_comparison_corpus(reference: dict, records: dict[str, dict], texts: dict[str, str]) -> None:
    """Ensure the local corpus exactly matches the commits being evaluated."""
    for repository, expected in reference["repositories"].items():
        record = records.get(repository.casefold())
        text = texts.get(repository)
        if record is None or text is None:
            raise ValueError(f"{repository} fehlt lokal. Importiere es vor der Offline-Auswertung.")
        if any(record.get(key) != expected.get(key) for key in ("path", "commit", "blob_sha")):
            raise ValueError(f"{repository} ist nicht der in den M5-Fragen festgehaltene Commit.")
        if git_blob_sha(text) != expected.get("blob_sha"):
            raise ValueError(f"Lokales README von {repository} passt nicht zum festgehaltenen Blob-Hash.")


def _matching_rank(hits: list[Hit], evidence: list[dict]) -> int | None:
    return next((
        hit.rank for hit in hits
        if any(hit.chunk.document_id == span["repository"]
               and hit.chunk.start_line <= span["start_line"]
               and hit.chunk.end_line >= span["end_line"] for span in evidence)
    ), None)


def compare_search_methods(reference: dict, chunks: list[Chunk], limit: int = 3) -> SearchComparison:
    """Score both rankers against one list of chunks and the same fixed questions."""
    if limit < 1:
        raise ValueError("Die Trefferzahl muss größer als 0 sein.")
    cases: list[ComparisonCase] = []
    overlap_found = bm25_found = overlap_false = bm25_false = 0
    answerable = sum(case["answerable"] for case in reference["questions"])
    unanswerable = len(reference["questions"]) - answerable
    for case in reference["questions"]:
        overlap_hits = search(case["question"], chunks, limit)
        bm25_hits = search_bm25(case["question"], chunks, limit)
        overlap_rank = _matching_rank(overlap_hits, case["evidence"])
        bm25_rank = _matching_rank(bm25_hits, case["evidence"])
        if case["answerable"]:
            overlap_found += overlap_rank is not None
            bm25_found += bm25_rank is not None
        else:
            overlap_false += bool(overlap_hits)
            bm25_false += bool(bm25_hits)
        cases.append(ComparisonCase(case["id"], case["answerable"], overlap_rank, bm25_rank,
                                    len(overlap_hits), len(bm25_hits)))
    return SearchComparison(
        cases,
        MethodSummary(overlap_found, answerable, unanswerable, overlap_false),
        MethodSummary(bm25_found, answerable, unanswerable, bm25_false),
    )


def compare_repository_search_methods(reference: dict, chunks_by_repository: dict[str, list[Chunk]],
                                      limit: int = 3) -> RepositorySearchComparison:
    """Compare rankers per question using only that M6 repository's chunk corpus."""
    if limit < 1:
        raise ValueError("Die Trefferzahl muss größer als 0 sein.")
    cases: list[RepositoryComparisonCase] = []
    overlap_found = bm25_found = overlap_unanswerable_hits = bm25_unanswerable_hits = 0
    answerable = sum(case["answerable"] for case in reference["questions"])
    unanswerable = len(reference["questions"]) - answerable
    for case in reference["questions"]:
        repository = case["repository"]
        chunks = chunks_by_repository.get(repository)
        if chunks is None:
            raise ValueError(f"{repository} fehlt im M7-Vergleichsbestand.")
        overlap_hits = search_with_method(case["question"], chunks, "overlap", limit)
        bm25_hits = search_with_method(case["question"], chunks, "bm25", limit)
        overlap_rank = _matching_rank(overlap_hits, case["evidence"])
        bm25_rank = _matching_rank(bm25_hits, case["evidence"])
        if case["answerable"]:
            overlap_found += overlap_rank is not None
            bm25_found += bm25_rank is not None
        else:
            overlap_unanswerable_hits += bool(overlap_hits)
            bm25_unanswerable_hits += bool(bm25_hits)
        cases.append(RepositoryComparisonCase(
            case["id"], repository, case["category"], case["answerable"],
            overlap_rank, bm25_rank, len(overlap_hits), len(bm25_hits),
        ))
    return RepositorySearchComparison(
        cases,
        MethodSummary(overlap_found, answerable, unanswerable, overlap_unanswerable_hits),
        MethodSummary(bm25_found, answerable, unanswerable, bm25_unanswerable_hits),
    )
