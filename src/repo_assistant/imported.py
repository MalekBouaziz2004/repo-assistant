"""Shared local repository loading, retrieval, and answer flow for CLI and UI."""

from dataclasses import dataclass
from pathlib import Path

from .documents import Chunk, split_markdown
from .generation import AnswerResult, CompletionClient, GeminiClient, generate_answer
from .github_import import ImportError, ImportStore, validate_import_record, validate_repository
from .retrieval import Hit, search_with_method


DEFAULT_IMPORTS = Path("data/imports")


def import_status(record: dict) -> str:
    """Describe only the latest known import state; never claim a remote check."""
    if record.get("last_import_failed"):
        seen = record.get("last_seen_commit")
        if seen and seen != record["commit"]:
            return f"VERALTET: Import fehlgeschlagen; GitHub-Commit {seen[:12]} ist neuer als die lokale Version."
        return "Import fehlgeschlagen; Aktualität der lokalen Version ist unbekannt."
    return "Stand beim Import aktuell; heutiger GitHub-Stand wurde nicht erneut geprüft."


@dataclass(frozen=True)
class ImportedDocument:
    record: dict
    text: str
    chunks: list[Chunk]


@dataclass(frozen=True)
class ImportedSearch:
    document: ImportedDocument
    question: str
    method: str
    hits: list[Hit]


def load_imported_document(repository: str, store: ImportStore,
                           max_chars: int = 1200) -> ImportedDocument:
    """Load exactly one verified local import without checking GitHub."""
    requested = validate_repository(repository)
    record = store.record(requested)
    if record is None:
        raise ImportError(f"{requested} ist nicht importiert. Zuerst --import-repo verwenden.")
    validate_import_record(record, requested)
    text = store.load_text(record)
    chunks = split_markdown(text, record["repository"], max_chars)
    return ImportedDocument(record, text, chunks)


def search_imported_document(document: ImportedDocument, question: str,
                             method: str = "overlap") -> ImportedSearch:
    """Run local retrieval using the same top-three method as CLI and web UI."""
    if not question.strip():
        raise ValueError("Bitte eine nicht leere Frage eingeben.")
    hits = search_with_method(question, document.chunks, method, limit=3)
    return ImportedSearch(document, question, method, hits)


def answer_imported_search(search_result: ImportedSearch,
                           client: CompletionClient | None = None) -> AnswerResult:
    """Generate one answer from a prior search; no hits means no client creation."""
    record = search_result.document.record
    if not search_result.hits:
        return generate_answer(search_result.question, [], None, record["source_url"])
    active_client = client if client is not None else GeminiClient.from_environment()
    return generate_answer(search_result.question, search_result.hits,
                           active_client, record["source_url"])
