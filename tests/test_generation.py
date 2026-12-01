"""Offline RAG checks with simulated Groq responses and transport."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib import error

from repo_assistant import cli
from repo_assistant.documents import Chunk, read_document, split_markdown
from repo_assistant.evaluation import load_questions
from repo_assistant.generation import (
    API_URL, MAX_COMPLETION_TOKENS, MAX_CONTEXT_CHARS, MAX_ERROR_BYTES, TIMEOUT_SECONDS,
    GenerationError, GroqClient, generate_answer, prepare_passages,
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
        self.assertNotIn("GROQ_API_KEY", str(client.calls))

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
        client = FakeClient({"answerable": False, "answer": "Die Lizenz steht nicht im bereitgestellten README.", "sources": []})
        result = generate_answer(question, hits, client, SOURCE_URL)
        self.assertFalse(result.answerable)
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

    def test_client_sends_one_bounded_request_without_retries(self) -> None:
        calls = []
        def transport(request, timeout):
            calls.append((request, timeout))
            response = {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}
            return io.BytesIO(json.dumps(response).encode("utf-8"))
        client = GroqClient("dummy-key", "openai/gpt-oss-20b", transport)
        self.assertEqual(client.complete([{"role": "user", "content": "test"}]), "{}")
        self.assertEqual(len(calls), 1)
        payload = json.loads(calls[0][0].data)
        self.assertEqual(calls[0][1], TIMEOUT_SECONDS)
        self.assertEqual(payload["max_completion_tokens"], MAX_COMPLETION_TOKENS)
        self.assertEqual(payload["reasoning_effort"], "low")
        self.assertEqual(payload["response_format"], {"type": "json_object"})

    def test_provider_failures_do_not_echo_secret_or_response(self) -> None:
        failures = [
            (error.HTTPError(API_URL, 400, "secret-provider-body", None, None), "Modell oder Anfrage"),
            (error.HTTPError(API_URL, 401, "secret-provider-body", None, None), "API-Schlüssel"),
            (error.HTTPError(API_URL, 402, "secret-provider-body", None, None), "keinen kostenpflichtigen Tarif"),
            (error.HTTPError(API_URL, 403, "secret-provider-body", None, None), "GROQ_FREE_TIER_CONFIRMED=1 beweist den Zugang nicht"),
            (error.HTTPError(API_URL, 429, "secret-provider-body", None, None), "Rate-Limit"),
            (error.HTTPError(API_URL, 404, "secret-provider-body", None, None), "Modell"),
            (TimeoutError(), "30 Sekunden"),
            (error.URLError(TimeoutError()), "30 Sekunden"),
            (error.URLError("secret-provider-body"), "Netzwerkfehler"),
        ]
        for failure, expected in failures:
            with self.subTest(expected=expected):
                def transport(request, timeout):
                    raise failure
                with self.assertRaises(GenerationError) as raised:
                    GroqClient("dummy-key", "openai/gpt-oss-20b", transport).complete([])
                self.assertIn(expected, str(raised.exception))
                self.assertNotIn("secret-provider-body", str(raised.exception))
                self.assertNotIn("dummy-key", str(raised.exception))
                if isinstance(failure, error.HTTPError) and failure.code == 403:
                    self.assertIn("Settings → Organization → Limits", str(raised.exception))
                    self.assertIn("Settings → Projects → Limits", str(raised.exception))
                    self.assertIn("kein Modellwechsel", str(raised.exception))

    def test_truncated_provider_answer_is_rejected(self) -> None:
        def transport(request, timeout):
            response = {"choices": [{"finish_reason": "length", "message": {"content": "partial"}}]}
            return io.BytesIO(json.dumps(response).encode("utf-8"))
        with self.assertRaisesRegex(GenerationError, "Längenlimit"):
            GroqClient("dummy-key", "openai/gpt-oss-20b", transport).complete([])

    def test_http_permission_details_distinguish_organization_and_project(self) -> None:
        for code, hint in [
            ("model_permission_blocked_org", "Die Organisation sperrt dieses Modell."),
            ("model_permission_blocked_project", "Das Projekt sperrt dieses Modell."),
        ]:
            with self.subTest(code=code):
                body = io.BytesIO(json.dumps({"error": {
                    "code": code, "type": "permissions_error", "message": "secret-provider-message",
                }, "headers": {"Authorization": "secret-header"}}).encode())
                failure = error.HTTPError(API_URL, 403, "secret-reason", {"X-Secret": "secret-header"}, body)
                with patch("repo_assistant.generation.request.urlopen", side_effect=failure) as transport:
                    with self.assertRaises(GenerationError) as raised:
                        GroqClient("dummy-key", "configured-model").complete([])
                message = str(raised.exception)
                self.assertIn(f"HTTP 403; Fehlercode: {code}", message)
                self.assertIn("Fehlertyp: permissions_error", message)
                self.assertIn(hint, message)
                for secret in ["secret-provider-message", "secret-header", "secret-reason", "dummy-key", "Authorization"]:
                    self.assertNotIn(secret, message)
                transport.assert_called_once()
                self.assertEqual(json.loads(transport.call_args.args[0].data)["model"], "configured-model")
                self.assertTrue(body.closed)

    def test_http_missing_or_invalid_details_use_safe_fallback(self) -> None:
        bodies = [
            b"", b"not JSON secret-body", b"\xff", b"[]", b"null", b"{}",
            b'{"error": null}', b'{"error": []}', b'{"error": {}}',
            json.dumps({"error": {"code": 42, "type": ["permissions_error"]}}).encode(),
            json.dumps({"error": {"code": "secret_identifier", "type": "secret_identifier"}}).encode(),
            json.dumps({"error": {"code": "model_permission_blocked_org\nsecret-body", "type": False}}).encode(),
            json.dumps({"error": {"code": "model_permission_blocked_org", "type": "permissions_error"},
                        "padding": "x" * MAX_ERROR_BYTES}).encode(),
        ]
        for raw in bodies:
            with self.subTest(body_length=len(raw)):
                body = io.BytesIO(raw)
                with patch.object(body, "read", wraps=body.read) as read:
                    failure = error.HTTPError(API_URL, 403, "secret-reason", None, body)
                    with patch("repo_assistant.generation.request.urlopen", side_effect=failure):
                        with self.assertRaises(GenerationError) as raised:
                            GroqClient("dummy-key", "configured-model").complete([])
                    read.assert_called_once_with(MAX_ERROR_BYTES + 1)
                message = str(raised.exception)
                self.assertIn("fehlender Berechtigung", message)
                self.assertIn("Diagnose: HTTP 403", message)
                self.assertNotIn("Fehlercode:", message)
                self.assertNotIn("Fehlertyp:", message)
                self.assertNotIn("secret", message)
                self.assertNotIn("dummy-key", message)

        with patch("repo_assistant.generation.request.urlopen") as transport:
            failure = error.HTTPError(API_URL, 403, "secret-reason", None, io.BytesIO())
            with patch.object(failure, "read", side_effect=OSError("secret-read-error")):
                transport.side_effect = failure
                with self.assertRaisesRegex(GenerationError, "Diagnose: HTTP 403") as raised:
                    GroqClient("dummy-key", "configured-model").complete([])
                self.assertNotIn("secret-read-error", str(raised.exception))

    def test_http_error_fields_are_validated_independently(self) -> None:
        for fields, expected, missing in [
            ({"code": "model_permission_blocked_project", "type": "secret-type"},
             "Fehlercode: model_permission_blocked_project", "Fehlertyp:"),
            ({"code": "secret-code", "type": "permissions_error"},
             "Fehlertyp: permissions_error", "Fehlercode:"),
        ]:
            with self.subTest(fields=fields):
                body = io.BytesIO(json.dumps({"error": fields}).encode())
                failure = error.HTTPError(API_URL, 403, "Forbidden", None, body)
                with patch("repo_assistant.generation.request.urlopen", side_effect=failure):
                    with self.assertRaises(GenerationError) as raised:
                        GroqClient("dummy-key", "configured-model").complete([])
                self.assertIn(expected, str(raised.exception))
                self.assertNotIn(missing, str(raised.exception))
                self.assertNotIn("secret", str(raised.exception))

    def test_terminal_http_error_keeps_passages_and_hides_secrets(self) -> None:
        for code in ["model_permission_blocked_org", "model_permission_blocked_project", None]:
            with self.subTest(code=code):
                fields = {"message": "secret-provider-message"}
                if code:
                    fields.update(code=code, type="permissions_error")
                body = io.BytesIO(json.dumps({"error": fields}).encode())
                failure = error.HTTPError(API_URL, 403, "secret-reason", None, body)
                output, errors = io.StringIO(), io.StringIO()
                with patch("repo_assistant.generation.request.urlopen", side_effect=failure) as transport, \
                     patch.object(cli.GroqClient, "from_environment", return_value=GroqClient("dummy-key", "configured-model")), \
                     patch.object(sys, "argv", ["repo_assistant.cli", "--answer", "How do I install Requests with pip?"]), \
                     redirect_stdout(output), redirect_stderr(errors):
                    self.assertEqual(cli.main(), 1)
                transport.assert_called_once()
                self.assertIn("HTTP 403", errors.getvalue())
                if code:
                    self.assertIn(code, errors.getvalue())
                self.assertIn("Gefundene Textstellen", output.getvalue())
                self.assertIn(":L30-L39", output.getvalue())
                self.assertIn("python -m pip install requests", output.getvalue())
                for secret in ["secret-provider-message", "secret-reason", "dummy-key", "Authorization"]:
                    self.assertNotIn(secret, output.getvalue() + errors.getvalue())

    def test_environment_requires_key_model_and_free_tier_confirmation(self) -> None:
        for values, expected in [
            ({}, "GROQ_API_KEY"),
            ({"GROQ_API_KEY": "dummy"}, "GROQ_MODEL"),
            ({"GROQ_API_KEY": "dummy", "GROQ_MODEL": "openai/gpt-oss-20b"}, "kein Nachweis des Zugangs"),
        ]:
            with self.subTest(values=values), patch.dict(os.environ, values, clear=True):
                with self.assertRaisesRegex(GenerationError, expected):
                    GroqClient.from_environment()

    def test_terminal_uses_simulated_client(self) -> None:
        client = FakeClient({"answerable": True, "answer": "`pip install requests` [S1].", "sources": ["S1"]})
        output = io.StringIO()
        with patch.object(sys, "argv", ["repo_assistant.cli", "--answer", "How do I install Requests with pip?"]), \
             patch.object(cli.GroqClient, "from_environment", return_value=client), \
             redirect_stdout(output), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(), 0)
        self.assertIn("#L30-L39", output.getvalue())
        self.assertEqual(len(client.calls), 1)

    def test_terminal_no_hits_skips_client_and_invalid_sources_show_passages(self) -> None:
        client = FakeClient({"answerable": True, "answer": "Erfunden [S9].", "sources": ["S9"]})
        output = io.StringIO()
        with patch.object(sys, "argv", ["repo_assistant.cli", "--answer", "Kann die Bibliothek Verbindungen wiederverwenden?"]), \
             patch.object(cli.GroqClient, "from_environment", return_value=client), \
             redirect_stdout(output):
            self.assertEqual(cli.main(), 0)
        self.assertIn("kein API-Aufruf", output.getvalue())
        self.assertEqual(client.calls, [])

        output, errors = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["repo_assistant.cli", "--answer", "Welche Lizenz hat Requests?"]), \
             patch.object(cli.GroqClient, "from_environment", return_value=client), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(cli.main(), 1)
        self.assertIn("Quellenkennungen", errors.getvalue())
        self.assertIn("Gefundene Textstellen", output.getvalue())
        self.assertNotIn("Erfunden", output.getvalue())


if __name__ == "__main__":
    unittest.main()
