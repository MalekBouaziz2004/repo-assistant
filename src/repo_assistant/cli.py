"""Terminal entry point for inspecting Markdown chunks."""

import argparse
import json
from pathlib import Path
import sys

from .documents import read_document, split_markdown
from .evaluation import (
    compare_repository_search_methods, compare_search_methods, evaluate, git_blob_sha,
    load_comparison_reference, load_m7_reference, load_questions, validate_comparison_corpus,
)
from .generation import GenerationError, GeminiClient, generate_answer
from .github_import import (
    GitHubClient, ImportError, ImportStore, fetch_readme, validate_import_record, validate_repository,
)
from .retrieval import search, search_with_method


DEFAULT_DOCUMENT = Path("data/documents/requests.README.md")
DEFAULT_SOURCE = Path("data/documents/requests.source.json")
DEFAULT_QUESTIONS = Path("data/evaluation/questions.json")
DEFAULT_M5_QUESTIONS = Path("data/evaluation/m5_questions.json")
DEFAULT_M7_QUESTIONS = Path("data/evaluation/m7_questions.json")
DEFAULT_IMPORTS = Path("data/imports")


def _import_status(record: dict) -> str:
    if record.get("last_import_failed"):
        seen = record.get("last_seen_commit")
        if seen and seen != record["commit"]:
            return f"VERALTET: Import fehlgeschlagen; GitHub-Commit {seen[:12]} ist neuer als die lokale Version."
        return "Import fehlgeschlagen; Aktualität der lokalen Version ist unbekannt."
    return "Stand beim Import aktuell; heutiger GitHub-Stand wurde nicht erneut geprüft."


def _run_imported_search(question: str, repository: str | None, store: ImportStore,
                         max_chars: int, search_method: str = "overlap") -> int:
    records = store.records()
    if repository is not None:
        key = validate_repository(repository).casefold()
        if key not in records:
            raise ImportError(f"{repository} ist nicht importiert. Zuerst --import-repo verwenden.")
        records = {key: records[key]}
    if not records:
        print("Noch keine Repositories importiert. Zuerst --import-repo owner/name verwenden.")
        return 0
    chunks = []
    sources = {}
    for record in sorted(records.values(), key=lambda item: item["repository"].casefold()):
        text = store.load_text(record)
        name = record["repository"]
        chunks.extend(split_markdown(text, name, max_chars))
        sources[name] = record["source_url"]
        print(f"{name}: {record['path']} @ {record['commit'][:12]} | {_import_status(record)}")
    hits = search_with_method(question, chunks, search_method, limit=3)
    print(f"Suchmethode: {search_method} (Wertung bestimmt den Rang, keine Antwortsicherheit).")
    if not hits:
        print("Keine passenden Textstellen in den importierten READMEs.")
        return 0
    for hit in hits:
        chunk = hit.chunk
        print(f"{hit.rank}. [{chunk.chunk_id}] {chunk.heading} | Wertung {hit.score}")
        print(f"Quelle: {sources[chunk.document_id]}#L{chunk.start_line}-L{chunk.end_line}")
        print(chunk.text, end="" if chunk.text.endswith("\n") else "\n")
        print()
    return 0


def _show_imported_passages(hits, record: dict) -> None:
    print("Gefundene Textstellen zur eigenen Prüfung:")
    for hit in hits:
        chunk = hit.chunk
        url = f"{record['source_url']}#L{chunk.start_line}-L{chunk.end_line}"
        print(f"- [{chunk.chunk_id}] {chunk.heading} | {record['repository']}:{record['path']} "
              f"@ {record['commit']} | {url}")
        print(chunk.text, end="" if chunk.text.endswith("\n") else "\n")


def _run_imported_answer(question: str, repository: str, store: ImportStore,
                         max_chars: int, search_method: str = "overlap") -> int:
    requested = validate_repository(repository)
    record = store.record(requested)
    if record is None:
        raise ImportError(f"{requested} ist nicht importiert. Zuerst --import-repo verwenden.")
    validate_import_record(record, requested)
    text = store.load_text(record)
    chunks = split_markdown(text, record["repository"], max_chars)

    print(f"Dokument: {record['repository']} | {record['path']} | Commit {record['commit']} | "
          f"Blob {record['blob_sha']}")
    print(f"Aktualität: {_import_status(record)}")
    print(f"Suchmethode: {search_method} (Wertung bestimmt den Rang, keine Antwortsicherheit).")
    hits = search_with_method(question, chunks, search_method, limit=3)
    if not hits:
        print("Keine passenden Textstellen; kein Gemini-Aufruf.")
        return 0

    try:
        client = GeminiClient.from_environment()
        result = generate_answer(question, hits, client, record["source_url"])
    except GenerationError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        _show_imported_passages(hits, record)
        return 1

    print(f"Antwort: {result.answer}")
    if result.sources:
        print("Quellen:")
        for source in result.sources:
            print(f"- [{source.source_id}] {record['repository']}:{record['path']} @ "
                  f"{record['commit']} | {source.url}")
    else:
        _show_imported_passages(hits, record)
    return 0


def _run_m7_comparison() -> int:
    """Evaluate frozen M7 references without GitHub or Gemini calls."""
    try:
        reference = load_m7_reference(DEFAULT_M7_QUESTIONS)
        store = ImportStore(DEFAULT_IMPORTS)
        records = store.records()
        chunks_by_repository = {}
        texts = {}
        for repository, expected in reference["repositories"].items():
            record = records.get(repository.casefold())
            if record is None:
                raise ValueError(f"{repository} fehlt lokal. Importiere es vor dem Offline-Vergleich.")
            validate_import_record(record, repository)
            if any(record.get(key) != expected[key] for key in ("path", "commit", "blob_sha")):
                raise ValueError(f"{repository} weicht bei Pfad, Commit oder Blob vom M7-Stand ab. "
                                 "Es wurde nichts heruntergeladen.")
            text = store.load_text(record)
            if git_blob_sha(text) != expected["blob_sha"]:
                raise ValueError(f"README-Blob von {repository} weicht vom M7-Stand ab.")
            texts[repository] = text
            chunks_by_repository[repository] = split_markdown(text, repository, reference["max_chars"])

        line_counts = {repository: len(text.splitlines()) for repository, text in texts.items()}
        for case in reference["questions"]:
            for span in case["evidence"]:
                present = any(chunk.start_line <= span["start_line"]
                              and chunk.end_line >= span["end_line"]
                              for chunk in chunks_by_repository[case["repository"]])
                if span["end_line"] > line_counts[case["repository"]] or not present:
                    raise ValueError(f"Manuell festgelegte Belegzeilen in {case['id']} passen nicht "
                                     "zum gepinnten README oder dessen Chunks.")
        result = compare_repository_search_methods(reference, chunks_by_repository,
                                                  limit=reference["top_k"])
    except (ImportError, ValueError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1

    print("M7: Offline-Vergleich im tatsächlichen M6-Repository-Umfang")
    for repository, expected in reference["repositories"].items():
        print(f"- {repository}: {expected['path']} @ {expected['commit']} | Blob {expected['blob_sha']} | "
              f"{len(chunks_by_repository[repository])} Chunks")
    print(f"Fragen: {len(reference['questions'])} (beantwortbar: {result.overlap.answerable}; "
          f"unbeantwortbar: {result.overlap.unanswerable}); max. Zeichen/Chunk: {reference['max_chars']}; "
          f"Top {reference['top_k']}")
    print("Wortsuche: Zahl unterschiedlicher gemeinsamer Wörter | BM25: k1=1.5, b=0.75; "
          "BM25-Statistiken je ausgewähltem Repository. Wertungen sind Rangwerte, keine Antwortsicherheit.")
    for case in result.cases:
        category = "bekannter Fehlerfall" if case.category == "known_failure" else "Zusatzfrage"
        if case.answerable:
            overlap = f"Rang {case.overlap_rank}" if case.overlap_rank else "nicht Top 3"
            bm25 = f"Rang {case.bm25_rank}" if case.bm25_rank else "nicht Top 3"
            print(f"{case.question_id} ({category}; {case.repository}): erwarteter Beleg | "
                  f"overlap {overlap}; bm25 {bm25}")
        else:
            overlap = "Treffer" if case.overlap_hits else "keine Treffer"
            bm25 = "Treffer" if case.bm25_hits else "keine Treffer"
            print(f"{case.question_id} ({category}; {case.repository}): unbeantwortbar, kein erwarteter Rang | "
                  f"overlap {overlap}; bm25 {bm25}")
    for label, summary in (("overlap", result.overlap), ("bm25", result.bm25)):
        print(f"{label} Recall@3 (nur beantwortbare Fragen): {summary.found}/{summary.answerable} = "
              f"{summary.recall_at_3:.1%}; unbeantwortbare Fragen mit Treffern: "
              f"{summary.unanswerable_with_hits}/{summary.unanswerable}")
    print("Kleiner, festgelegter Fragenbestand: Ergebnisse beschreiben nur diese README-Versionen und Fragen.")
    return 0


def _source(path: Path, start_line: int, end_line: int) -> str:
    if path.resolve() == DEFAULT_DOCUMENT.resolve():
        metadata = json.loads(DEFAULT_SOURCE.read_text(encoding="utf-8"))
        return f"{metadata['source_url']}#L{start_line}-L{end_line}"
    return f"{path}:L{start_line}-L{end_line}"


def _show_passages(hits, path: Path) -> None:
    print("Gefundene Textstellen zur eigenen Prüfung:")
    for hit in hits:
        chunk = hit.chunk
        print(f"- [{chunk.chunk_id}] {chunk.heading}, {path}:L{chunk.start_line}-L{chunk.end_line}")
        print(chunk.text)


def main() -> int:
    parser = argparse.ArgumentParser(description="README in Abschnitte mit Originalzeilen aufteilen")
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_DOCUMENT, help="Pfad zur Markdown-Datei")
    parser.add_argument("--max-chars", type=int, default=1200, help="Maximale Zeichen je Abschnitt (Standard: 1200)")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--question", help="Frage stellen und bis zu drei Suchtreffer anzeigen")
    action.add_argument("--evaluate", action="store_true", help="Zehn Referenzfragen offline auswerten")
    action.add_argument("--answer", help="Mit Gemini aus gefundenen Passagen antworten")
    action.add_argument("--answer-imports", metavar="FRAGE",
                        help="Mit Gemini aus einem ausgewählten importierten README antworten")
    action.add_argument("--live-test", action="store_true", help="Bewusster Live-Test mit Referenzfrage Q01 (ein API-Aufruf)")
    action.add_argument("--import-repo", metavar="owner/name", help="Öffentliches GitHub-README importieren oder aktualisieren")
    action.add_argument("--search-imports", metavar="FRAGE", help="Alle importierten READMEs lokal durchsuchen")
    action.add_argument("--list-imports", action="store_true", help="Importierte Repositories und ihren Stand anzeigen")
    action.add_argument("--compare-search", action="store_true", help="Wortsuche und BM25 offline auf M5-Referenzfragen vergleichen")
    action.add_argument("--compare-m7-search", action="store_true",
                        help="Wortsuche und BM25 offline im M6-Repository-Umfang vergleichen")
    parser.add_argument("--readme-path", help="README-Pfad im Repository (nur mit --import-repo)")
    parser.add_argument("--repository", help="Suche auf ein importiertes owner/name begrenzen")
    parser.add_argument("--search-method", choices=("overlap", "bm25"), default=None,
                        help="Suchmethode für --search-imports oder --answer-imports (Standard: overlap)")
    args = parser.parse_args()
    if args.readme_path and not args.import_repo:
        parser.error("--readme-path benötigt --import-repo")
    if args.repository and args.search_imports is None and args.answer_imports is None:
        parser.error("--repository benötigt --search-imports oder --answer-imports")
    if args.answer_imports is not None and args.repository is None:
        parser.error("--answer-imports benötigt --repository owner/name")
    if args.search_method is not None and args.search_imports is None and args.answer_imports is None:
        parser.error("--search-method benötigt --search-imports oder --answer-imports")
    selected_method = args.search_method or "overlap"
    if args.answer_imports is not None:
        try:
            return _run_imported_answer(args.answer_imports, args.repository,
                                        ImportStore(DEFAULT_IMPORTS), args.max_chars, selected_method)
        except (ImportError, ValueError) as exc:
            print(f"Fehler: {exc}", file=sys.stderr)
            return 1
    if args.compare_search:
        try:
            reference = load_comparison_reference(DEFAULT_M5_QUESTIONS)
            store = ImportStore(DEFAULT_IMPORTS)
            records = store.records()
            texts = {}
            chunks = []
            for repository in reference["repositories"]:
                record = records.get(repository.casefold())
                if record is None:
                    raise ValueError(f"{repository} fehlt lokal. Importiere es vor der Offline-Auswertung.")
                text = store.load_text(record)
                texts[repository] = text
                repository_chunks = split_markdown(text, repository, reference["max_chars"])
                chunks.extend(repository_chunks)
            validate_comparison_corpus(reference, records, texts)
            line_counts = {repository: len(text.splitlines()) for repository, text in texts.items()}
            for case in reference["questions"]:
                for span in case["evidence"]:
                    passage_exists = any(
                        chunk.document_id == span["repository"]
                        and chunk.start_line <= span["start_line"]
                        and chunk.end_line >= span["end_line"]
                        for chunk in chunks
                    )
                    if span["end_line"] > line_counts[span["repository"]] or not passage_exists:
                        raise ValueError(f"Belegzeilen passen nicht zu den Chunks in {case['id']}.")
            result = compare_search_methods(reference, chunks, limit=3)
        except (ImportError, ValueError) as exc:
            print(f"Fehler: {exc}", file=sys.stderr)
            return 1
        print("M5: Offline-Vergleich auf festgehaltenen Importen")
        for repository, expected in reference["repositories"].items():
            print(f"- {repository}: {expected['path']} @ {expected['commit']} | Blob {expected['blob_sha']}")
        print(f"Fragen: {len(reference['questions'])} (beantwortbar: {result.overlap.answerable}; "
              f"unbeantwortbar: {result.overlap.unanswerable}), Chunks: {len(chunks)}, max. Zeichen/Chunk: {reference['max_chars']}")
        print("Wortsuche: unterschiedliche gemeinsame Wörter | BM25: k1=1.5, b=0.75 | beide: Top 3")
        for case in result.cases:
            if case.answerable:
                overlap = f"Rang {case.overlap_rank}" if case.overlap_rank else "nicht Top 3"
                bm25 = f"Rang {case.bm25_rank}" if case.bm25_rank else "nicht Top 3"
                print(f"{case.question_id}: Beleg | Wortsuche {overlap}; BM25 {bm25}")
            else:
                overlap = "Treffer" if case.overlap_hits else "keine Treffer"
                bm25 = "Treffer" if case.bm25_hits else "keine Treffer"
                print(f"{case.question_id}: unbeantwortbar | Wortsuche: {overlap}; BM25: {bm25}")
        for label, summary in [("Wortsuche", result.overlap), ("BM25", result.bm25)]:
            print(f"{label} Recall@3: {summary.found}/{summary.answerable} = {summary.recall_at_3:.1%}; "
                  f"unbeantwortbare Fragen mit Treffern: {summary.unanswerable_with_hits}/{summary.unanswerable}")
        return 0
    if args.compare_m7_search:
        return _run_m7_comparison()
    if args.import_repo or args.search_imports is not None or args.list_imports:
        store = ImportStore(DEFAULT_IMPORTS)
        try:
            if args.import_repo:
                requested = validate_repository(args.import_repo)
                previous = store.record(requested)
                try:
                    record, data = fetch_readme(GitHubClient(), requested, args.readme_path)
                    store.save(record, data)
                except ImportError as exc:
                    if previous:
                        store.mark_failed(requested, getattr(exc, "seen_commit", None))
                        current = store.record(requested) or previous
                        print(f"Import fehlgeschlagen: {exc} | {_import_status(current)} | "
                              f"Lokale Version {previous['commit'][:12]} bleibt verwendbar.", file=sys.stderr)
                    else:
                        print(f"Import fehlgeschlagen: {exc}", file=sys.stderr)
                    return 1
                verb = "Aktualisiert" if previous else "Importiert"
                print(f"{verb}: {record['repository']} | {record['path']} | Commit {record['commit']}")
                print(f"Blob: {record['blob_sha']}")
                print(f"Quelle: {record['source_url']}")
                return 0
            if args.list_imports:
                records = store.records()
                if not records:
                    print("Noch keine Repositories importiert.")
                for record in sorted(records.values(), key=lambda item: item["repository"].casefold()):
                    print(f"{record['repository']}: {record['path']} @ {record['commit']} | {_import_status(record)}")
                return 0
            return _run_imported_search(args.search_imports, args.repository, store, args.max_chars,
                                        selected_method)
        except (ImportError, ValueError) as exc:
            print(f"Fehler: {exc}", file=sys.stderr)
            return 1
    try:
        text = read_document(args.path)
        chunks = split_markdown(text, args.path.stem, args.max_chars)
        if args.evaluate:
            reference = load_questions(DEFAULT_QUESTIONS, args.path, text)
            if args.max_chars != reference["max_chars"]:
                raise ValueError(f"Die Auswertung benötigt --max-chars {reference['max_chars']}.")
            result = evaluate(reference, chunks)
        elif args.question is not None:
            hits = search(args.question, chunks)
        elif args.answer is not None or args.live_test:
            if args.live_test:
                reference = load_questions(DEFAULT_QUESTIONS, args.path, text)
                answer_question = reference["questions"][0]["question"]
            else:
                answer_question = args.answer
            hits = search(answer_question, chunks)
    except ValueError as error:
        parser.exit(2, f"Fehler: {error}\n")

    if args.evaluate:
        print(f"Dokument: {reference['repository_url']}/blob/{reference['commit']}/{reference['source_path']}")
        print("Verfahren: unterschiedliche gemeinsame Wörter; Top 3; max. 1200 Zeichen je Chunk")
        for case in result.cases:
            if not case.answerable:
                outcome = f"im Dokument unbeantwortbar (nicht in Recall@3; {case.hits_count} Treffer)"
            elif case.matching_rank is None:
                outcome = "kein Beleg unter Top 3"
            else:
                outcome = f"Beleg auf Rang {case.matching_rank}"
            print(f"{case.question_id}: {outcome}")
        print(f"Recall@3: {result.found}/{result.answerable} = {result.recall_at_3:.1%}")
        return 0

    if args.answer is not None or args.live_test:
        if not hits:
            print("Keine passenden Textstellen gefunden. Die Frage bleibt unbeantwortet; kein API-Aufruf.")
            return 0
        try:
            if args.path.resolve() != DEFAULT_DOCUMENT.resolve():
                raise GenerationError("KI-Antworten sind derzeit nur für das mitgelieferte öffentliche README verfügbar.")
            metadata = json.loads(DEFAULT_SOURCE.read_text(encoding="utf-8"))
            if metadata["document_id"] != args.path.stem or metadata["blob_sha"] != git_blob_sha(text):
                raise GenerationError("Das README stimmt nicht mit der gespeicherten öffentlichen Quelle überein.")
            client = GeminiClient.from_environment()
            result = generate_answer(answer_question, hits, client, metadata["source_url"])
        except (OSError, ValueError, KeyError) as error:
            print("Fehler: Die Quelldaten sind nicht lesbar oder unvollständig.", file=sys.stderr)
            _show_passages(hits, args.path)
            return 1
        except GenerationError as error:
            print(f"Fehler: {error}", file=sys.stderr)
            _show_passages(hits, args.path)
            return 1
        print(f"Antwort: {result.answer}")
        if result.sources:
            print("Quellen:")
            for source in result.sources:
                print(f"- [{source.source_id}] {source.url}")
        else:
            _show_passages(hits, args.path)
        if args.live_test:
            print("Live-Test: Antwort empfangen und Quellenkennungen geprüft; Inhalt manuell prüfen.")
        return 0

    if args.question is not None:
        if not hits:
            print("Keine Wortübereinstimmung und damit keine Treffer.")
            return 0
        for hit in hits:
            chunk = hit.chunk
            print(f"{hit.rank}. [{chunk.chunk_id}] {chunk.heading} | Wertung {hit.score}")
            print(f"Quelle: {_source(args.path, chunk.start_line, chunk.end_line)}")
            print(chunk.text, end="" if chunk.text.endswith("\n") else "\n")
            print()
        return 0

    for chunk in chunks:
        print(f"[{chunk.chunk_id}] {chunk.heading} | Zeilen {chunk.start_line}-{chunk.end_line}")
        print(chunk.text, end="" if chunk.text.endswith("\n") else "\n")
        print()
    print(f"{len(chunks)} Abschnitte aus {args.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
