"""Import public GitHub READMEs at a pinned commit and keep local versions."""

import base64
import binascii
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import socket
import tempfile
from urllib import error, parse, request

from .evaluation import git_blob_sha


API_ROOT = "https://api.github.com"
MAX_RESPONSE_BYTES = 3_000_000
MAX_README_BYTES = 2_000_000
TIMEOUT_SECONDS = 15
REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")


class ImportError(Exception):
    """An import failure with a safe, actionable terminal message."""


def validate_repository(value: str) -> str:
    if not REPOSITORY.fullmatch(value) or ".git" == value.split("/")[1]:
        raise ImportError("Repository bitte als owner/name angeben, z. B. psf/requests.")
    return value


def validate_readme_path(value: str) -> str:
    parts = value.split("/")
    if (not value or value.startswith("/") or "\\" in value or "?" in value or "#" in value
            or any(part in ("", ".", "..") for part in parts)):
        raise ImportError("README-Pfad muss relativ zum Repository sein, z. B. docs/README.md.")
    return value


def source_url(repository: str, commit: str, readme_path: str) -> str:
    encoded = "/".join(parse.quote(part, safe="") for part in readme_path.split("/"))
    return f"https://github.com/{repository}/blob/{commit}/{encoded}"


def validate_import_record(record: dict, repository: str) -> dict:
    """Check the local provenance fields before they are used for an answer."""
    requested = validate_repository(repository).casefold()
    if not isinstance(record, dict):
        raise ImportError("Importmetadaten sind beschädigt oder unvollständig.")
    stored_repository = record.get("repository")
    path = record.get("path")
    commit = record.get("commit")
    blob_sha = record.get("blob_sha")
    if (not isinstance(stored_repository, str) or not REPOSITORY.fullmatch(stored_repository)
            or stored_repository.casefold() != requested
            or not isinstance(path, str) or not isinstance(commit, str) or not SHA.fullmatch(commit)
            or not isinstance(blob_sha, str) or not SHA.fullmatch(blob_sha)
            or not isinstance(record.get("source_url"), str)
            or not isinstance(record.get("repository_url"), str)
            or record.get("source_url") != source_url(stored_repository, commit, path)
            or record.get("repository_url") != f"https://github.com/{stored_repository}"
            or type(record.get("last_import_failed")) is not bool):
        raise ImportError("Importmetadaten sind beschädigt oder unvollständig.")
    try:
        validate_readme_path(path)
    except ImportError:
        raise ImportError("Importmetadaten enthalten einen ungültigen README-Pfad.") from None
    last_seen = record.get("last_seen_commit")
    if not isinstance(last_seen, str) or not SHA.fullmatch(last_seen):
        raise ImportError("Importmetadaten enthalten keinen gültigen Aktualitätsstand.")
    return record


class GitHubClient:
    """A small unauthenticated REST client; the transport is replaceable in tests."""

    def __init__(self, transport=None):
        self.transport = transport or request.urlopen

    def get(self, endpoint: str, ref: str | None = None) -> dict:
        url = API_ROOT + endpoint
        if ref is not None:
            url += "?" + parse.urlencode({"ref": ref})
        call = request.Request(url, headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "repo-assistant-learning-project",
        })
        try:
            with self.transport(call, timeout=TIMEOUT_SECONDS) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except error.HTTPError as exc:
            if exc.code == 404:
                raise ImportError("Repository oder README nicht gefunden. Prüfe owner/name und README-Pfad.") from None
            if exc.code in (403, 429):
                raise ImportError("GitHub-API-Limit erreicht oder Zugriff verweigert. Später erneut versuchen.") from None
            raise ImportError(f"GitHub-Abruf fehlgeschlagen (HTTP {exc.code}).") from None
        except (TimeoutError, socket.timeout):
            raise ImportError("GitHub hat nicht rechtzeitig geantwortet.") from None
        except error.URLError:
            raise ImportError("Netzwerkfehler beim GitHub-Abruf. Verbindung prüfen.") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ImportError("GitHub-Antwort ist zu groß.")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeError, ValueError):
            raise ImportError("GitHub lieferte keine lesbaren Metadaten.") from None
        if not isinstance(payload, dict):
            raise ImportError("GitHub lieferte unerwartete Metadaten.")
        return payload


def fetch_readme(client: GitHubClient, repository: str, readme_path: str | None = None) -> tuple[dict, bytes]:
    """Resolve the branch once, then fetch every content response by commit SHA."""
    requested = validate_repository(repository)
    if readme_path is not None:
        validate_readme_path(readme_path)
    owner, name = requested.split("/")
    base = f"/repos/{owner}/{name}"
    repo = client.get(base)
    canonical = repo.get("full_name")
    branch = repo.get("default_branch")
    if (repo.get("private") is not False or not isinstance(canonical, str)
            or not REPOSITORY.fullmatch(canonical) or canonical.casefold() != requested.casefold()
            or not isinstance(branch, str) or not branch):
        raise ImportError("Repository-Metadaten sind unvollständig oder das Repository ist nicht öffentlich.")
    commit_data = client.get(base + "/commits/" + parse.quote(branch, safe=""))
    commit = commit_data.get("sha")
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ImportError("GitHub lieferte keinen gültigen Commit.")
    if readme_path is None:
        try:
            content = client.get(base + "/readme", commit)
        except ImportError as exc:
            exc.seen_commit = commit
            raise
        path = content.get("path")
        if not isinstance(path, str):
            raise ImportError("GitHub lieferte keinen README-Pfad.")
        validate_readme_path(path)
    else:
        path = readme_path
        encoded = "/".join(parse.quote(part, safe="") for part in path.split("/"))
        try:
            content = client.get(base + "/contents/" + encoded, commit)
        except ImportError as exc:
            exc.seen_commit = commit
            raise
        if content.get("path") != path:
            raise ImportError("GitHub lieferte einen anderen README-Pfad als angefordert.")
    if content.get("type") != "file" or content.get("encoding") != "base64":
        raise ImportError("README ist keine direkt lesbare Datei (maximal 2 MB UTF-8).")
    blob_sha = content.get("sha")
    if not isinstance(blob_sha, str) or not SHA.fullmatch(blob_sha):
        raise ImportError("GitHub lieferte keinen gültigen Blob-Hash.")
    encoded_content = content.get("content")
    if not isinstance(encoded_content, str):
        raise ImportError("GitHub lieferte keinen README-Inhalt.")
    try:
        data = base64.b64decode("".join(encoded_content.split()), validate=True)
        text = data.decode("utf-8")
    except (binascii.Error, UnicodeError):
        raise ImportError("README ist nicht als UTF-8 lesbar.") from None
    if not data or len(data) > MAX_README_BYTES or not text.strip():
        raise ImportError("README ist leer oder größer als 2 MB.")
    if git_blob_sha(text) != blob_sha:
        raise ImportError("README-Inhalt und GitHub-Blob-Hash stimmen nicht überein.")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    record = {
        "repository": canonical,
        "repository_url": f"https://github.com/{canonical}",
        "path": path,
        "commit": commit,
        "blob_sha": blob_sha,
        "source_url": source_url(canonical, commit, path),
        "imported_at": now,
        "last_import_failed": False,
        "last_seen_commit": commit,
    }
    return record, data


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".pending-", delete=False) as output:
            temporary = Path(output.name)
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class ImportStore:
    """Immutable blob files plus one atomic manifest pointer per repository."""

    def __init__(self, root: Path):
        self.root = root
        self.manifest = root / "manifest.json"

    def records(self) -> dict[str, dict]:
        if not self.manifest.exists():
            return {}
        try:
            payload = json.loads(self.manifest.read_text(encoding="utf-8"))
            records = payload["repositories"]
            if payload["version"] != 1 or not isinstance(records, dict):
                raise ValueError
            return records
        except (OSError, UnicodeError, ValueError, KeyError, TypeError):
            raise ImportError("Lokaler Importbestand ist nicht lesbar.") from None

    def record(self, repository: str) -> dict | None:
        return self.records().get(validate_repository(repository).casefold())

    def save(self, record: dict, data: bytes) -> None:
        """Publish the new manifest only after the content file is complete."""
        if git_blob_sha(data.decode("utf-8")) != record["blob_sha"]:
            raise ImportError("Lokale README-Version stimmt nicht mit dem Blob-Hash überein.")
        records = self.records()
        blob = self.root / "objects" / (record["blob_sha"] + ".readme")
        try:
            if not blob.exists() or blob.read_bytes() != data:
                _atomic_write(blob, data)
            records[record["repository"].casefold()] = record
            serialized = json.dumps({"version": 1, "repositories": records}, ensure_ascii=False, indent=2)
            _atomic_write(self.manifest, (serialized + "\n").encode("utf-8"))
        except OSError:
            raise ImportError("Lokales Schreiben fehlgeschlagen; vorherige Version bleibt verwendbar.") from None

    def mark_failed(self, repository: str, seen_commit: str | None = None) -> None:
        """Keep the old version and record a failed refresh when local writing works."""
        records = self.records()
        key = repository.casefold()
        if key not in records:
            return
        old = records[key]
        records[key] = {**old, "last_import_failed": True,
                        "last_seen_commit": seen_commit or old.get("last_seen_commit")}
        serialized = json.dumps({"version": 1, "repositories": records}, ensure_ascii=False, indent=2)
        try:
            _atomic_write(self.manifest, (serialized + "\n").encode("utf-8"))
        except OSError:
            pass

    def load_text(self, record: dict) -> str:
        blob_sha = record.get("blob_sha")
        if not isinstance(blob_sha, str) or not SHA.fullmatch(blob_sha):
            raise ImportError("Lokaler Importbestand enthält einen ungültigen Blob-Hash.")
        try:
            data = (self.root / "objects" / (blob_sha + ".readme")).read_bytes()
            text = data.decode("utf-8")
        except (OSError, UnicodeError):
            raise ImportError("Lokale README-Datei ist nicht lesbar.") from None
        if git_blob_sha(text) != blob_sha:
            raise ImportError("Lokale README-Datei wurde verändert; Quellen sind nicht verlässlich.")
        return text
