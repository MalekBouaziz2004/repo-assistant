"""Offline shared-service and Streamlit AppTest coverage for M8."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from repo_assistant.documents import Chunk
from repo_assistant.evaluation import git_blob_sha
from repo_assistant.generation import GenerationError
from repo_assistant.github_import import ImportStore, source_url
from repo_assistant.imported import (
    answer_imported_search, load_imported_document, search_imported_document,
)
from repo_assistant.retrieval import Hit


try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest = None


class FakeGemini:
    def __init__(self, response=None):
        self.calls = []
        self.response = response or {
            "answerable": True, "answer": "Führe flask run aus. [S1]", "sources": ["S1"],
        }

    def complete(self, messages):
        self.calls.append(messages)
        if isinstance(self.response, Exception):
            raise self.response
        return json.dumps(self.response)


def make_record(repository: str, commit: str, text: str) -> tuple[dict, bytes]:
    blob = git_blob_sha(text)
    return ({
        "repository": repository,
        "repository_url": f"https://github.com/{repository}",
        "path": "README.md",
        "commit": commit,
        "blob_sha": blob,
        "source_url": source_url(repository, commit, "README.md"),
        "imported_at": "2026-12-01T00:00:00+00:00",
        "last_import_failed": False,
        "last_seen_commit": commit,
    }, text.encode("utf-8"))


class ImportedServiceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.store = ImportStore(Path(self.temporary.name))
        self.text = "# Flask\n\n## Server\n\nRun `flask run` to start the server.\n"
        self.record, data = make_record("pallets/flask", "a" * 40, self.text)
        self.store.save(self.record, data)

    def tearDown(self):
        self.temporary.cleanup()

    def test_local_search_is_shared_and_never_creates_a_model_client(self):
        document = load_imported_document("pallets/flask", self.store)
        with patch("repo_assistant.imported.GeminiClient.from_environment",
                   side_effect=AssertionError("search must not create Gemini client")) as factory:
            result = search_imported_document(document, "flask run server", "overlap")
        self.assertTrue(any(hit.chunk.start_line == 3 for hit in result.hits))
        self.assertEqual(result.method, "overlap")
        factory.assert_not_called()

    def test_shared_answer_calls_fake_model_once_and_uses_verified_commit_link(self):
        document = load_imported_document("pallets/flask", self.store)
        search_result = search_imported_document(document, "flask run server", "bm25")
        client = FakeGemini()
        answer = answer_imported_search(search_result, client)
        self.assertEqual(len(client.calls), 1)
        self.assertIn("flask run", client.calls[0][1]["content"])
        self.assertEqual(answer.sources[0].url,
                         f"{self.record['source_url']}#L3-L5")

    def test_no_hits_return_without_client_creation_and_empty_question_is_clear(self):
        document = load_imported_document("pallets/flask", self.store)
        no_hits = search_imported_document(document, "unrelated lunar query")
        with patch("repo_assistant.imported.GeminiClient.from_environment",
                   side_effect=AssertionError("no hits must skip model")) as factory:
            result = answer_imported_search(no_hits)
        self.assertTrue(result.no_hits)
        factory.assert_not_called()
        with self.assertRaisesRegex(ValueError, "nicht leere Frage"):
            search_imported_document(document, "  ")


@unittest.skipIf(AppTest is None, "Streamlit optional dependency is not installed")
class StreamlitAppTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.store = ImportStore(Path(self.temporary.name))
        self.flask_text = "# Flask\n\n## Server\n\nRun `flask run` to start the server.\n"
        self.other_text = "# Other\n\n## Different\n\nThis document only describes a lunar index.\n"
        for repository, commit, text in (
            ("pallets/flask", "a" * 40, self.flask_text),
            ("example/other", "b" * 40, self.other_text),
        ):
            record, data = make_record(repository, commit, text)
            self.store.save(record, data)
        self.client = FakeGemini()

    def tearDown(self):
        self.temporary.cleanup()

    def start_app(self, response=None):
        from repo_assistant import imported, web_app

        self.client = FakeGemini(response)
        patches = [
            patch.object(web_app, "ImportStore", return_value=self.store),
            patch.object(imported.GeminiClient, "from_environment", return_value=self.client),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        return AppTest.from_file(str(app_path)).run()

    def test_search_is_local_and_reruns_do_not_call_gemini(self):
        at = self.start_app()
        self.assertFalse(at.exception)
        at.selectbox[0].set_value("pallets/flask").run()
        at.text_input[0].set_value("flask run server").run()
        self.assertEqual(self.client.calls, [])
        at.button[0].click().run()
        self.assertEqual(self.client.calls, [])
        self.assertTrue(any("Rang 1" in element.label for element in at.get("expander")))
        at.run()
        self.assertEqual(self.client.calls, [])

    def test_one_explicit_answer_then_reruns_or_input_changes_do_not_repeat_it(self):
        at = self.start_app()
        at.selectbox[0].set_value("pallets/flask").run()
        at.text_input[0].set_value("flask run server").run()
        at.button[1].click().run()
        self.assertEqual(len(self.client.calls), 1)
        self.assertTrue(any("Führe flask run aus" in str(item.value) for item in at.get("text")))
        expected_link = f"https://github.com/pallets/flask/blob/{'a' * 40}/README.md#L3-L5"
        self.assertTrue(any(link.proto.url == expected_link and "Quelle S1" in link.proto.label
                            for link in at.get("link_button")))
        at.run()
        at.radio[0].set_value("bm25").run()
        self.assertEqual(len(self.client.calls), 1)
        self.assertTrue(any("Eingaben haben sich geändert" in str(item.value)
                            for item in at.get("info")))

    def test_selected_repository_is_the_only_model_context(self):
        at = self.start_app()
        at.selectbox[0].set_value("example/other").run()
        at.text_input[0].set_value("lunar index").run()
        at.button[1].click().run()
        self.assertEqual(len(self.client.calls), 1)
        prompt = self.client.calls[0][1]["content"]
        self.assertIn("lunar index", prompt)
        self.assertNotIn("flask run", prompt)

    def test_unanswerable_fixed_message_and_provider_error_keep_passages(self):
        at = self.start_app({"answerable": False, "answer": "Die Info fehlt im gesamten README.", "sources": []})
        at.selectbox[0].set_value("pallets/flask").run()
        at.text_input[0].set_value("Does Flask describe Kubernetes deployment?").run()
        at.button[1].click().run()
        self.assertEqual(len(self.client.calls), 1)
        self.assertTrue(any("Die Frage lässt sich anhand der gefundenen Textstellen nicht beantworten."
                            in str(item.value) for item in at.get("text")))
        self.assertTrue(at.get("expander"))

        at = self.start_app(GenerationError("Simulierter sicherer Anbieterfehler"))
        at.selectbox[0].set_value("pallets/flask").run()
        at.text_input[0].set_value("flask run server").run()
        at.button[1].click().run()
        self.assertEqual(len(self.client.calls), 1)
        self.assertTrue(any("Simulierter sicherer Anbieterfehler" in str(item.value)
                            for item in at.error))
        self.assertTrue(at.get("expander"))


if __name__ == "__main__":
    unittest.main()
