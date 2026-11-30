"""Meaningful checks for search ranking and the pinned offline baseline."""

import locale
from pathlib import Path
import subprocess
import sys
import unittest

from repo_assistant.documents import Chunk, read_document, split_markdown
from repo_assistant.evaluation import compare_search_methods, evaluate, load_questions
from repo_assistant.retrieval import search, search_bm25, words


ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = ROOT / "data/documents/requests.README.md"
QUESTIONS = ROOT / "data/evaluation/questions.json"


def chunk(number: int, text: str) -> Chunk:
    return Chunk("test", f"test-{number}", "Heading", number, number, text)


class RetrievalTests(unittest.TestCase):
    def test_ranking_and_source_order_on_ties(self) -> None:
        chunks = [chunk(30, "alpha"), chunk(20, "alpha beta"), chunk(10, "alpha")]
        hits = search("alpha beta", chunks)
        self.assertEqual([(hit.chunk.start_line, hit.score) for hit in hits], [(20, 2), (10, 1), (30, 1)])
        self.assertEqual([hit.rank for hit in hits], [1, 2, 3])

    def test_normalization_and_no_match(self) -> None:
        self.assertEqual(words("ÜBER Café, cafe!"), {"uber", "cafe"})
        self.assertEqual(search("Zahlungen verbuchen", [chunk(1, "Connection Pooling")]), [])

    def test_empty_question(self) -> None:
        with self.assertRaisesRegex(ValueError, "nicht leere Frage"):
            search("  \t", [chunk(1, "alpha")])
        with self.assertRaisesRegex(ValueError, "nicht leere Frage"):
            search_bm25("  \t", [chunk(1, "alpha")])

    def test_bm25_rare_terms_can_outrank_more_word_overlaps(self) -> None:
        chunks = [
            Chunk("doc", "decoy", "", 1, 1, "alpha beta gamma"),
            Chunk("doc", "target", "", 2, 2, "alpha rareterm"),
            Chunk("doc", "common-1", "", 3, 3, "beta gamma"),
            Chunk("doc", "common-2", "", 4, 4, "beta gamma"),
        ]
        question = "alpha beta gamma rareterm"
        self.assertEqual(search(question, chunks)[0].chunk.chunk_id, "decoy")
        self.assertEqual(search_bm25(question, chunks)[0].chunk.chunk_id, "target")

    def test_bm25_ties_are_stable_and_no_match_stays_empty(self) -> None:
        chunks = [Chunk("z-doc", "later", "", 4, 4, "alpha"),
                  Chunk("a-doc", "earlier", "", 2, 2, "alpha")]
        self.assertEqual([hit.chunk.chunk_id for hit in search_bm25("alpha", chunks)], ["earlier", "later"])
        self.assertEqual(search_bm25("absent", chunks), [])

    def test_comparison_checks_exact_passage_and_counts_unanswerable_hits(self) -> None:
        chunks = [
            Chunk("repo", "evidence", "Install", 10, 12, "install package with pip"),
            Chunk("repo", "decoy", "Project", 20, 20, "package overview"),
        ]
        reference = {"questions": [
            {"id": "A", "question": "install package", "answerable": True,
             "evidence": [{"repository": "repo", "start_line": 11, "end_line": 12}]},
            {"id": "U", "question": "package license", "answerable": False, "evidence": []},
        ]}
        result = compare_search_methods(reference, chunks)
        self.assertEqual(result.overlap.found, 1)
        self.assertEqual(result.bm25.found, 1)
        self.assertEqual(result.overlap.unanswerable_with_hits, 1)
        self.assertEqual(result.bm25.unanswerable_with_hits, 1)
        self.assertEqual(result.cases[0].overlap_rank, 1)

    def test_pinned_reference_lines_and_baseline(self) -> None:
        text = read_document(DOCUMENT)
        reference = load_questions(QUESTIONS, DOCUMENT, text)
        self.assertEqual(len(reference["questions"]), 10)
        self.assertEqual(sum(not case["evidence"] for case in reference["questions"]), 2)
        self.assertEqual({case["language"] for case in reference["questions"]}, {"de", "en"})
        chunks = split_markdown(text, DOCUMENT.stem, reference["max_chars"])
        result = evaluate(reference, chunks)
        self.assertEqual((result.found, result.answerable, result.recall_at_3), (7, 8, 0.875))
        self.assertEqual([case.question_id for case in result.cases if case.answerable and case.matching_rank is None], ["Q05"])

    def test_reference_set_rejects_other_document_version(self) -> None:
        text = read_document(DOCUMENT)
        with self.assertRaisesRegex(ValueError, "README-Version"):
            load_questions(QUESTIONS, DOCUMENT, text + "changed\n")

    def test_search_and_evaluation_via_terminal(self) -> None:
        for arguments, expected in [
            (["--question", "How do I install Requests with pip?"], "#L30-L39"),
            (["--question", "Zahlungen verbuchen"], "keine Treffer"),
            (["--evaluate"], "Recall@3: 7/8 = 87.5%"),
        ]:
            with self.subTest(arguments=arguments):
                result = subprocess.run(
                    [sys.executable, "-m", "repo_assistant.cli", *arguments],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    encoding=locale.getencoding(),
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout)


if __name__ == "__main__":
    unittest.main()
