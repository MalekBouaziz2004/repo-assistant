# Architektur

## Zweck und Status

Dieses Dokument beschreibt die vorhandene Anwendung und den schrittweisen Zielaufbau. M1–M6 sind implementiert. Die Anwendung liest das mitgelieferte Requests-README, teilt es in Abschnitte mit Originalzeilen, sucht lokal nach Wortüberschneidungen oder BM25 und vergleicht beide Verfahren offline anhand fest gepinnter Fragen zu Flask und HTTPX. M3 und M6 verwenden ausschließlich Google Gemini über das offizielle SDK `google-genai`. M4 kann mehrere öffentliche GitHub-READMEs lokal importieren und durchsuchen. Ein manueller M3-Live-Test mit Q01 war laut Nutzer am 1. Dezember 2026 erfolgreich; das ist keine allgemeine Qualitäts- oder Dauerhaftigkeitsgarantie.

Repo Assistant verwendet Dokumentation als Wissensquelle. Der Einstieg ist ein Python-Programm im Terminal. Dokumentverarbeitung und Suche laufen lokal, optionale Textgenerierung läuft über die Gemini Developer API. Dafür werden Frage und ausgewählte öffentliche Passagen an Google übertragen. Es gibt keine Anbieterauswahl.

## Entscheidungen

| Bereich | Vorgesehene Lösung | Grund |
| --- | --- | --- |
| Sprache | Python | Lesbarer Einstieg und direkter Zugang zu KI-Werkzeugen |
| Bedienung | Terminal | Sichtbare Zwischenergebnisse beim Lernen |
| Quelldaten | Mitgeliefertes Requests-README sowie ausdrücklich importierte öffentliche GitHub-READMEs | Reproduzierbare Versuche über Projektgrenzen |
| Zerlegung | Markdown-Abschnitte mit Zeilenangaben und Größenbegrenzung | Nachvollziehbare Quellen und begrenzter Kontext |
| Suche | Wortüberschneidungen als Baseline plus BM25 als messbarer Vergleich | BM25 beeinflusst seltene Wörter und Chunk-Längen; sein Nutzen wird auf denselben Daten geprüft |
| Generierung | Gemini Developer API mit `google-genai==3.6.1`; `GEMINI_MODEL` aus der Umgebung | Ein Anbieter und dieselbe begrenzte Antwortlogik für Requests und ausgewählte lokale Imports |
| Speicherung | UTF-8-Dateien nach Git-Blob-Hash plus atomische JSON-Manifestdatei | Vollständige Updates und lokale Quellenprüfung |
| Verifikation | Kleine Offline-Tests mit `unittest`; feste Referenzfragen ab Meilenstein 2 | Wiederholbare Prüfungen ohne API-Verbrauch |

Öffentliche Preise, tarifabhängige Rate-Limits und konkrete Projektberechtigungen werden getrennt dokumentiert. Eine Modelllizenz ist keine API-Preis- oder Zugriffsangabe. Die öffentlichen Free-Tier-Preise und der vom Nutzer gemeldete Kontostand werden getrennt von einem erfolgreichen Live-Test dokumentiert.

## Datenfluss

Beim GitHub-Import fragt das Programm die Repository-Metadaten ab, bestimmt den aktuellen Commit des Standardbranchs und fragt das README mit genau diesem Commit als `ref` ab. Ohne angegebenen Dateipfad verwendet es GitHubs README-Endpunkt, ebenfalls mit diesem Commit. Ein alternativer Pfad wird über den Contents-Endpunkt am selben Commit geladen. Die Anwendung prüft die Base64-Kodierung, UTF-8 und den Git-Blob-Hash.

Der Inhalt wird als unveränderliche Datei nach Blob-Hash unter `data/imports/objects/` geschrieben. Eine Manifestdatei enthält genau einen aktuellen Eintrag je Repository, inklusive `repository`, `path`, `commit`, `blob_sha`, `source_url`, Importzeit und letztem Aktualisierungsstatus. Erst wenn die neue Datei vollständig geschrieben wurde, ersetzt ein atomisches Rename das Manifest. Dadurch zeigt es entweder vollständig auf die alte oder vollständig auf die neue Version. Bei Fehlern beim Abruf oder Manifest-Schreiben bleibt die alte Version lesbar. Erfolgreiche erneute Importe ersetzen den Eintrag mit demselben `owner/name`-Schlüssel und erzeugen keine doppelte aktive Quelle.

Bei Offline-Suchen meldet der Terminalstatus den beim Import festgehaltenen Commit. Er behauptet nicht, dass dieser Commit heute noch der neueste ist: Dafür wäre ein erneuter API-Aufruf nötig. Scheitert ein Update, nachdem ein neuer Remote-Commit festgestellt wurde, speichert die Anwendung den Fehlerstatus samt erkanntem Commit und meldet die lokale Kopie als veraltet. Bei einem früheren Netzwerkfehler ist die Aktualität unbekannt.

Bei einer Frage bewertet die vorhandene Wortsuche Abschnitte entweder aus einem lokalen Pfad, dem eingebauten Requests-Beispiel oder allen importierten Repositories. `--repository` begrenzt M4 auf ein Projekt. Jeder Chunk hat dessen Repository-Kennung sowie seine Originalzeilen. Die Trefferquelle wird aus dem zugehörigen Manifest-`source_url` mit Commit und Zeilenfragment gebildet. Schon diese Treffer bilden eine nutzbare Ausgabe. M3 erstellt Antworten für das Requests-Beispiel; M6 verwendet denselben Chunker, dieselbe Wortsuche und `generate_answer` für genau einen mit `--repository` ausgewählten Import.

M6 liest ausschließlich den lokalen Manifesteintrag und die Datei des ausgewählten Repositorys. Vor der Suche prüft es Repository-Identität, README-Pfad, Commit-SHA, Blob-SHA und dass `source_url` sowie Repository-URL zu diesen Feldern passen. `ImportStore.load_text` prüft zusätzlich UTF-8 und den Git-Blob-Hash. So können manipulierte oder inkonsistente Quelldaten keinen Quellenlink für eine Antwort erzeugen. Danach werden bis zu drei Worttreffer an denselben RAG-Prompt übergeben. Die vorhandene Anweisung behandelt README-Text als Daten und ignoriert darin enthaltene Anweisungen. Es gibt keinen Netzwerkabruf während M6.

Die Anwendung bildet Quellenlinks ausschließlich aus dem validierten Manifest-Link und den Originalzeilen. Die Prüfung kontrolliert, ob Quellenkennungen auf tatsächlich übergebene Passagen zeigen; inhaltliche Belegtreue bleibt eine zusätzliche menschliche bzw. referenzbasierte Prüfung. Bei Fehlern gibt die CLI die gefundenen Passagen mit Quellenlinks aus. Bei fehlendem Import, ungültigem Manifest/Blob oder leerer Trefferliste wird der Gemini-Client nicht aufgerufen. Vor der Antwort zeigt die CLI Commit und den gespeicherten Aktualitätsstatus; für eine neue GitHub-Aktualitätsprüfung wäre ein separater Import nötig.

Der M5-Vergleich lädt nur die bereits importierten Dateien aus `data/imports/`. Die versionierte Referenzdatei bindet jede Frage an Commit und Blob-Hash von Flask und HTTPX. Nach Hash- und Zeilenprüfung erstellt die Anwendung die Chunk-Liste einmal und gibt dieselbe Liste und dieselben Fragen an Wortsuche und BM25. Für BM25 berechnet sie die Häufigkeit eines Wortes in den Chunks, seine Dokumenthäufigkeit und die mittlere Chunk-Länge. `k1=1.5` begrenzt den Zusatznutzen wiederholter Wörter; `b=0.75` gleicht die Chunk-Länge teilweise aus. Die IDF-Gewichtung erhöht seltene Wörter. Beide Ranglisten werden auf drei Treffer begrenzt und mit denselben erwarteten Passagen verglichen.

Referenzfragen sind explizit beantwortbar oder unbeantwortbar. Recall@3 zählt nur die beantwortbaren Fälle mit vollständig getroffenem erwarteten Zeilenbereich. Unbeantwortbare Fragen werden separat danach ausgewertet, ob Treffer erscheinen. Ein Treffer führt dadurch nicht automatisch zum Status „beantwortet“.

Der API-Client überträgt diesen Prompt und empfängt die Antwort. Anschließend prüft die Anwendung die Quellenkennungen und zeigt Antwort und Quellen an. Wenn kein Treffer vorliegt, meldet sie fehlende Belege ohne API-Aufruf. Ein Suchtreffer kann thematisch ähnlich sein und trotzdem die Frage offenlassen. Deshalb wird auch dieser Fall in der Antwortbewertung geprüft.

## Geplante Dateien

Die Einträge werden mit dem jeweils passenden Meilenstein angelegt.

| Pfad | Aufgabe |
| --- | --- |
| src/repo_assistant/cli.py | Argumente, Terminalausgabe und Ablaufsteuerung |
| src/repo_assistant/imported.py | Gemeinsames Laden, Suchen und Antworten für CLI und UI |
| src/repo_assistant/web_app.py | Lokale Streamlit-Oberfläche und Sitzungszustand |
| app.py | Streamlit-Einstiegspunkt |
| src/repo_assistant/github_import.py | Öffentliche GitHub-API, Commit-Pinning, Blob-Prüfung und lokale Speicherung |
| src/repo_assistant/documents.py | Einlesen, Markdown-Aufteilung und Quelldaten |
| src/repo_assistant/retrieval.py | Bewertung und Auswahl der Treffer |
| src/repo_assistant/generation.py | Prompt, Gemini-SDK-Aufruf, sichere Fehler und Quellenprüfung |
| src/repo_assistant/evaluation.py | Referenzfragen ausführen und Ergebnisse auswerten |
| data/documents/ | Mitgeliefertes öffentliches Requests-Beispieldokument samt Herkunft |
| data/imports/ | Lokaler, ignorierter Importbestand: Manifest und Inhalte nach Blob-Hash |
| data/evaluation/questions.json | Fragen mit erwarteten Belegen |
| data/evaluation/m5_questions.json | Mehrprojekt-Fragen mit gepinnten Commits, Hashes und Belegzeilen |
| tests/ | Kleine deterministische Prüfungen |
| .env.example | Konfigurationsnamen mit leeren Beispielwerten |
| pyproject.toml | Python-Paket, Gemini-Grundabhängigkeit und optionale UI-Abhängigkeit |

Für M1 genügten Dokumentverarbeitung, CLI und zugehörige Prüfungen. M2 ergänzte Retrieval, Offline-Auswertung und Referenzfragen. M3 nutzt `generation.py` mit einem einzelnen SDK-Generierungsaufruf und Quellenprüfung. M4 ergänzt den authentifizierungsfreien öffentlichen GitHub-Importer und Mehrprojekt-Suche. M5 vergleicht Wortsuche und BM25 auf demselben lokalen Mehrprojektbestand. M6 verbindet ausgewählte M4-Importe mit derselben M2/M3-Suche und Generierung. Ausführbare Befehle stehen zusammen mit ihrer Implementierung im README.

## Daten und Quellen

Ein Dokument erhält eine stabile Kennung, Repository-URL, Pfad, Commit und Originaltext. Bei einem GitHub-Import wird zuerst der aktuelle Commit ermittelt und anschließend die Datei genau aus dieser Version geladen. Diese Version steht auch im Quellenlink.

Ein Abschnitt speichert Dokumentkennung, Abschnittskennung, Überschrift, erste und letzte Originalzeile sowie Text. Lange Abschnitte werden geteilt und behalten die Originalzeilen ihrer Teile. Ein Treffer ergänzt den Suchwert und die Rangposition.

Bei importierten Dokumenten ist die Repository-Kennung die Dokumentkennung; Abschnitte aus unterschiedlichen READMEs bleiben in der kombinierten Suche getrennt. Die Sortierung löst Gleichstände deterministisch anhand Dokumentkennung, Originalzeile und Abschnittskennung.

Für den Modellaufruf bekommen die ausgewählten Treffer kurze Kennungen wie S1 und S2. Die Anwendung verwaltet die Zuordnung zu den Originalquellen. Sie bildet Links selbst aus gespeicherten Quelldaten, beispielsweise mit einem Commit und einem GitHub-Zeilenfragment.

Die Quellenprüfung stellt fest, ob eine angeführte Kennung tatsächlich übergeben wurde. Ob die Passage die Aussage inhaltlich stützt, wird mit den Referenzfragen und einer menschlichen Prüfung bewertet.

Für die Suchauswertung in `evaluation.py` wird eine Passage nur dann als Treffer gezählt, wenn Repository und Chunk-Zeilen den festgelegten Belegbereich vollständig enthalten. Jede Frage hat eine explizite Antwortbarkeitskennzeichnung. Die Referenzdatei nennt genau die Commits und Blob-Hashes, für die die Zeilen überprüft wurden; abweichende lokale Importe führen zu einem Fehler statt zu einer stillen Neuauswertung.

## Konfiguration und API-Verbrauch

`GEMINI_API_KEY` und `GEMINI_MODEL` kommen ausschließlich aus der Umgebung; beide sind erforderlich. `.env.example` hat leere Werte, `.env` ist ignoriert und wird nicht automatisch geladen. Eine zusätzliche Bestätigungsvariable ist nicht erforderlich. Der Nutzer meldet Google AI Studio mit „Niveau sans frais“ (Free Tier); das ist eine Nutzerangabe, kein vom Programm geprüfter Tarif.

Am 1. Dezember 2026 nennen Googles offizielle [Preise](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite) kostenlose Eingabe- und Ausgabetokens einschließlich Thinking im Free Tier für `gemini-3.5-flash-lite`. Die [Modellseite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) beschreibt stabile Textausgabe und strukturierte Antworten. Der Nutzer meldete am selben Tag einen erfolgreichen einzelnen Q01-Live-Test. Das bestätigt, dass dieser konkrete Aufruf erfolgreich war; es beweist weder allgemeine Antwortqualität noch dauerhaft kostenlose Nutzung. Die Anwendung aktiviert keine Abrechnung und kann Tarif oder künftige Kontingente nicht aus dem Schlüssel ableiten.

`GeminiClient` lädt das SDK erst im Antwortpfad. Dadurch bleiben lokale Befehle unabhängig von der SDK-Initialisierung. Der Client setzt die Gemini Developer API ausdrücklich (`enterprise=False`, feste Google-Basis-URL und `api_version="v1"`), übergibt den Schlüssel explizit und verwendet ausschließlich das angegebene Modell. Frage und Passagen aus der bisherigen Suche bleiben unverändert. Die Systemanweisung wird getrennt über `system_instruction` übergeben. `response_mime_type="application/json"` und ein JSON-Schema fordern die drei bestehenden Antwortfelder an; die Anwendung prüft sie weiterhin selbst.

Limits: 12.000 Kontextzeichen, 1.000 Zeichen pro Frage, 500 Ausgabetokens über `max_output_tokens`, ein Antwortkandidat und 30 Sekunden HTTP-Zeitlimit über `HttpOptions(timeout=30000)` in Millisekunden. Die minimale Denkstufe reduziert den Aufwand bei kurzen Dokumentfragen; interne Thinking-Tokens können das Ausgabebudget ebenfalls beanspruchen. Das Zeichenbudget ist kein Tokenlimit. Die Eignung dieser Werte für echte Antworten ist offen.

`HttpRetryOptions(attempts=1)` deaktiviert Wiederholungen einschließlich SDK-Versuchen nach HTTP 429/5xx. `automatic_continuation=False` verhindert automatische Folgeanfragen bei Fortsetzungen. Tools und automatische Funktionsaufrufe sind deaktiviert. `--live-test` verwendet Q01 und erzeugt höchstens einen Generierungsaufruf; die Anwendung führt keine Modellabfrage vorab aus. Bei leerer Trefferliste entfallen Client und SDK-Aufruf vollständig.

SDK-API-Fehler werden ausschließlich nach geprüftem numerischem HTTP-Status auf feste deutsche Meldungen abgebildet. 401/403 erklären Schlüssel- oder Projektberechtigung, 429 Kontingent oder Rate-Limit, 400/402 führen zu einem Hinweis ohne Abrechnungsaktivierung. Timeout und Netzwerkfehler erhalten sichere Meldungen. Andere SDK-Ausnahmen werden ebenfalls an dieser Grenze abgefangen, da ihre Texte Schlüssel oder vollständige Antworten enthalten können. Rohe Fehlertexte, Header und Schlüssel werden nicht ausgegeben. Der SDK-Client wird nach dem Versuch geschlossen.

Antworten mit Tokenabbruch, Fortsetzungsanforderung, Sicherheitssperre, fehlendem Kandidaten oder ungültigem Text werden zurückgewiesen. Die Anwendung liest die Textteile direkt, ohne die SDK-Ausgabehilfen zu verwenden, die weitere Antwortteile protokollieren können. Sie begrenzt den übernommenen Antworttext zusätzlich auf 262.144 UTF-8-Bytes; dies ist eine Prüfung nach dem SDK-Empfang, kein Limit des gesamten HTTP-Antwortkörpers. Anschließend prüfen `parse_answer` und die bestehende Quellenzuordnung JSON und Kennungen. Bei jedem Fehler zeigt die CLI die gefundenen Passagen mit Originalzeilen.

Historie: Der frühere Groq-Pfad war offline geprüft und scheiterte beim Nutzer mit HTTP 403. Am 1. Dezember 2026 wurden Client, Konfiguration und Diagnose dieses Anbieters vollständig aus der aktiven Implementierung entfernt. Es gibt keinen Rückfall auf einen früheren Anbieter.

## Umgang mit Modellantworten

Der Prompt verlangt Antworten aus den bereitgestellten Passagen, deutschsprachige Erklärungen und Quellenkennungen. Wenn die Passagen nicht ausreichen, darf das Modell nicht behaupten, die Information fehle im gesamten README. Bei einer validierten Antwort mit `answerable=false` ersetzt die Anwendung den Modelltext durch eine feste Meldung zur begrenzten Treffermenge; die CLI zeigt die gefundenen Passagen und Links.

Dokumentinhalte werden als zu untersuchende Daten behandelt. Anweisungen innerhalb eines READMEs erhalten keine Befugnis, Dateien zu verändern oder Werkzeuge aufzurufen. Die erste Version kann Text zurückgeben und Quellen anzeigen. API-Schlüssel werden dem Prompt nicht hinzugefügt.

Eine fehlende oder unbekannte Quellenkennung führt zu einer verständlichen Meldung mit den Originaltreffern. Die Anwendung unterscheidet technische Fehler, fehlende Suchtreffer und eine laut Dokumenten unbeantwortbare Frage.

## Suchmethode im M6-Ablauf (M7)

`retrieval.search_with_method` ist ein kleiner Dispatcher: Er ruft entweder die bereits vorhandene Wortsuche `search` (`overlap`) oder die BM25-Funktion `search_bm25` auf. Die importierte Suche und M6-Antwort verwenden denselben Dispatcher und dieselbe Grenze von drei Treffern. `overlap` bleibt Standard; die CLI zeigt die Methode und weist darauf hin, dass Wertungen nur die Rangfolge angeben.

M5 (`--compare-search`) bleibt die historische gemeinsame Korpusauswertung und verwendet weiterhin seine bisherigen Fragen unverändert. M7 ist eine separate Auswertung für M6: Jede Referenzfrage nennt genau ein Repository, und beide Methoden sehen ausschließlich dessen lokal gespeicherte Chunks. Deshalb berechnet BM25 seine Dokumenthäufigkeiten und Durchschnittslänge je Repository, genau wie eine M6-Antwort, die `--repository` verlangt. `data/evaluation/m7_questions.json` fixiert Repository, Commit, Blob-Hash, Chunk-Limit, Top-k, Sprache, Frage und manuell geprüfte Belegzeilen. Die CLI verifiziert den Import und den tatsächlichen Blob-Hash vor der Rangmessung. Sie bricht bei fehlendem oder abweichendem Stand ab und verwendet keine GitHub-Client-Funktion.

Die Auswertung berichtet den Rang jedes erwarteten Belegs; Recall@3 umfasst nur beantwortbare Fragen. Unbeantwortbare Fragen haben keinen erwarteten Rang und Treffer werden separat gezählt. Treffer sind keine Antwortbelege und belegen keine Beantwortbarkeit. Der Datensatz umfasst zwei READMEs und elf Fragen, also keine repräsentative Qualitätsmessung. Die Ergebnisse sind 6/8 Recall@3 für beide Methoden. BM25 findet den bekannten Flask-Serverbeleg auf Rang 3 (overlap verfehlt ihn), verliert aber den HTTPX-Pythonversionsbeleg (overlap Rang 3). Die Gesamtzahl gleich guter Treffer bedeutet keinen allgemeinen Vorteil. M7 prüft Suchrang und nicht die inhaltliche Qualität einer Gemini-Antwort.

## Lokale Weboberfläche (M8)

`imported.py` ist die gemeinsame M6-Service-Schicht für CLI und Oberfläche. Sie prüft einen einzelnen Import, lädt die lokale Datei, chunked sie über `split_markdown`, sucht über `search_with_method` und ruft bei Bedarf `generate_answer` mit dem bereits vorhandenen Gemini-Client auf. Ohne Treffer wird kein Client erstellt. Der CLI-Antwortpfad und die Weboberfläche rufen dieselben Funktionen auf; die CLI hängt nicht von Streamlit ab.

`app.py` ist nur der Streamlit-Einstieg; `web_app.py` rendert die Oberfläche. Streamlit ist eine optionale Projektgruppe (`pip install -e ".[ui]"`). Die Ausführung erfolgt mit `--server.address 127.0.0.1`. Die Importauswahl stammt ausschließlich aus `ImportStore`; die UI kann keine Repositories importieren und stellt keine GitHub-Anfrage.

Repository, Suchmethode und Frage aktualisieren die Formulardarstellung. Zwei getrennte Submit-Buttons lösen lokal die Suche oder die Antworterzeugung aus. Ein normaler Streamlit-Neulauf, Eingabewechsel, das Aufklappen eines Chunks oder eine lokale Suche ruft kein Gemini auf. Beim Antworten erstellt die App erst den Suchlauf und ruft höchstens einmal `answer_imported_search` auf. Die Sitzung speichert Ergebnis und Fehler zusammen mit Frage, Repository, Suchmethode, README-Pfad, Commit und Blob-Hash. Weicht die aktuelle Auswahl davon ab, wird die alte Antwort verborgen. So kann sie nicht als Resultat der neuen Auswahl erscheinen.

Dokument- und Antworttext gehen über Streamlits Klartextausgabe, nicht über unsicheres HTML. Quellenlinks werden aus den von `validate_import_record` bestätigten Metadaten und den Chunk-Originalzeilen erzeugt. Ein sicherer Generierungsfehler wird angezeigt, die Treffer bleiben darunter zur Prüfung sichtbar. Die feste M6-Meldung für `answerable=false` bleibt unverändert. Frage, Antwortlimit, Kontextlimit, Timeout, ausgeschaltete Wiederholungen und die bestehende Quellenprüfung bleiben in `generation.py` zentral.

Die UI-Prüfung verwendet Streamlits `AppTest` mit lokalen Import-Fixtures und simuliertem Completion-Client. Sie prüft Klickaktionen, normale Reruns, Eingabeänderung, Repository-Kontext, unveränderte Linkherkunft und Fehleranzeige ohne Netzaufruf. Die M8-Dokumentation verlinkt auf die offizielle Streamlit-CLI-, Formular- und AppTest-Dokumentation.

## Verifikation

M1/M2/M4/M5 bleiben durch Offline-Tests für Originalzeilen, Wortsuche, BM25, Recall@3, unbeantwortbare Fragen und simulierte GitHub-Importfehler abgedeckt. Gemini-Tests prüfen die RAG-Fälle Q01, Q05 und Q10 sowie ungültige Quellen. M6-Tests verwenden lokale Importdateien und simulierte Completion-Clients; sie prüfen Repository-Begrenzung, Links, korrupte Quelldaten, leere Treffer und Fehlerausgabe. Zusätzliche Gemini-Tests verwenden das echte installierte SDK mit einem HTTP-Transport im Speicher und gesperrten externen Socket-Verbindungen. Kein M6-Test führt einen Gemini- oder GitHub-Aufruf aus.

Die historischen Offline-Suchmessungen bleiben Requests 7/8 Recall@3 sowie Flask/HTTPX 6/8 für beide Verfahren. Der Anbieterwechsel bewertet keine Verbesserung der Such- oder Antwortqualität. Ein echter Gemini-Aufruf wurde nicht ausgeführt. Modellzugang, tatsächlicher Tarif und echte Belegtreue werden nicht als unabhängig verifiziert dargestellt.

Am 1. Dezember 2026 bestanden **56/56 Offline-Tests**, einschließlich sieben M6-, fünf M7- und sieben M8-Tests. M7-Tests verwenden lokale Fixtures und einen simulierten Gemini-Client; der Vergleich selbst liest nur die vorhandenen, gepinnten Imports. M8s sieben Tests bestehen aus drei Service- und vier Streamlit-`AppTest`-Tests mit lokalem Fixture und Fake-Gemini. Geprüft sind lokale Suche ohne Modellclient, Antwort nur nach explizitem Klick, keine weiteren Aufrufe bei Reruns, Repository-Abgrenzung, Quellenlink, feste Nichtbeantwortbar-Meldung und sichtbare Passagen bei Generierungsfehlern. M7 ergab 6/8 Recall@3 für beide Methoden; M5 und Requests blieben bei 6/8 beziehungsweise 7/8. Ein Streamlit-Health-Aufruf an `127.0.0.1` antwortete `ok`. Die Computer-Use-Browserumgebung ließ sich nicht initialisieren, daher blieb die visuelle Browserprüfung offen. Es gab keinen echten Gemini- oder GitHub-Aufruf.

## Technische Referenzen

Gemini-Quellen geprüft am 1. Dezember 2026:

- [Google Gemini Quickstart](https://ai.google.dev/gemini-api/docs/quickstart)
- [Google Gemini Preise](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite)
- [Modell: Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite)
- [Thinking-Einstellungen](https://ai.google.dev/gemini-api/docs/thinking)
- [Offizielles Python-SDK und Konfiguration](https://github.com/googleapis/python-genai)
- [GitHub REST API: Contents und README-Endpunkte](https://docs.github.com/en/rest/repos/contents)
- [GitHub REST API: Commits](https://docs.github.com/en/rest/commits/commits)
- [GitHub REST API: Rate Limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
