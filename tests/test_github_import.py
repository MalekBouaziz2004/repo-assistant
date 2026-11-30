"""Offline checks for GitHub imports using simulated API responses."""

import base64
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib import error

from repo_assistant import cli, github_import
from repo_assistant.evaluation import git_blob_sha
from repo_assistant.github_import import GitHubClient, ImportError, ImportStore, fetch_readme


COMMIT_A = "a" * 40
COMMIT_B = "b" * 40


class FakeGitHub:
    def __init__(self, repository="team/alpha", text="# Alpha\nInstall alpha with pip.\n",
                 path="README.md", commit=COMMIT_A, branch="main"):
        self.repository, self.text, self.path = repository, text, path
        self.commit, self.branch = commit, branch
        self.calls = []
        self.failure = None

    def get(self, endpoint, ref=None):
        self.calls.append((endpoint, ref))
        if self.failure and self.failure in endpoint:
            raise ImportError("Simulierter Netzwerkfehler")
        base = f"/repos/{self.repository}"
        if endpoint == base:
            return {"full_name": self.repository, "default_branch": self.branch, "private": False}
        if endpoint == base + "/commits/" + self.branch:
            return {"sha": self.commit}
        if endpoint == base + "/readme" or endpoint == base + "/contents/" + self.path:
            return {"type": "file", "path": self.path, "encoding": "base64",
                    "sha": git_blob_sha(self.text),
                    "content": base64.b64encode(self.text.encode()).decode("ascii")}
        raise ImportError("Repository oder README nicht gefunden")


class ImportTests(unittest.TestCase):
    def test_auto_readme_is_pinned_and_links_correct_original_lines(self):
        fake = FakeGitHub()
        record, data = fetch_readme(fake, "team/alpha")
        self.assertEqual(fake.calls, [
            ("/repos/team/alpha", None), ("/repos/team/alpha/commits/main", None),
            ("/repos/team/alpha/readme", COMMIT_A),
        ])
        self.assertEqual(data, fake.text.encode())
        with tempfile.TemporaryDirectory() as directory:
            store = ImportStore(Path(directory))
            store.save(record, data)
            output = io.StringIO()
            with redirect_stdout(output):
                cli._run_imported_search("Install alpha", "team/alpha", store, 1200)
            self.assertIn(f"https://github.com/team/alpha/blob/{COMMIT_A}/README.md#L1-L2", output.getvalue())
            self.assertEqual(store.load_text(record), fake.text)

    def test_explicit_alternative_path_and_multi_repository_search(self):
        alpha = FakeGitHub(path="docs/README.md", text="# Alpha\nSpecial alpha install.\n")
        beta = FakeGitHub("team/beta", "# Beta\nSpecial beta install.\n", commit=COMMIT_B)
        with tempfile.TemporaryDirectory() as directory:
            store = ImportStore(Path(directory))
            for fake, path in [(alpha, "docs/README.md"), (beta, None)]:
                record, data = fetch_readme(fake, fake.repository, path)
                store.save(record, data)
            self.assertEqual(alpha.calls[-1], ("/repos/team/alpha/contents/docs/README.md", COMMIT_A))
            output = io.StringIO()
            with redirect_stdout(output):
                cli._run_imported_search("Special install", None, store, 1200)
            self.assertIn(f"team/alpha/blob/{COMMIT_A}/docs/README.md#L1-L2", output.getvalue())
            self.assertIn(f"team/beta/blob/{COMMIT_B}/README.md#L1-L2", output.getvalue())
            output = io.StringIO()
            with redirect_stdout(output):
                cli._run_imported_search("Special install", "team/beta", store, 1200)
            self.assertNotIn("team/alpha", output.getvalue())
            self.assertIn("team/beta", output.getvalue())

    def test_reimport_updates_one_repository_record(self):
        fake = FakeGitHub()
        with tempfile.TemporaryDirectory() as directory:
            store = ImportStore(Path(directory))
            first, data = fetch_readme(fake, fake.repository)
            store.save(first, data)
            fake.commit, fake.text = COMMIT_B, "# Alpha\nNew release.\n"
            second, data = fetch_readme(fake, fake.repository)
            store.save(second, data)
            self.assertEqual(len(store.records()), 1)
            self.assertEqual(store.record("TEAM/ALPHA")["commit"], COMMIT_B)
            self.assertEqual(store.load_text(second), fake.text)

    def test_failed_refresh_retains_previous_and_marks_stale(self):
        fake = FakeGitHub()
        with tempfile.TemporaryDirectory() as directory:
            store = ImportStore(Path(directory))
            old, data = fetch_readme(fake, fake.repository)
            store.save(old, data)
            fake.commit, fake.failure = COMMIT_B, "/readme"
            with self.assertRaises(ImportError) as raised:
                fetch_readme(fake, fake.repository)
            store.mark_failed(fake.repository, raised.exception.seen_commit)
            retained = store.record(fake.repository)
            self.assertEqual(retained["commit"], COMMIT_A)
            self.assertEqual(store.load_text(retained), data.decode())
            self.assertIn("VERALTET", cli._import_status(retained))

    def test_failed_manifest_write_keeps_previous_complete_version(self):
        fake = FakeGitHub()
        with tempfile.TemporaryDirectory() as directory:
            store = ImportStore(Path(directory))
            old, data = fetch_readme(fake, fake.repository)
            store.save(old, data)
            fake.commit, fake.text = COMMIT_B, "# Alpha\nNew release.\n"
            fresh, fresh_data = fetch_readme(fake, fake.repository)
            original = github_import._atomic_write
            def fail_manifest(path, content):
                if path == store.manifest:
                    raise OSError("disk failure")
                return original(path, content)
            with patch.object(github_import, "_atomic_write", side_effect=fail_manifest):
                with self.assertRaisesRegex(ImportError, "vorherige Version"):
                    store.save(fresh, fresh_data)
            self.assertEqual(store.record(fake.repository)["commit"], COMMIT_A)
            self.assertEqual(store.load_text(old), data.decode())

    def test_bad_repository_alternative_path_missing_readme_and_network_failure(self):
        with self.assertRaisesRegex(ImportError, "owner/name"):
            fetch_readme(FakeGitHub(), "wrong-repository")
        with self.assertRaisesRegex(ImportError, "README-Pfad"):
            fetch_readme(FakeGitHub(), "team/alpha", "../README.md")
        with self.assertRaisesRegex(ImportError, "nicht gefunden"):
            fetch_readme(FakeGitHub(), "team/alpha", "missing/README.md")
        fake = FakeGitHub()
        fake.failure = "/repos/team/alpha"
        with self.assertRaisesRegex(ImportError, "Netzwerkfehler"):
            fetch_readme(fake, "team/alpha")

    def test_http_client_hides_remote_error_bodies(self):
        for failure, message in [
            (error.HTTPError("url", 404, "private details", None, None), "nicht gefunden"),
            (error.HTTPError("url", 403, "private details", None, None), "Limit"),
            (error.URLError("private details"), "Netzwerkfehler"),
        ]:
            def transport(call, timeout):
                raise failure
            with self.subTest(message=message), self.assertRaises(ImportError) as raised:
                GitHubClient(transport).get("/repos/team/alpha")
            self.assertIn(message, str(raised.exception))
            self.assertNotIn("private details", str(raised.exception))

    def test_terminal_import_reimport_and_search(self):
        fake = FakeGitHub()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(cli, "DEFAULT_IMPORTS", Path(directory)), patch.object(cli, "GitHubClient", return_value=fake):
                for arguments, expected in [
                    (["--import-repo", "team/alpha"], "Importiert"),
                    (["--import-repo", "team/alpha"], "Aktualisiert"),
                    (["--search-imports", "Install alpha"], f"blob/{COMMIT_A}/README.md#L1-L2"),
                    (["--list-imports"], "team/alpha"),
                ]:
                    output = io.StringIO()
                    with patch.object(sys, "argv", ["repo_assistant.cli", *arguments]), redirect_stdout(output):
                        self.assertEqual(cli.main(), 0)
                    self.assertIn(expected, output.getvalue())
                fake.commit, fake.failure = COMMIT_B, "/readme"
                output, errors = io.StringIO(), io.StringIO()
                with patch.object(sys, "argv", ["repo_assistant.cli", "--import-repo", "team/alpha"]), \
                     redirect_stdout(output), redirect_stderr(errors):
                    self.assertEqual(cli.main(), 1)
                self.assertIn("VERALTET", errors.getvalue())
                retained = ImportStore(Path(directory)).record("team/alpha")
                self.assertEqual(retained["commit"], COMMIT_A)


if __name__ == "__main__":
    unittest.main()
