"""Offline RAG checks with simulated Gemini SDK responses and transport."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from google import genai
import httpx2

from repo_assistant import cli
from repo_assistant.documents import Chunk, read_document, split_markdown
from repo_assistant.evaluation import load_questions
from repo_assistant.generation import (
    ANSWER_SCHEMA, MAX_COMPLETION_TOKENS, MAX_CONTEXT_CHARS, MAX_RESPONSE_BYTES, TIMEOUT_SECONDS,
    UNANSWERABLE_ANSWER, GenerationError, GeminiClient, generate_answer, prepare_passages,
)
from repo_assistant.retrieval import Hit, search


ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = ROOT / "data/documents/requests.README.md"
QUESTIONS = ROOT / "data/evaluation/questions.json"
SOURCE_URL = "https://github.com/psf/requests/blob/3c7baaa05ab4aa49cc819ce3a819d260de19c157/README.md"


class FakeClient:
    def __init__(self, response: dict):
        self.response = response
        self.calls: list[list[dict[str, str]]] = []

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return json.dumps(self.response)


class GenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        text = read_document(DOCUMENT)
        cls.reference = load_questions(QUESTIONS, DOCUMENT, text)
        cls.chunks = split_markdown(text, DOCUMENT.stem)

    def case_hits(self, question_id: str) -> tuple[str, list[Hit]]:
        question = next(case["question"] for case in self.reference["questions"] if case["id"] == question_id)
        return question, search(question, self.chunks)

    def test_answered_reference_question_uses_only_selected_passages(self) -> None:
        question, hits = self.case_hits("Q01")
        client = FakeClient({"answerable": True, "answer": "Mit `python -m pip install requests` installieren.", "sources": ["S1"]})
        result = generate_answer(question, hits, client, SOURCE_URL)
        self.assertTrue(result.answerable)
        self.assertEqual(result.sources[0].url, SOURCE_URL + "#L30-L39")
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(client.calls[0][0]["role"], "system")
        self.assertIn(question, client.calls[0][1]["content"])
        self.assertIn("[S1]", client.calls[0][1]["content"])
        self.assertIn("python -m pip install requests", client.calls[0][1]["content"])
        self.assertNotIn("GEMINI_API_KEY", str(client.calls))

    def test_no_evidence_skips_client(self) -> None:
        question, hits = self.case_hits("Q05")
        self.assertEqual(hits, [])
        client = FakeClient({"answerable": True, "answer": "invented", "sources": ["S1"]})
        result = generate_answer(question, hits, client, SOURCE_URL)
        self.assertTrue(result.no_hits)
        self.assertEqual(client.calls, [])

    def test_word_hits_can_still_be_unanswerable(self) -> None:
        question, hits = self.case_hits("Q10")
        self.assertTrue(hits)
        client = FakeClient({"answerable": False, "answer": "Die Lizenz steht nicht im gesamten README.", "sources": []})
        result = generate_answer(question, hits, client, SOURCE_URL)
        self.assertFalse(result.answerable)
        self.assertEqual(result.answer, UNANSWERABLE_ANSWER)
        self.assertEqual(result.sources, [])
        self.assertTrue(result.passages)
        self.assertEqual(len(client.calls), 1)

    def test_unknown_or_missing_source_rejects_answer(self) -> None:
        question, hits = self.case_hits("Q01")
        for response in [
            {"answerable": True, "answer": "Installiere mit pip.", "sources": []},
            {"answerable": True, "answer": "Installiere mit pip [S9].", "sources": ["S1"]},
        ]:
            with self.subTest(response=response):
                with self.assertRaisesRegex(GenerationError, "Quellenkennungen"):
                    generate_answer(question, hits, FakeClient(response), SOURCE_URL)

    def test_context_limit_keeps_whole_lines_and_source_mapping(self) -> None:
        huge = Chunk("doc", "huge", "Long", 1, 1, "x" * (MAX_CONTEXT_CHARS + 1))
        small = Chunk("doc", "small", "Short", 2, 2, "useful\n")
        passages, context = prepare_passages([Hit(1, 2, huge), Hit(2, 1, small)], SOURCE_URL)
        self.assertLessEqual(len(context), MAX_CONTEXT_CHARS)
        self.assertEqual([(item.source_id, item.hit.chunk.chunk_id) for item in passages], [("S1", "small")])

    def setUp(self) -> None:
        guard = patch("socket.socket.connect", side_effect=AssertionError("External network forbidden"))
        guard.start()
        self.addCleanup(guard.stop)

    @contextmanager
    def sdk_transport(self, handler):
        """Use the real SDK, with HTTP replaced by an in-memory transport."""
        calls, options = [], []
        real_client = genai.Client
        def transport(request):
            calls.append(request)
            return handler(request)
        def factory(**kwargs):
            options.append(kwargs)
            http_client = httpx2.Client(transport=httpx2.MockTransport(transport))
            self.addCleanup(http_client.close)
            kwargs["http_options"].httpx_client = http_client
            return real_client(**kwargs)
        with patch.dict(os.environ, {}, clear=True), patch("google.genai.Client", side_effect=factory):
            yield calls, options

    @staticmethod
    def sdk_response(text=None, finish="STOP"):
        answer = {"answerable": True, "answer": "Installiere mit pip. [S1]", "sources": ["S1"]}
        return {"candidates": [{
            "content": {"role": "model", "parts": [{"text": text if text is not None else json.dumps(answer)}]},
            "finishReason": finish,
        }]}

    def test_sdk_sends_one_bounded_request_and_preserves_sources(self) -> None:
        question, hits = self.case_hits("Q01")
        model = "gemini-3.5-flash-lite"
        with self.sdk_transport(lambda request: httpx2.Response(200, json=self.sdk_response())) as (calls, options):
            result = generate_answer(question, hits, GeminiClient("dummy-key", model), SOURCE_URL)
        self.assertEqual(result.sources[0].url, SOURCE_URL + "#L30-L39")
        self.assertEqual(len(calls), 1)
        self.assertEqual(str(calls[0].url), f"https://generativelanguage.googleapis.com/v1/models/{model}:generateContent")
        self.assertFalse(options[0]["enterprise"])
        http_options = options[0]["http_options"]
        self.assertEqual(http_options.timeout, TIMEOUT_SECONDS * 1000)
        self.assertEqual(http_options.retry_options.attempts, 1)
        self.assertTrue(all(value == TIMEOUT_SECONDS for value in calls[0].extensions["timeout"].values()))
        payload = json.loads(calls[0].content)
        config = payload["generationConfig"]
        self.assertEqual(config["maxOutputTokens"], MAX_COMPLETION_TOKENS)
        self.assertEqual(config["candidateCount"], 1)
        self.assertEqual(config["responseMimeType"], "application/json")
        self.assertEqual(config["responseJsonSchema"], ANSWER_SCHEMA)
        self.assertEqual(config["thinkingConfig"]["thinking_level"], "MINIMAL")
        self.assertNotIn("dummy-key", json.dumps(payload))
        self.assertIn(question, payload["contents"][0]["parts"][0]["text"])
        system_instruction = payload["systemInstruction"]["parts"][0]["text"]
        self.assertIn("Deutsch", system_instruction)
        self.assertIn("bereitgestellten Passagen", system_instruction)
        self.assertIn("gesamten README", system_instruction)
        self.assertFalse(payload.get("tools"))

    def test_api_errors_hide_sensitive_details_without_retries(self) -> None:
        question, hits = self.case_hits("Q01")
        cases = [(400, "Anfrage abgelehnt"), (401, "API-Schlüssel"), (402, "keinen bezahlten Tarif"),
                 (403, "Projektberechtigung"), (404, "GEMINI_MODEL"), (429, "Kontingent"),
                 (500, "internen Fehler"), (503, "überlastet"), (504, "Zeitüberschreitung")]
        for status, expected in cases:
            with self.subTest(status=status):
                body = {"error": {"code": status, "status": "secret-status", "message": "secret-message dummy-key"}}
                with self.sdk_transport(lambda request: httpx2.Response(status, json=body)) as (calls, _):
                    with self.assertRaises(GenerationError) as raised:
                        generate_answer(question, hits, GeminiClient("dummy-key", "gemini-3.5-flash-lite"), SOURCE_URL)
                self.assertEqual(len(calls), 1)
                self.assertIn(f"HTTP {status}", str(raised.exception))
                self.assertIn(expected, str(raised.exception))
                self.assertNotIn("secret", str(raised.exception))
                self.assertNotIn("dummy-key", str(raised.exception))

    def test_network_and_sdk_failures_hide_sensitive_details(self) -> None:
        question, hits = self.case_hits("Q01")
        cases = [(httpx2.ReadTimeout("secret-url dummy-key"), "30 Sekunden"),
                 (httpx2.ConnectError("secret-url dummy-key"), "Netzwerkfehler"),
                 (RuntimeError("secret-sdk dummy-key"), "fehlgeschlagen")]
        for failure, expected in cases:
            with self.subTest(expected=expected):
                def handler(request):
                    raise failure
                with self.sdk_transport(handler) as (calls, _):
                    with self.assertRaises(GenerationError) as raised:
                        generate_answer(question, hits, GeminiClient("dummy-key", "gemini-3.5-flash-lite"), SOURCE_URL)
                self.assertEqual(len(calls), 1)
                self.assertIn(expected, str(raised.exception))
                self.assertNotIn("secret", str(raised.exception))
                self.assertNotIn("dummy-key", str(raised.exception))

    def test_blocked_truncated_and_continued_answers_are_rejected(self) -> None:
        question, hits = self.case_hits("Q01")
        continuation = self.sdk_response(finish="CONTINUATION")
        continuation["candidates"][0]["continuationToken"] = "dG9rZW4="
        cases = [(self.sdk_response(finish="MAX_TOKENS"), "Längenlimit"),
                 (self.sdk_response(finish="SAFETY"), "blockiert"),
                 (continuation, "vollständige Antwort"),
                 ({"promptFeedback": {"blockReason": "SAFETY"}}, "blockiert"),
                 ({"candidates": []}, "keine eindeutige Textantwort"),
                 (self.sdk_response(text=""), "leer")]
        for response, expected in cases:
            with self.subTest(expected=expected):
                with self.sdk_transport(lambda request: httpx2.Response(200, json=response)) as (calls, _):
                    with self.assertRaisesRegex(GenerationError, expected):
                        generate_answer(question, hits, GeminiClient("dummy-key", "gemini-3.5-flash-lite"), SOURCE_URL)
                self.assertEqual(len(calls), 1)

    def test_invalid_json_and_unknown_sources_still_fail_with_sdk(self) -> None:
        question, hits = self.case_hits("Q01")
        cases = [("not JSON secret-response", "JSON-Format"), ("[]", "erwartete Format"),
                 (json.dumps({"answerable": "yes", "answer": "wrong", "sources": []}), "erwartete Format"),
                 (json.dumps({"answerable": True, "answer": "secret-response [S9]", "sources": ["S9"]}), "Quellenkennungen"),
                 ("x" * (MAX_RESPONSE_BYTES + 1), "unerwartet groß")]
        for text, expected in cases:
            with self.subTest(expected=expected):
                with self.sdk_transport(lambda request: httpx2.Response(200, json=self.sdk_response(text=text))):
                    with self.assertRaisesRegex(GenerationError, expected) as raised:
                        generate_answer(question, hits, GeminiClient("dummy-key", "gemini-3.5-flash-lite"), SOURCE_URL)
                self.assertNotIn("secret-response", str(raised.exception))

    def test_environment_requires_only_gemini_key_and_model(self) -> None:
        for values, expected in [({}, "GEMINI_API_KEY"), ({"GEMINI_API_KEY": "dummy"}, "GEMINI_MODEL")]:
            with self.subTest(values=values), patch.dict(os.environ, values, clear=True):
                with self.assertRaisesRegex(GenerationError, expected):
                    GeminiClient.from_environment()
        with patch.dict(os.environ, {"GEMINI_API_KEY": "dummy", "GEMINI_MODEL": "gemini-3.5-flash-lite"}, clear=True):
            self.assertIsInstance(GeminiClient.from_environment(), GeminiClient)

    def test_terminal_sdk_error_keeps_passages_and_hides_secrets(self) -> None:
        for status in [403, 429]:
            with self.subTest(status=status):
                output, err = io.StringIO(), io.StringIO()
                body = {"error": {"code": status, "message": "secret-message dummy-key"}}
                with self.sdk_transport(lambda request: httpx2.Response(status, json=body)) as (calls, _), \
                     patch.object(cli.GeminiClient, "from_environment", return_value=GeminiClient("dummy-key", "gemini-3.5-flash-lite")), \
                     patch.object(sys, "argv", ["repo_assistant.cli", "--answer", "How do I install Requests with pip?"]), \
                     redirect_stdout(output), redirect_stderr(err):
                    self.assertEqual(cli.main(), 1)
                self.assertEqual(len(calls), 1)
                self.assertIn(f"HTTP {status}", err.getvalue())
                self.assertIn("Gefundene Textstellen", output.getvalue())
                self.assertIn(":L30-L39", output.getvalue())
                self.assertIn("python -m pip install requests", output.getvalue())
                for secret in ["secret-message", "dummy-key", "Authorization"]:
                    self.assertNotIn(secret, output.getvalue() + err.getvalue())

    def test_terminal_live_test_uses_gemini_once_offline(self) -> None:
        output = io.StringIO()
        with self.sdk_transport(lambda request: httpx2.Response(200, json=self.sdk_response())) as (calls, _), \
             patch.object(cli.GeminiClient, "from_environment", return_value=GeminiClient("dummy-key", "gemini-3.5-flash-lite")), \
             patch.object(sys, "argv", ["repo_assistant.cli", "--live-test"]), \
             redirect_stdout(output), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(), 0)
        self.assertEqual(len(calls), 1)
        self.assertIn("#L30-L39", output.getvalue())
        self.assertIn("Live-Test: Antwort empfangen", output.getvalue())

    def test_terminal_no_hits_skips_client_and_invalid_sources_show_passages(self) -> None:
        client = FakeClient({"answerable": True, "answer": "Erfunden [S9].", "sources": ["S9"]})
        output = io.StringIO()
        with patch.object(sys, "argv", ["repo_assistant.cli", "--answer", "Kann die Bibliothek Verbindungen wiederverwenden?"]), \
             patch.object(cli.GeminiClient, "from_environment", return_value=client) as factory, \
             redirect_stdout(output):
            self.assertEqual(cli.main(), 0)
        self.assertIn("kein API-Aufruf", output.getvalue())
        self.assertEqual(client.calls, [])
        factory.assert_not_called()
        output, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["repo_assistant.cli", "--answer", "Welche Lizenz hat Requests?"]), \
             patch.object(cli.GeminiClient, "from_environment", return_value=client), \
             redirect_stdout(output), redirect_stderr(err):
            self.assertEqual(cli.main(), 1)
        self.assertIn("Quellenkennungen", err.getvalue())
        self.assertIn("Gefundene Textstellen", output.getvalue())
        self.assertNotIn("Erfunden", output.getvalue())


if __name__ == "__main__":
    unittest.main()
