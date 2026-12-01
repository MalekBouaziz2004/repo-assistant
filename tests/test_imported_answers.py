"""Offline checks for Gemini answers grounded in one local repository import."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from repo_assistant import cli
from repo_assistant.evaluation import git_blob_sha
from repo_assistant.generation import GenerationError, UNANSWERABLE_ANSWER
from repo_assistant.github_import import ImportStore, source_url


FLASK_COMMIT = "a" * 40
OTHER_COMMIT = "b" * 40
FLASK_TEXT = (
    "# Flask\n\n"
    "To start the development server, run `flask --app hello run`.\n"
    "This starts the local Flask application.\n"
)
OTHER_TEXT = "# Other project\n\nOTHER SECRET: this server command is unrelated.\n"
QUESTION = "Which command starts the Flask development server?"


class SimulatedGemini:
    def __init__(self, response: dict | Exception):
        self.response = response
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        if isinstance(self.response, Exception):
            raise self.response
        return json.dumps(self.response)


class ImportedAnswerTests(unittest.TestCase):
    def make_record(self, repository: str, commit: str, text: str,
                    path: str = "README.md") -> tuple[dict, bytes]:
        data = text.encode("utf-8")
        blob_sha = git_blob_sha(text)
        record = {
            "repository": repository,
            "repository_url": f"https://github.com/{repository}",
            "path": path,
            "commit": commit,
            "blob_sha": blob_sha,
            "source_url": source_url(repository, commit, path),
            "imported_at": "2026-12-01T00:00:00+00:00",
            "last_import_failed": False,
            "last_seen_commit": commit,
        }
        return record, data

    def invoke(self, directory: Path, arguments: list[str], client=None):
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(cli, "DEFAULT_IMPORTS", directory), \
             patch.object(cli, "GitHubClient", side_effect=AssertionError("GitHub must stay offline")), \
             patch.object(cli.GeminiClient, "from_environment", return_value=client) as factory, \
             patch.object(sys, "argv", ["repo_assistant.cli", *arguments]), \
             redirect_stdout(output), redirect_stderr(errors):
            status = cli.main()
        return status, output.getvalue(), errors.getvalue(), factory

    def test_answer_uses_only_selected_repository_and_links_its_commit_lines(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = ImportStore(Path(temporary))
            flask, flask_data = self.make_record("pallets/flask", FLASK_COMMIT, FLASK_TEXT)
            other, other_data = self.make_record("example/other", OTHER_COMMIT, OTHER_TEXT)
            store.save(flask, flask_data)
            store.save(other, other_data)
            client = SimulatedGemini({
                "answerable": True,
                "answer": "Führe `flask --app hello run` aus.",
                "sources": ["S1"],
            })

            status, output, errors, factory = self.invoke(
                Path(temporary), ["--answer-imports", QUESTION, "--repository", "pallets/flask"], client,
            )

        expected_link = (f"https://github.com/pallets/flask/blob/{FLASK_COMMIT}/README.md"
                         "#L1-L4")
        self.assertEqual(status, 0, errors)
        self.assertEqual(len(client.calls), 1)
        self.assertIn("pallets/flask | README.md | Commit " + FLASK_COMMIT, output)
        self.assertIn("Aktualität: Stand beim Import aktuell", output)
        self.assertIn(expected_link, output)
        self.assertIn("Führe `flask --app hello run` aus.", output)
        self.assertIn("flask --app hello run", client.calls[0][1]["content"])
        self.assertNotIn("OTHER SECRET", client.calls[0][1]["content"])
        factory.assert_called_once()

    def test_answer_requires_repository_and_missing_import_never_creates_client(self):
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["repo_assistant.cli", "--answer-imports", QUESTION]), \
             redirect_stdout(output), redirect_stderr(errors):
            with self.assertRaises(SystemExit) as raised:
                cli.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("benötigt --repository", errors.getvalue())

        with tempfile.TemporaryDirectory() as temporary:
            status, output, errors, factory = self.invoke(
                Path(temporary), ["--answer-imports", QUESTION, "--repository", "pallets/flask"],
            )
        self.assertEqual(status, 1)
        self.assertIn("ist nicht importiert", errors)
        factory.assert_not_called()

    def test_corrupt_provenance_or_blob_never_calls_gemini(self):
        for corruption in ("source_url", "blob"):
            with self.subTest(corruption=corruption), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                store = ImportStore(root)
                record, data = self.make_record("pallets/flask", FLASK_COMMIT, FLASK_TEXT)
                store.save(record, data)
                if corruption == "source_url":
                    payload = json.loads(store.manifest.read_text(encoding="utf-8"))
                    payload["repositories"]["pallets/flask"]["source_url"] = "https://evil.example/"
                    store.manifest.write_text(json.dumps(payload), encoding="utf-8")
                else:
                    blob = root / "objects" / (record["blob_sha"] + ".readme")
                    blob.write_text("tampered", encoding="utf-8")
                status, output, errors, factory = self.invoke(
                    root, ["--answer-imports", QUESTION, "--repository", "pallets/flask"],
                )
                self.assertEqual(status, 1)
                if corruption == "source_url":
                    self.assertIn("Importmetadaten sind beschädigt", errors)
                else:
                    self.assertIn("wurde verändert", errors)
                factory.assert_not_called()

    def test_existing_stale_import_warning_is_shown_without_remote_check(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = ImportStore(root)
            record, data = self.make_record("pallets/flask", FLASK_COMMIT, FLASK_TEXT)
            store.save(record, data)
            payload = json.loads(store.manifest.read_text(encoding="utf-8"))
            payload["repositories"]["pallets/flask"]["last_import_failed"] = True
            payload["repositories"]["pallets/flask"]["last_seen_commit"] = OTHER_COMMIT
            store.manifest.write_text(json.dumps(payload), encoding="utf-8")
            status, output, errors, factory = self.invoke(
                root, ["--answer-imports", "unrelated lunar query", "--repository", "pallets/flask"],
            )
        self.assertEqual(status, 0, errors)
        self.assertIn("VERALTET", output)
        self.assertIn(OTHER_COMMIT[:12], output)
        self.assertIn("kein Gemini-Aufruf", output)
        factory.assert_not_called()

    def test_no_hits_skips_gemini_and_gemini_failure_keeps_commit_links_and_passages(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = ImportStore(Path(temporary))
            record, data = self.make_record("pallets/flask", FLASK_COMMIT, FLASK_TEXT)
            store.save(record, data)
            status, output, errors, factory = self.invoke(
                Path(temporary), ["--answer-imports", "unrelated lunar query", "--repository", "pallets/flask"],
            )
            self.assertEqual(status, 0, errors)
            self.assertIn("kein Gemini-Aufruf", output)
            factory.assert_not_called()

            failing = SimulatedGemini(GenerationError("Simulierter Gemini-Fehler"))
            status, output, errors, _ = self.invoke(
                Path(temporary), ["--answer-imports", QUESTION, "--repository", "pallets/flask"], failing,
            )
        self.assertEqual(status, 1)
        self.assertIn("Simulierter Gemini-Fehler", errors)
        self.assertIn("Gefundene Textstellen", output)
        self.assertIn("flask --app hello run", output)
        self.assertIn(f"blob/{FLASK_COMMIT}/README.md#L1-L4", output)
        self.assertEqual(len(failing.calls), 1)

    def test_unknown_source_identifier_is_rejected_and_passages_remain_visible(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = ImportStore(Path(temporary))
            record, data = self.make_record("pallets/flask", FLASK_COMMIT, FLASK_TEXT)
            store.save(record, data)
            client = SimulatedGemini({
                "answerable": True, "answer": "Unbelegt [S9].", "sources": ["S9"],
            })
            status, output, errors, _ = self.invoke(
                Path(temporary), ["--answer-imports", QUESTION, "--repository", "pallets/flask"], client,
            )
        self.assertEqual(status, 1)
        self.assertIn("Quellenkennungen", errors)
        self.assertNotIn("Unbelegt", output)
        self.assertIn("Gefundene Textstellen", output)
        self.assertIn(f"blob/{FLASK_COMMIT}/README.md#L1-L4", output)

    def test_unanswerable_global_claim_is_replaced_and_hits_stay_visible(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = ImportStore(Path(temporary))
            record, data = self.make_record("pallets/flask", FLASK_COMMIT, FLASK_TEXT)
            store.save(record, data)
            client = SimulatedGemini({
                "answerable": False,
                "answer": "Die Information fehlt im gesamten README.",
                "sources": [],
            })
            status, output, errors, _ = self.invoke(
                Path(temporary),
                ["--answer-imports", "Does Flask describe Kubernetes deployment?",
                 "--repository", "pallets/flask"],
                client,
            )
        self.assertEqual(status, 0, errors)
        self.assertIn(UNANSWERABLE_ANSWER, output)
        self.assertNotIn("im gesamten README", output)
        self.assertIn("Gefundene Textstellen", output)
        self.assertIn("flask --app hello run", output)
        self.assertIn(f"blob/{FLASK_COMMIT}/README.md#L1-L4", output)
        self.assertEqual(len(client.calls), 1)


if __name__ == "__main__":
    unittest.main()
