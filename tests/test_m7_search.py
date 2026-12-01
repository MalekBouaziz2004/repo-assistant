"""Offline tests for selecting rankers and comparing them in the M6 scope."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

from repo_assistant import cli
from repo_assistant.documents import Chunk
from repo_assistant.evaluation import (
    compare_repository_search_methods, git_blob_sha, load_m7_reference,
)
from repo_assistant.github_import import ImportStore, source_url
from repo_assistant.retrieval import search, search_bm25, search_with_method


class FakeGemini:
    def __init__(self):
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        return json.dumps({"answerable": False, "answer": "Nicht aus diesen Treffern beantwortbar.", "sources": []})


class M7SearchTests(unittest.TestCase):
    def make_record(self, repository: str, commit: str, text: str) -> tuple[dict, bytes]:
        blob_sha = git_blob_sha(text)
        return ({
            "repository": repository,
            "repository_url": f"https://github.com/{repository}",
            "path": "README.md",
            "commit": commit,
            "blob_sha": blob_sha,
            "source_url": source_url(repository, commit, "README.md"),
            "imported_at": "2026-12-01T00:00:00+00:00",
            "last_import_failed": False,
            "last_seen_commit": commit,
        }, text.encode("utf-8"))

    def run_cli(self, root: Path, args: list[str], fake: FakeGemini | None = None):
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(cli, "DEFAULT_IMPORTS", root), \
             patch.object(cli.GitHubClient, "get", side_effect=AssertionError("GitHub access forbidden")), \
             patch.object(cli.GeminiClient, "from_environment", return_value=fake) as client_factory, \
             patch.object(sys, "argv", ["repo_assistant.cli", *args]), \
             redirect_stdout(output), redirect_stderr(errors):
            status = cli.main()
        return status, output.getvalue(), errors.getvalue(), client_factory

    def test_method_dispatch_selects_existing_rankers_and_rejects_unknown(self):
        chunks = [
            Chunk("repo", "common", "", 1, 1, "alpha beta gamma"),
            Chunk("repo", "rare", "", 2, 2, "alpha rareterm"),
            Chunk("repo", "repeat-1", "", 3, 3, "beta gamma"),
            Chunk("repo", "repeat-2", "", 4, 4, "beta gamma"),
        ]
        question = "alpha beta gamma rareterm"
        self.assertEqual(search_with_method(question, chunks, "overlap")[0].chunk.chunk_id,
                         search(question, chunks)[0].chunk.chunk_id)
        self.assertEqual(search_with_method(question, chunks, "bm25")[0].chunk.chunk_id,
                         search_bm25(question, chunks)[0].chunk.chunk_id)
        self.assertNotEqual(search_with_method(question, chunks, "overlap")[0].chunk.chunk_id,
                            search_with_method(question, chunks, "bm25")[0].chunk.chunk_id)
        with self.assertRaisesRegex(ValueError, "overlap.*bm25"):
            search_with_method(question, chunks, "other")

    def test_search_and_answer_use_identical_top_three_for_each_method(self):
        text = (
            "# Guide\n\n## Install\n\nalpha install package\n\n"
            "## Server\n\nalpha server run\n\n## More\n\nalpha package server\n\n"
            "## Extra\n\nalpha package install server\n"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = ImportStore(root)
            record, data = self.make_record("pallets/flask", "a" * 40, text)
            store.save(record, data)
            for method in ("overlap", "bm25"):
                fake = FakeGemini()
                search_args = ["--search-imports", "alpha package server", "--repository", "pallets/flask"]
                answer_args = ["--answer-imports", "alpha package server", "--repository", "pallets/flask"]
                if method != "overlap":
                    search_args.extend(["--search-method", method])
                    answer_args.extend(["--search-method", method])
                s_status, s_out, s_err, _ = self.run_cli(root, search_args)
                a_status, a_out, a_err, _ = self.run_cli(root, answer_args, fake)
                self.assertEqual(s_status, 0, s_err)
                self.assertEqual(a_status, 0, a_err)
                search_headings = re.findall(r"^\d+\. \[[^]]+\] ([^|]+) \|", s_out, re.MULTILINE)
                answer_headings = re.findall(r"\[S\d+\] Überschrift: ([^;]+);", fake.calls[0][1]["content"])
                self.assertEqual(search_headings, answer_headings)
                self.assertEqual(len(search_headings), 3)
                self.assertIn(f"Suchmethode: {method}", s_out)
                self.assertIn(f"Suchmethode: {method}", a_out)
                self.assertIn("keine Antwortsicherheit", s_out)
                self.assertIn("keine Antwortsicherheit", a_out)

    def test_m7_comparison_is_pinned_reproducible_and_repository_scoped(self):
        alpha = [Chunk("alpha/repo", "a", "", 1, 1, "target rareword")]
        beta = [Chunk("beta/repo", f"b{i}", "", i + 1, i + 1,
                      "target rareword " + ("noise " * 100)) for i in range(10)]
        reference = {"questions": [
            {"id": "M7-F01", "category": "known_failure", "repository": "alpha/repo",
             "question": "target rareword", "answerable": True,
             "evidence": [{"repository": "alpha/repo", "start_line": 1, "end_line": 1}]},
            {"id": "M7-U01", "category": "additional", "repository": "beta/repo",
             "question": "not present", "answerable": False, "evidence": []},
        ]}
        first = compare_repository_search_methods(reference,
                                                  {"alpha/repo": alpha, "beta/repo": beta}, limit=3)
        second = compare_repository_search_methods(reference,
                                                   {"alpha/repo": alpha, "beta/repo": beta}, limit=3)
        self.assertEqual(first, second)
        self.assertEqual(first.cases[0].overlap_rank, 1)
        self.assertEqual(first.cases[0].bm25_rank, 1)
        self.assertEqual(first.overlap.unanswerable_with_hits, 0)
        self.assertEqual(first.bm25.unanswerable_with_hits, 0)

    def test_m7_cli_runs_repeatably_and_never_uses_network_or_gemini(self):
        flask_text = "# Flask\n\n## Server\n\nRun `flask run` to start the server.\n"
        httpx_text = "# HTTPX\n\n## Async\n\nHTTPX supports async clients.\n"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = ImportStore(root)
            for repository, commit, text in (("pallets/flask", "a" * 40, flask_text),
                                             ("encode/httpx", "b" * 40, httpx_text)):
                record, data = self.make_record(repository, commit, text)
                store.save(record, data)
            reference = {
                "version": 1, "max_chars": 1200, "top_k": 3,
                "repositories": {
                    "pallets/flask": {"path": "README.md", "commit": "a" * 40,
                                      "blob_sha": git_blob_sha(flask_text)},
                    "encode/httpx": {"path": "README.md", "commit": "b" * 40,
                                     "blob_sha": git_blob_sha(httpx_text)},
                },
                "questions": [
                    {"id": "M7-F01", "category": "known_failure", "language": "en",
                     "repository": "pallets/flask", "question": "flask run server", "answerable": True,
                     "evidence": [{"repository": "pallets/flask", "start_line": 5, "end_line": 5}]},
                    {"id": "M7-U01", "category": "additional", "language": "de",
                     "repository": "encode/httpx", "question": "GraphQL API", "answerable": False,
                     "evidence": []},
                ],
            }
            ref_path = root / "m7.json"
            ref_path.write_text(json.dumps(reference), encoding="utf-8")
            self.assertEqual(len(load_m7_reference(ref_path)["questions"]), 2)
            with patch.object(cli, "DEFAULT_M7_QUESTIONS", ref_path):
                result1 = self.run_cli(root, ["--compare-m7-search"])
                result2 = self.run_cli(root, ["--compare-m7-search"])
        self.assertEqual(result1[0], 0, result1[2])
        self.assertEqual(result2[0], 0, result2[2])
        self.assertEqual(result1[1], result2[1])
        self.assertIn("bekannter Fehlerfall", result1[1])
        self.assertIn("unbeantwortbare Fragen mit Treffern", result1[1])
        result1[3].assert_not_called()
        result2[3].assert_not_called()

    def test_m7_cli_rejects_missing_or_mismatched_import_without_download(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ref_path = Path(__file__).resolve().parents[1] / "data/evaluation/m7_questions.json"
            with patch.object(cli, "DEFAULT_M7_QUESTIONS", ref_path):
                status, _, errors, _ = self.run_cli(root, ["--compare-m7-search"])
            self.assertEqual(status, 1)
            self.assertIn("fehlt lokal", errors)

            store = ImportStore(root)
            record, data = self.make_record("pallets/flask", "a" * 40, "# Different README\n")
            store.save(record, data)
            with patch.object(cli, "DEFAULT_M7_QUESTIONS", ref_path):
                status, _, errors, _ = self.run_cli(root, ["--compare-m7-search"])
            self.assertEqual(status, 1)
            self.assertIn("weicht bei Pfad, Commit oder Blob", errors)


if __name__ == "__main__":
    unittest.main()
