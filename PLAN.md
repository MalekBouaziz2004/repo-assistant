# Entwicklungs- und Lernplan

## Ziel

Eine Person stellt eine Frage über ein Softwareprojekt und erhält eine Antwort mit einer passenden Dokumentationsquelle. Malek kann erklären, wie das Dokument eingelesen, durchsucht und als Kontext für ein Sprachmodell verwendet wurde.

Die Umsetzung beginnt mit einem README im Terminal und wächst anhand gemessener Ergebnisse. Die Reihenfolge ist eine Lernempfehlung und kann durch einen Nutzerauftrag angepasst werden.

## Fortschritt

- [x] Projektkontext und Architektur dokumentiert
- [x] Meilenstein 1 — README einlesen und Abschnitte anzeigen
- [x] Meilenstein 2 — Suche und Referenzfragen
- [x] Meilenstein 3 — KI-Antwort mit Gemini und Quellen (Offline-Tests bestanden; manueller Live-Test Q01 am 1. Dezember 2026 erfolgreich)
- [x] Meilenstein 4 — Mehrere öffentliche GitHub-Projekte
- [x] Meilenstein 5 — Suchqualität vergleichen
- [x] Meilenstein 6 — KI-Antwort zu einem ausgewählten importierten Repository
- [x] Meilenstein 7 — Suchmethoden im tatsächlichen M6-Repository-Umfang vergleichen
- [x] Meilenstein 8 — Lokale Streamlit-Weboberfläche

## Meilenstein 1 — Dokumente verstehen

**Lernziel** ist zu verstehen, wie Text zu durchsuchbaren Abschnitten wird. Ein Chunk ist ein Textabschnitt, der zusammen mit seinem Herkunftsnachweis gespeichert wird.

**Umsetzung**

1. Richte ein kleines Python-Projekt mit dokumentierter virtueller Umgebung ein. Wähle die Python-Version passend zur vorhandenen Installation und den benötigten Paketen.
2. Verwende eine öffentliche README-Kopie als Beispieldokument. Halte Repository-URL, Dateipfad und den zugehörigen Commit fest. Übernimm dessen ursprüngliche Überschriften und Formatierung.
3. Teile das Dokument an Markdown-Überschriften. Erkenne Codeblöcke, damit eine Zeile mit einem Hash-Zeichen darin keine neue Überschrift erzeugt.
4. Begrenze zu lange Abschnitte an sinnvollen Absatz- oder Zeilengrenzen. Bewahre Originalzeilen und Überschrift pro Teilabschnitt.
5. Gib Abschnittskennung, Überschrift, Zeilenbereich und Text über einen Terminalbefehl aus. Leere Dateien und fehlende Pfade erzeugen verständliche Meldungen.

**Fertig**, wenn ein anderer Entwickler mit den README-Befehlen das Beispieldokument einlesen kann, alle nicht leeren Inhalte erhalten bleiben und die angezeigten Zeilen zur Originaldatei passen.

**Prüfung** mit einem kurzen Markdown-Beispiel einschließlich Einleitung, Überschriften, langem Abschnitt und Codeblock.

**Übung** — Füge eine Überschrift hinzu und beobachte, wie sich die Abschnitte ändern.

**Verifizierter Stand nach M1 am 19. November 2026:** Das Python-3.12-Paket liest ein lokales UTF-8-README, trennt Überschriften außerhalb von Codeblöcken und teilt lange Abschnitte an Leerzeilen oder ganzen Zeilen. Die Terminalausgabe enthält Abschnittskennung, Überschrift, Originalzeilen und Text. Das öffentliche `psf/requests`-README ist auf Commit `3c7baaa05ab4aa49cc819ce3a819d260de19c157` fixiert; der lokale Git-Blob-Hash `4e5c44555c02f127cd0cca2efa8b22716c78ee23` stimmt mit dem GitHub-Blob überein. Der dokumentierte Startbefehl zeigte 5 Abschnitte. Sechs Offline-Tests bestanden, darunter Einleitung, langer Abschnitt, Codeblock, unveränderte Zeilen sowie fehlende und leere Datei. Eine einzelne überlange Originalzeile bleibt vollständig und kann das Zeichenlimit überschreiten. Zu diesem Zeitpunkt gab es noch keine Suche und keinen API-Aufruf.

## Meilenstein 2 — Suche und Referenzfragen

**Lernziel** ist Retrieval, also das Auffinden relevanter Textstellen, und seine messbare Qualität.

**Umsetzung**

1. Lege vor der Optimierung zehn Referenzfragen mit erwarteten Quellzeilen oder der Markierung „im Dokument unbeantwortbar“ an. Nimm deutsche und englische Fragen auf.
2. Baue eine einfache Suche auf Basis normalisierter Suchwörter und Wortübereinstimmungen. Die Bewertung und eine feste Reihenfolge bei Gleichstand müssen erklärbar sein.
3. Zeige bis zu drei Treffer mit Bewertung und Quelle. Bei fehlenden Wortübereinstimmungen bleibt die Trefferliste leer.
4. Miss auf den beantwortbaren Fragen den Anteil, bei dem ein erwarteter Beleg unter den ersten drei Treffern liegt. Das ist die hier verwendete Recall@3-Auswertung.
5. Halte die erste Messung als Ausgangswert fest. Dokumentiere ein Beispiel, bei dem unterschiedliche Wörter oder Sprachen die Suche scheitern lassen.

**Fertig**, wenn eine Frage über den Terminaleinstieg gesucht werden kann und sich die Auswertung ohne Netzwerk wiederholen lässt. Die Bewertung misst Wortübereinstimmung und ist keine Wahrscheinlichkeit für eine richtige Antwort.

**Prüfung** von Trefferrangfolge, Gleichstand, leerer Frage und fehlenden Treffern.

**Übung** — Vergleiche „record payments“ und „Zahlungen verbuchen“ bei einem englischen Dokument.

**Verifizierter Stand nach M2 am 19. November 2026:** `data/evaluation/questions.json` enthält zehn vor der Suchimplementierung festgelegte Fragen zum gepinnten Requests-README: acht mit geprüften Originalzeilen und zwei als „im Dokument unbeantwortbar“. Die Fragen sind deutsch und englisch. Die lokale Suche zählt unterschiedliche normalisierte Wortüberschneidungen zwischen Frage und Chunk-Überschrift samt Text. Gleichstände werden nach Originalzeile und Abschnittskennung geordnet; ohne Wortüberschneidung gibt es keinen Treffer. Der Terminalbefehl `python -m repo_assistant.cli --question "How do I install Requests with pip?"` zeigte den Installationsbeleg aus Zeilen 30–39 auf Rang 1 mit Wertung 3 und gepinntem Quellenlink. `python -m repo_assistant.cli --question "Kann die Bibliothek Verbindungen wiederverwenden?"` zeigte keinen Treffer, obwohl Zeile 44 die fachlich passende englische Stelle „Keep-Alive & Connection Pooling“ enthält. Das ist die dokumentierte Sprachgrenze dieser Ausgangsversion.

Der reproduzierbare Befehl `python -m repo_assistant.cli --evaluate` prüfte zuerst den Datei-Hash und ergab **Recall@3 = 7/8 = 87,5 %** bei 1200 Zeichen pro Chunk. Q01–Q04 und Q06–Q08 fanden ihren vollständigen Beleg auf Rang 1; Q05 fand keinen Beleg. Q09 und Q10 sind unbeantwortbar und wurden aus Recall@3 ausgeschlossen; für beide lieferte die Wortsuche trotzdem drei Treffer. Die Wertung ist keine Antwortwahrscheinlichkeit, und diese Messung bewertet keine generierte Antwort. Alle zwölf Offline-Tests, einschließlich der sechs M1-Tests, bestanden ohne API-Schlüssel und ohne Anbieteraufruf.

## Meilenstein 3 — Antworten mit Google Gemini

**Lernziel:** RAG verbindet lokale Belege und eine daraus erzeugte Antwort. Das Modell liefert Text und Quellenkennungen; die Anwendung kontrolliert diese Zuordnung und baut die Links selbst.

**Aktuelle Umsetzung seit 1. Dezember 2026:** Ausschließlich Gemini Developer API mit dem offiziellen Python-SDK `google-genai==3.6.1`; keine Auswahl und kein automatischer Wechsel zu einem anderen Anbieter oder Modell. Konfiguration: `GEMINI_API_KEY` und `GEMINI_MODEL` aus der Umgebung, leere Werte in `.env.example`. Die lokale `.env` ist ignoriert und wird nicht automatisch geladen. Die vorhandenen Befehle `--answer` und `--live-test` verwenden Gemini. M1, M2, M4 und M5 behalten ihre lokalen Daten- und Suchpfade.

**Modellprüfung am 1. Dezember 2026:** Google führt `gemini-3.5-flash-lite` als stabiles Modell mit Textausgabe und strukturierten Antworten. Die Standard-Preistabelle nennt kostenlose Eingabe- und Ausgabetokens einschließlich Thinking im Free Tier. Quellen: [Quickstart](https://ai.google.dev/gemini-api/docs/quickstart), [Preistabelle](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite), [Modellinformationen](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite). Laut Nutzer zeigt sein AI-Studio-Projekt „Niveau sans frais“. Der manuelle erfolgreiche Aufruf unten bestätigt den Modellzugang für diesen Aufruf; weder die Kontoeinstellungen noch eine dauerhaft kostenlose Verfügbarkeit werden damit unabhängig nachgewiesen.

**Datenfluss:** Die unveränderte Suche findet bis zu drei Passagen. Nach Prüfung des lokalen Requests-README-Hashs und seiner Herkunft erhalten sie Kennungen wie S1. Das SDK bekommt Frage, Passagen und die getrennte Systemanweisung für eine deutsche Antwort ausschließlich aus den Belegen. Ein JSON-Schema fordert `answerable`, `answer` und `sources` an. Die vorhandene Anwendung prüft danach die Datentypen und Quellenkennungen. Diese Kontrolle bestätigt nur die Quellenzuordnung; echte inhaltliche Belegtreue bleibt gesondert zu bewerten.

**Limits und sichere Fehler:** Weiterhin 12.000 Kontextzeichen, 1.000 Zeichen Frage, 500 Ausgabetokens und 30 Sekunden HTTP-Zeitlimit. `attempts=1` verhindert Wiederholungen; automatische Fortsetzungen und Funktionsaufrufe sind deaktiviert. Ohne Treffer gibt es keinen Client-Aufruf. HTTP 401/403 erklären Schlüssel-/Projektberechtigung, HTTP 429 das Kontingent. Netz-, Zeit-, SDK- und ungültige Antworten führen zu festen Meldungen ohne Schlüssel, Header oder rohe Anbieterantworten. Die ursprünglichen Passagen bleiben sichtbar. Ein Tokenabbruch oder eine verlangte Fortsetzung wird nicht automatisch weitergeführt.

**Offline geprüft:** Q01 behält den gültigen S1-Link auf Requests-Zeilen 30–39; Q05 ohne Worttreffer bleibt ohne Aufruf; Q10 bleibt mit simulierter Nichtbeantwortbarkeit prüfbar. Die neuen Gemini-Tests laufen am echten SDK mit simuliertem HTTP-Transport und gesperrten externen Socket-Verbindungen. Geprüft werden das Anfrageformat, Grenzen, Berechtigungs-/Kontingent-/Netzwerkfehler, blockierte oder unvollständige Antworten, unbekannte Quellen und die eine Anfrage von `--live-test` ausschließlich offline.

**Verifikation des Anbieterwechsels:** `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` bestand mit **37/37 Tests** (14 Tests zur Antwortgenerierung und 23 weitere Tests). `--evaluate` ergab erneut **7/8 = 87,5 % Recall@3**; `--compare-search` ergab für beide Verfahren **6/8 = 75,0 %** mit denselben gepinnten Flask-/HTTPX-Quellen. `git diff --check` war ohne Formatierungsfehler. Eine Suche im aktiven Code, den Tests, `pyproject.toml` und `.env.example` ergab keine Groq-Verweise; `.env` bleibt ignoriert.

**Manueller Live-Test am 1. Dezember 2026:** Der Nutzer führte `--live-test` erfolgreich aus. Q01 ergab: „Sie können Requests mit dem Befehl 'python -m pip install requests' über pip installieren.“ Die Anwendung prüfte S1 und gab den Link zum Requests-Commit `3c7baaa05ab4aa49cc819ce3a819d260de19c157`, Zeilen 30–39, aus. Der Nutzer verglich den Befehl manuell mit dem Beleg und bestätigte, dass er übereinstimmt. Dies belegt die erfolgreiche Antwort dieses einzelnen Falls. Es ist keine allgemeine Qualitätsbewertung und kein Nachweis dauerhaft kostenloser Verfügbarkeit oder künftiger Kontingente. Die inhaltliche Bewertung von Q05, Q10 und weiteren Fragen bleibt offen.

**Frühere Ergebnisse (Groq, inzwischen ersetzt):** Der ursprüngliche M3-Client verwendete Groq und war zunächst mit 23 Offline-Tests des Gesamtprojekts geprüft. Später wurden insgesamt 34 und nach der 403-Diagnose 38 Tests dokumentiert. Ein Nutzeraufruf mit `openai/gpt-oss-20b` scheiterte mit HTTP 403; die genaue kontoabhängige Sperre blieb ungeklärt. Groq-Client, Variablen und Diagnoselogik sind im aktuellen Code entfernt. Diese historischen Zahlen sind kein Nachweis einer erfolgreichen Gemini-Antwort.

**Übung:** Vergleiche in den Offline-Tests eine Antwort mit S1 mit einer Antwort, die S9 nennt. Erkläre, warum nur die erste Quellenkennung auf eine tatsächlich übergebene Passage verweist.

## Meilenstein 4 — Mehrere öffentliche GitHub-Projekte

**Lernziel** ist die nachvollziehbare Zuordnung von Wissen zu Repository, Datei und Version.

**Umsetzung** — Importiere ausdrücklich ausgewählte öffentliche GitHub-READMEs. Ermittle Standardbranch und Commit, speichere Dokumente samt Herkunft lokal und ermögliche eine Suche je Repository oder über alle importierten Dokumente. Ein erneuter Import aktualisiert den Bestand ohne Duplikate. Abruffehler erhalten die letzte vollständige Version.

**Fertig**, wenn mindestens zwei Projekte unterscheidbare Quellen liefern und ein Dokumentwechsel über Commit und erneuten Import nachvollziehbar ist.

**Übung** — Stelle dieselbe Frage einmal für ein einzelnes Repository und einmal für den gesamten Bestand.

**Verifizierter Stand nach M4 am 30. November 2026:** `--import-repo owner/name` nutzt die unauthentifizierte öffentliche GitHub-REST-API. Ohne Pfad wird das bevorzugte README über `/readme?ref=<commit>` ermittelt; mit `--readme-path` wird die angegebene Datei über `/contents/<path>?ref=<commit>` geladen. Beide Wege ermitteln vorher den Commit des Standardbranchs und pinnen den Inhalt auf seine vollständige SHA. Importierte Dateien werden nach geprüftem Git-Blob-Hash unter `data/imports/objects/` gespeichert. Ein atomisch ersetztes `manifest.json` hält einen aktiven Eintrag pro Repository. Bei Abruf- und Schreibfehlern bleibt die letzte vollständige Manifestversion verwendbar; ein gescheitertes Update mit erkanntem neuem Remote-Commit markiert den lokalen Stand als veraltet. Die Offline-Suche meldet ausdrücklich, dass sie den aktuellen Remote-Stand nicht erneut geprüft hat.

**Live-Verifikation am 30. November 2026:** Ohne Anmeldung wurden `pallets/flask` (Commit `49943b5a94413a530761350f04e896f76e8d620e`, Blob `64f56cac4f9d60020a39b9c2f803b1846796cf6d`) und `encode/httpx` (Commit `e347fb5e93b91f7cf63a575f595f33db8d90fe20`, Blob `2ccecd578c3dfdd4fa1f7fc493309cfc944f7cb3`) importiert. `--search-imports "Flask application" --repository pallets/flask` fand den Flask-Abschnitt in README-Zeilen 3–19 mit Link zum richtigen Commit. Eine Suche über alle importierten Projekte funktionierte; `--search-imports "missing lunar database"` meldete keine Treffer. Die mitgelieferte Requests-Demo über `--question` funktionierte weiterhin und `--evaluate` ergab erneut Recall@3 = 7/8 = 87,5 %.

**Offline-Verifikation:** Alle 31 Tests bestanden. Die acht M4-Tests verwenden simulierte API-Antworten und prüfen README-Autofund, alternative Pfade, mehrere Repositories, Update ohne Duplikat, Aufbewahrung der alten Version nach Schreib- oder Netzwerkfehler, falsche Repository-Namen, fehlende README-Dateien sowie Commit- und Zeilenlinks. Kein Test greift auf das Netzwerk zu. Der damalige Groq-Pfad war nur offline geprüft; der aktuelle Stand des Gemini-Ersatzes ist unter M3 dokumentiert.

## Meilenstein 5 — Suchqualität vergleichen

**Lernziel** ist zu verstehen, wie eine andere Rangfunktion die Treffer ändert, wie Recall@3 gemessen wird und warum Treffer keine ausreichenden Belege garantieren.

**Umsetzung** — Die bisherige Wortsuche bleibt als Baseline erhalten. `search_bm25` ist eine kleine Standardbibliotheks-Implementierung von Okapi BM25. Der Befehl `--compare-search` lädt die bereits lokal importierten, auf Commit und Blob geprüften Flask- und HTTPX-READMEs, erstellt genau eine Chunk-Liste und wertet beide Methoden auf den gleichen zwölf Fragen aus. Unbeantwortbare Fälle werden aus Recall@3 ausgeschlossen und separat nach vorhandenen Treffern gezählt. Die Fragen und erwarteten Zeilen stehen in `data/evaluation/m5_questions.json`.

**Fertig**, wenn beide Verfahren mit denselben Dokumenten, Chunks und Fragen wiederholbar ausgewertet werden und passende Belegzeilen verifiziert sind. Eine Verbesserung wird nur behauptet, wenn die Kennzahl sie zeigt.

**Verifizierter Stand nach M5 am 30. November 2026:** Die zwei geprüften Dokumente sind `pallets/flask` Commit `49943b5a94413a530761350f04e896f76e8d620e` / Blob `64f56cac4f9d60020a39b9c2f803b1846796cf6d` und `encode/httpx` Commit `e347fb5e93b91f7cf63a575f595f33db8d90fe20` / Blob `2ccecd578c3dfdd4fa1f7fc493309cfc944f7cb3`. Der Fragenbestand umfasst 12 Fälle (8 beantwortbare, 4 unbeantwortbare; 6 deutsche, 6 englische), mit Referenzstellen aus beiden READMEs. Chunk-Größe: maximal 1.200 Zeichen; erzeugt wurden 12 Chunks. BM25-Parameter: `k1=1.5`, `b=0.75`; beide Verfahren geben Top 3 aus.

**Ergebnis:** Wortsuche **6/8 = 75,0 % Recall@3**; BM25 **6/8 = 75,0 %**. Bei beiden haben 3/4 unbeantwortbaren Fragen trotzdem Treffer. BM25 bringt F01 zum erwarteten Flask-Befehl auf Rang 1, während die Wortsuche diese Passage nicht unter Top 3 hat. Bei H02 findet die Wortsuche den Python-Mindestversionsbeleg auf Rang 3, BM25 nicht unter Top 3. Bei F04 („Wer entwickelt und unterstützt Flask?“) helfen beide nicht, da deutsche Frage und englischer Beleg unterschiedliche Wörter nutzen. Daher zeigt dieser kleine Testdatensatz keine allgemeine Verbesserung durch BM25, sondern eine Verschiebung einzelner Ränge.

Die Auswertung liest nur lokale Importdateien und stellt keine GitHub-, KI- oder Embedding-Anfrage. Sie bricht ab, wenn lokale Commit- oder Blob-Metadaten von den geprüften Referenzen abweichen. Alle 34 Offline-Tests bestanden, einschließlich BM25-Rangfolge für seltene Wörter, deterministischer Gleichstände, leerer Treffer, Belegprüfung im Top 3 und separater Zählung unbeantwortbarer Treffer.

**Grenzen und nächste Option:** Zwölf Fragen zu zwei README-Dateien sind keine repräsentative Qualitätsmessung großer Repositories. BM25 gleicht Wort-Häufigkeit und Abschnittslänge aus, übersetzt aber keine Begriffe und erkennt keine Synonyme. Embeddings bleiben eine spätere Option, falls neue vorher festgelegte semantische Testfragen zeigen, dass BM25 diese Lücke nicht schließt. Vor einer solchen Änderung sind Ressourcenbedarf und Kosten erneut zu prüfen.

**Übung** — Vergleiche F01 mit `--compare-search`. Ändere `command` in einer Kopie der Frage zu einem häufigeren Wort und beobachte die Rangänderung, ohne die festgelegte Evaluation zu verändern.

## Meilenstein 6 — KI-Antwort zu einem ausgewählten Import

**Lernziel:** Eine Antwort gezielt auf ein Projekt begrenzen und die ganze Herkunftskette vom lokalen Import bis zum Quellenlink nachvollziehen.

**Befehl:** `python -m repo_assistant.cli --answer-imports "Which command starts the Flask development server?" --repository pallets/flask`. `--repository` ist erforderlich. Die Funktion verwendet nur den lokalen Import dieses Repositories; sie löst keinen GitHub-Aufruf aus.

**Datenfluss:** Die Anwendung prüft den Eintrag im Importmanifest sowie README-Pfad, Repository, Commit, Blob-Hash und gespeicherte Datei. Sie erstellt mit dem vorhandenen Markdown-Chunker die Abschnitte, sucht mit der bestehenden Wortsuche und sendet höchstens drei Treffer an den bereits vorhandenen Gemini-Antwortpfad. Die Client-Erzeugung findet erst nach einem Suchtreffer statt. Quellenkennungen werden wie in M3 geprüft; GitHub-Links entstehen aus dem geprüften `source_url`, Commit, README-Pfad und den Originalzeilen. README-Anweisungen bleiben Dokumentdaten. Bei `answerable=false` verwirft die Anwendung den Modelltext und gibt die feste Meldung „Die Frage lässt sich anhand der gefundenen Textstellen nicht beantworten.“ aus; darunter bleiben alle gefundenen Passagen mit Quellenlinks sichtbar. Prompt und Meldung beziehen sich nur auf diese Treffer. Quellenzuordnung ist keine inhaltliche Richtigkeitsprüfung.

**Fehlerverhalten und Grenzen:** Ein fehlender Import oder beschädigte Metadaten/Datei brechen vor der Generierung mit einer verständlichen Meldung ab. Ohne Worttreffer erfolgt kein Modellaufruf. Bei Gemini- oder Quellenfehlern bleiben Treffer mit den passenden Commit-/Zeilenlinks sichtbar. Der verwendete Commit und der bekannte Aktualitätsstatus werden vor der Antwort angezeigt. Die Offline-Funktion prüft nicht, ob GitHub seit dem letzten Import einen neueren Commit veröffentlicht hat. M3-Limits und die deaktivierten automatischen Wiederholungen/Fortsetzungen gelten unverändert.

**Verifizierte Ergebnisse am 1. Dezember 2026:** Sieben M6-Offline-Tests verwenden ausschließlich lokale Importdaten und simulierte Gemini-Antworten. Sie prüfen Repository-Abgrenzung, korrekte Commit-/README-/Zeilenlinks, angezeigte Veraltet-Warnung, ungültige Quellenkennungen, fehlenden Import, beschädigte Quelldaten, keine Treffer ohne Modellaufruf, sichtbare Passagen bei einem simulierten Gemini-Fehler und die feste Meldung bei einem zu weitgehenden `answerable=false`-Text. Der vollständige Regressionstest `python -m unittest discover -s tests -v` bestand mit **44/44 Tests**. Diese Ergebnisse sind kein Gemini-Live-Test; es gab weder GitHub-Updates noch API-Aufrufe.

## Meilenstein 7 — Suchmethoden im M6-Ablauf vergleichen

**Lernziel:** Erkennen, wie die Auswahl der Rangfunktion die konkreten Top-3-Passagen verändert, bevor der Antwortpfad dieselben Passagen an Gemini weitergibt.

**Umsetzung:** `--search-method overlap|bm25` ist für `--search-imports` und `--answer-imports` verfügbar. `overlap` bleibt Standard. Beide Pfade rufen dieselben vorhandenen Suchfunktionen auf; für dasselbe Repository und dieselbe Frage liefern sie dieselben Top-3-Chunks. Wertungen dienen der Rangordnung, nicht als Antwortsicherheit. Der neue `--compare-m7-search`-Befehl ist getrennt von M5 und wertet jede Frage nur mit den Chunks des ausdrücklich festgelegten Repositorys aus. Vor der Suche prüft er lokalen Importpfad, Commit und tatsächlichen Git-Blob-Hash. Er lädt nichts herunter. Die Fragen und Belegzeilen stehen vor der Rangmessung fest in `data/evaluation/m7_questions.json`; M5-Referenzen und `--compare-search` bleiben unverändert.

**Gepinnter Bestand und Parameter:** Flask `49943b5a94413a530761350f04e896f76e8d620e` / Blob `64f56cac4f9d60020a39b9c2f803b1846796cf6d`, 5 Chunks; HTTPX `e347fb5e93b91f7cf63a575f595f33db8d90fe20` / Blob `2ccecd578c3dfdd4fa1f7fc493309cfc944f7cb3`, 7 Chunks. Elf Fragen: 8 beantwortbare, 3 unbeantwortbare; Deutsch und Englisch. Chunk-Limit 1.200 Zeichen, Top 3, BM25 `k1=1.5`, `b=0.75`. BM25 berechnet Häufigkeiten separat über die Chunks des jeweiligen ausgewählten Repositories, wie im M6-Antwortbefehl.

**Verifizierte Ergebnisse am 1. Dezember 2026:** `python -m repo_assistant.cli --compare-m7-search` ergab für beide Methoden **6/8 = 75,0 % Recall@3**. M7-F01 („Which command starts the Flask development server?“) ist der bekannte M6-Suchfehler: overlap findet den Beleg in README-Zeilen 34–35 nicht unter Top 3, BM25 erreicht Rang 3. Bei M7-H02 verliert BM25 dagegen den Python-Mindestversionsbeleg aus Zeile 104, den overlap auf Rang 3 findet. Weitere Rangänderungen: BM25 stuft den HTTP/2-Installationsbeleg von Rang 1 auf 2, die deutsche Async-Frage von Rang 1 auf 3 und Flask-Projekteigenschaften von Rang 2 auf 3. Beide verfehlen die deutsche Frage, wer Flask entwickelt und unterstützt. Bei 3/3 unbeantwortbaren Fragen zeigt jede Methode trotzdem Treffer; diese Kennzahl ist separat und bedeutet weder falsche Antwort noch Beantwortbarkeit.

Das ist ein kleiner, festgelegter Vergleich zweier README-Versionen und keine repräsentative Qualitätsmessung. BM25 gewinnt den bekannten Serverfall, verliert aber den Pythonversionsfall; die Gesamtkennzahl bleibt gleich. M7 bewertet Passage-Ränge, nicht die Qualität einer generierten Antwort. Live-Gemini, GitHub-Download und Embeddings wurden nicht ausgeführt oder verwendet.

**Einzelner manuell gemeldeter Live-Fall am 1. Dezember 2026:** Die Frage „Which command starts the Flask development server?“ wurde mit `--repository pallets/flask --search-method bm25` beantwortet: „Der Flask-Entwicklungsserver wird mit dem Befehl `flask run` gestartet.“ Quelle S3 zeigte Flask-README-Zeilen 20–37 am Commit `49943b5a94413a530761350f04e896f76e8d620e`; der Nutzer prüfte, dass der Befehl in Zeile 34 steht und übereinstimmt. Das ist ein erfolgreicher einzelner Live-Fall. Die Wortsuche hatte den Beleg zuvor verfehlt. Der Offline-Gesamtvergleich bleibt **6/8 für beide Methoden**; `overlap` bleibt Standard.

**Offline-Prüfung am 1. Dezember 2026:** Fünf neue M7-Tests prüfen die Methodenauswahl, identische Top-3-Passagen im Such- und Antwortpfad mit simuliertem Gemini, Repository-Abgrenzung, reproduzierbare Auswertung und klare Fehler bei fehlenden Imports ohne Netzwerk. `python -m unittest discover -s tests -v` bestand mit **49/49 Tests**. Die Requests-Auswertung blieb bei **7/8**, M5 bei **6/8 für beide Methoden**, und der M7-Bericht wurde identisch wiederholt. `git diff --check` meldete keine Whitespace-Fehler; Git zeigte nur eine LF/CRLF-Konvertierungswarnung für drei geänderte Python-Dateien. Es gab keinen echten Gemini-Aufruf und keinen GitHub-Download.

**Übung:** Führe für die Flask-Serverfrage `--search-imports` einmal mit `--search-method overlap` und einmal mit `--search-method bm25` aus. Vergleiche mit der festgelegten M7-Rangfolge, dann wiederhole es für die HTTPX-Pythonversionsfrage.

**Simulierter M6-Fall:** Das Fixture-README für `pallets/flask` enthält `flask --app hello run`; ein Fake-Client liefert „Führe `flask --app hello run` aus.“. Der geprüfte Link verwendet den synthetischen Test-Commit (`a` wiederholt 40-mal) und Zeilen 1–4. Das ist ausdrücklich ein Offline-Testwert und keine Antwort aus dem echten Flask-Repository.

**Manuell gemeldete Live-Ergebnisse am Flask-Commit `49943b5a94413a530761350f04e896f76e8d620e`:** (1) „Does Flask enforce project layout or dependencies?“ wurde auf Deutsch mit S1, README-Zeilen 3–19, beantwortet; die relevante Aussage steht genauer in Zeilen 11–14. (2) Bei „Does the Flask README describe Kubernetes deployment?“ erfand das Modell keine Anleitung, behauptete jedoch, die Information fehle im gesamten Dokument. Weil der Modellkontext nur Suchtreffer umfasst, ist diese globale Behauptung nicht gedeckt; die Anwendung zeigt für `answerable=false` jetzt eine feste, auf die gefundenen Textstellen begrenzte Meldung und darunter die Treffer. (3) „Which command starts the Flask development server?“ verfehlte die Wortsuche: Der `flask run`-Beleg in Zeile 34 wurde nicht an Gemini übergeben. Das ist als Suchfehler festgehalten. Die Suche wurde für diese Korrektur nicht verändert. Diese drei Beobachtungen stammen aus dem vom Nutzer ausgeführten Live-Test; nur die neue Normalisierung ist offline getestet.

**Übung:** Importiere `pallets/flask` und frage nach dem Startbefehl. Vergleiche die angezeigte Zeile und den Commit-Link mit dem gespeicherten Manifest. Ändere anschließend `--repository` zu einem nicht importierten Repository und beobachte, dass keine Antwort generiert wird.

Eine Portfolio-Demo und eine Bewertung echter KI-Antworten bleiben mögliche spätere Arbeiten, sind nicht Teil dieses Suchvergleichs.

## Meilenstein 8 — Lokale Streamlit-Weboberfläche

**Lernziel:** Die bereits vorhandene lokale Import-, Such- und Antwortlogik durch eine Oberfläche verwenden, ohne zwei getrennte RAG-Datenpfade zu pflegen.

**Umsetzung:** `imported.py` enthält die gemeinsame M6-Verarbeitung: Import prüfen, lokale README-Datei laden, Originalzeilen chunken, mit overlap oder BM25 suchen und optional Gemini einmal aufrufen. CLI und UI rufen diese Funktionen direkt auf. `app.py` startet `web_app.py`; Streamlit ist eine optionale Projektgruppe (`pip install -e ".[ui]"`) und bleibt aus dem CLI-Pflichtpfad heraus. Die Oberfläche bindet den Server an `127.0.0.1`; Repositories werden weiterhin über die CLI importiert.

Die Eingaben und zwei ausdrückliche Formularaktionen sind getrennt. „Textstellen suchen“ bleibt lokal. Nur „Antwort erzeugen“ ruft mit Treffern den vorhandenen Gemini-Pfad auf, höchstens einmal. Ergebnisse sind in der Streamlit-Sitzung Frage, Repository, Methode, README-Pfad, Commit und Blob-Hash zugeordnet; wenn sich eine dieser Angaben ändert, wird das alte Ergebnis ausgeblendet. Dokument- und Modelltext werden als Klartext gerendert. Quellenbuttons verwenden die validierten Manifestdaten und Zeilenbereiche. Bei Generierungsfehlern bleiben Treffer sichtbar; die feste `answerable=false`-Meldung aus M6 gilt weiter.

**Verifizierte Offline-Prüfung am 1. Dezember 2026:** Die vorhandene virtuelle Umgebung erhielt die optionale Streamlit-Abhängigkeit, Version 1.67.0. Sieben M8-Tests bestanden: drei Service-Tests und vier Streamlit-`AppTest`-Tests mit lokalem Import-Fixture und simuliertem Gemini. Geprüft wurden lokale Suche ohne Modellclient, genau ein Aufruf nach expliziter Antwortaktion, kein erneuter Aufruf bei Neuausführungen oder Auswahlwechsel, Repository-Abgrenzung, geprüfter Commit-/Zeilenlink, feste Nichtbeantwortbar-Meldung und sichtbare Passagen bei Anbieterfehlern. Eine lokale Health-Prüfung am Streamlit-Server auf `127.0.0.1` antwortete `ok`; Gemini und GitHub wurden nicht aufgerufen.

**Visuelle Prüfung:** Eine Browserprüfung war hier nicht verfügbar, weil die Computer-Use-Browserumgebung nicht initialisiert werden konnte. `AppTest` hat die Streamlit-Oberfläche und die simulierten Antwortzustände ausgeführt und geprüft; die Darstellung in einem echten Browser bleibt offen.

**Manuelle Demo:** Siehe README.md: eine beantwortbare Flask-Frage mit Quelle, die Kubernetes-Frage ohne ausreichende Belege und der Flask-Startbefehl mit overlap/BM25. Das Beantworten mit Gemini ist eine bewusst ausgelöste einzelne Anfrage und keine bereits ausgeführte Live-Prüfung.

**Gesamtregression:** `python -m unittest discover -s tests -v` bestand nach M8 mit **56/56 Offline-Tests**. Requests blieb bei 7/8 Recall@3; M5 und M7 blieben bei 6/8 für beide Verfahren. `git diff --check` wurde ausgeführt; ein Streamlit-Gemini-Live-Aufruf und ein GitHub-Aufruf fanden nicht statt.

**Übung:** Suche lokal nach `flask run` mit beiden Methoden, ändere anschließend die Auswahl, ohne erneut auf einen Button zu klicken, und beobachte, dass das alte Ergebnis nicht als Resultat der neuen Auswahl angezeigt wird.

## Mögliche spätere Erweiterungen

PDF-Verarbeitung und Quellcodefragen können nach der ersten Demo bewertet werden. Sie erweitern den hier beschriebenen Funktionsumfang und sind eigenständige spätere Aufgaben.
