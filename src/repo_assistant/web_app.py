"""Local Streamlit interface; the optional UI calls the same M6 services as CLI."""

from .generation import GenerationError
from .github_import import ImportError, ImportStore
from .imported import (
    DEFAULT_IMPORTS, ImportedSearch, answer_imported_search, import_status,
    load_imported_document, search_imported_document,
)


RESULT_KEY = "repo_assistant_result"
ERROR_KEY = "repo_assistant_error"
MAX_CHARS = 1200


def _signature(repository: str, question: str, method: str, record: dict) -> tuple[str, ...]:
    record = record if isinstance(record, dict) else {}
    return (repository, question, method, record.get("path", ""),
            record.get("commit", ""), record.get("blob_sha", ""))


def _render_passages(st, result: ImportedSearch) -> None:
    record = result.document.record
    st.subheader("Gefundene Textstellen")
    st.caption(
        f"Methode: {result.method}. Suchwerte ordnen Treffer; sie sind keine Antwortsicherheit."
    )
    if not result.hits:
        st.info("Keine passenden Textstellen gefunden. Es wurde kein Gemini-Aufruf ausgeführt.")
        return
    for hit in result.hits:
        chunk = hit.chunk
        title = f"Rang {hit.rank} · Originalzeilen {chunk.start_line}–{chunk.end_line}"
        with st.expander(title):
            st.text(f"Überschrift: {chunk.heading}")
            st.caption(f"Suchwert {hit.score} (nur Rangfolge)")
            st.text(chunk.text)
            url = f"{record['source_url']}#L{chunk.start_line}-L{chunk.end_line}"
            st.link_button(
                f"Quelle: {record['repository']} · {record['path']} · {record['commit'][:12]}",
                url,
            )


def _render_result(st, result_state: dict) -> None:
    search_result: ImportedSearch = result_state["search"]
    answer = result_state.get("answer")
    error = result_state.get("error")
    if result_state["action"] == "answer" and search_result.hits:
        st.subheader("Antwort")
        if error:
            st.error(error)
        elif answer is not None:
            st.text(answer.answer)
            for source in answer.sources:
                record = search_result.document.record
                st.link_button(
                    f"Quelle {source.source_id}: {record['repository']} · {record['path']} · "
                    f"Commit {record['commit'][:12]} · Zeilen "
                    f"{source.hit.chunk.start_line}–{source.hit.chunk.end_line}",
                    source.url,
                )
    _render_passages(st, search_result)


def render_app() -> None:
    """Render the UI. No model request occurs outside an explicit answer submit."""
    import streamlit as st

    st.set_page_config(page_title="Repo Assistant", page_icon="📚")
    st.title("Repo Assistant")
    st.write("Frage zu einem lokal importierten README. Importierte Dokumente bleiben lokal.")

    try:
        records = ImportStore(DEFAULT_IMPORTS).records()
    except ImportError as exc:
        st.error(f"Lokaler Importbestand kann nicht gelesen werden: {exc}")
        st.stop()
        return
    if not records:
        st.info("Keine Repositories importiert. Importiere zuerst ein öffentliches README über die CLI.")
        st.code("python -m repo_assistant.cli --import-repo owner/name", language="powershell")
        st.stop()
        return

    if any(not isinstance(record, dict) or not isinstance(record.get("repository"), str)
           for record in records.values()):
        st.error("Der lokale Importbestand enthält beschädigte Metadaten.")
        st.stop()
        return

    repositories = sorted((record["repository"] for record in records.values()), key=str.casefold)
    repository = st.selectbox("Repository", repositories, key="repo_assistant_repository")
    method = st.radio(
        "Suchmethode",
        ("overlap", "bm25"),
        index=0,
        horizontal=True,
        key="repo_assistant_method",
        help="overlap bleibt Standard. Suchwerte sind Rangwerte, keine Antwortsicherheit.",
    )
    question = st.text_input("Frage", key="repo_assistant_question", max_chars=1000)

    try:
        with st.spinner("Lokaler README-Import wird geprüft …"):
            document = load_imported_document(repository, ImportStore(DEFAULT_IMPORTS), MAX_CHARS)
        record = document.record
    except (ImportError, ValueError) as exc:
        document = None
        record = records.get(repository.casefold())
        st.error(f"Quelldaten sind beschädigt oder unvollständig: {exc}")
    if document is not None:
        st.caption(f"README: {record['path']} · Commit {record['commit']} · Blob {record['blob_sha']}")
        status = import_status(record)
        if "VERALTET" in status or "fehlgeschlagen" in status:
            st.warning(f"Aktualitätsstatus: {status}")
        else:
            st.caption(f"Aktualitätsstatus: {status}")

    with st.form("repo_assistant_actions"):
        search_clicked = st.form_submit_button("Textstellen suchen")
        answer_clicked = st.form_submit_button("Antwort erzeugen")

    if search_clicked or answer_clicked:
        st.session_state.pop(RESULT_KEY, None)
        st.session_state.pop(ERROR_KEY, None)
        if not question.strip():
            st.session_state[ERROR_KEY] = {
                "signature": _signature(repository, question, method, record or {}),
                "message": "Bitte gib eine Frage ein.",
            }
        elif document is None:
            st.session_state[ERROR_KEY] = {
                "signature": _signature(repository, question, method, record or {}),
                "message": "Das ausgewählte README konnte nicht geprüft werden.",
            }
        else:
            action = "answer" if answer_clicked else "search"
            try:
                with st.spinner("Lokale Textstellen werden gesucht …"):
                    search_result = search_imported_document(document, question, method)
                result_state = {
                    "signature": _signature(repository, question, method, record),
                    "action": action,
                    "search": search_result,
                    "answer": None,
                    "error": None,
                }
                if action == "answer" and search_result.hits:
                    try:
                        with st.spinner("Eine Gemini-Antwort wird angefordert …"):
                            result_state["answer"] = answer_imported_search(search_result)
                    except GenerationError as exc:
                        result_state["error"] = str(exc)
                st.session_state[RESULT_KEY] = result_state
            except (ImportError, ValueError) as exc:
                st.session_state[ERROR_KEY] = {
                    "signature": _signature(repository, question, method, record),
                    "message": str(exc),
                }

    pending_error = st.session_state.get(ERROR_KEY)
    if pending_error and pending_error["signature"] == _signature(repository, question, method, record or {}):
        st.error(pending_error["message"])

    result_state = st.session_state.get(RESULT_KEY)
    if result_state and document is not None:
        active_signature = _signature(repository, question, method, record)
        if result_state["signature"] == active_signature:
            _render_result(st, result_state)
        else:
            st.info("Die Eingaben haben sich geändert. Suche oder Antwort erneut ausdrücklich aus.")


if __name__ == "__main__":
    render_app()
