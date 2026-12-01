# Architektur

## Zweck und Status

Dieses Dokument beschreibt die vorhandene Anwendung und den schrittweisen Zielaufbau. M1–M5 sind implementiert. Die Anwendung liest das mitgelieferte Requests-README, teilt es in Abschnitte mit Originalzeilen, sucht lokal nach Wortüberschneidungen oder BM25 und vergleicht beide Verfahren offline anhand fest gepinnter Fragen zu Flask und HTTPX. Der vorhandene M3-Groq-Antwortpfad ist mit simuliertem Client geprüft; ein echter Nutzeraufruf wurde mit HTTP 403 abgewiesen, eine erfolgreiche Live-Antwort steht aus. M4 kann mehrere öffentliche GitHub-READMEs lokal importieren und durchsuchen.

Repo Assistant verwendet Dokumentation als Wissensquelle. Der Einstieg ist ein Python-Programm im Terminal. Die Dokumentsuche läuft lokal, die optionale Textgenerierung läuft über Groq. Dafür werden Frage und ausgewählte öffentliche Passagen übertragen. Ein früherer Live-Aufruf mit `openai/gpt-oss-20b` wurde mit HTTP 403 abgewiesen; ein erneuter Aufruf steht aus, bis Free-Tarif und Modellberechtigung für das konkrete Projekt geprüft sind.

## Entscheidungen

| Bereich | Vorgesehene Lösung | Grund |
| --- | --- | --- |
| Sprache | Python | Lesbarer Einstieg und direkter Zugang zu KI-Werkzeugen |
| Bedienung | Terminal | Sichtbare Zwischenergebnisse beim Lernen |
| Quelldaten | Mitgeliefertes Requests-README sowie ausdrücklich importierte öffentliche GitHub-READMEs | Reproduzierbare Versuche über Projektgrenzen |
| Zerlegung | Markdown-Abschnitte mit Zeilenangaben und Größenbegrenzung | Nachvollziehbare Quellen und begrenzter Kontext |
| Suche | Wortüberschneidungen als Baseline plus BM25 als messbarer Vergleich | BM25 beeinflusst seltene Wörter und Chunk-Längen; sein Nutzen wird auf denselben Daten geprüft |
| Generierung | Groq, Modell aus `GROQ_MODEL`; nur nach bestätigtem Free-Zugang verwenden | Gehostete Verarbeitung unter einem Budget von 0 Euro; Tarif und Zugriffsrechte sind kontospezifisch |
| Speicherung | UTF-8-Dateien nach Git-Blob-Hash plus atomische JSON-Manifestdatei | Vollständige Updates und lokale Quellenprüfung |
| Verifikation | Kleine Offline-Tests mit `unittest`; feste Referenzfragen ab Meilenstein 2 | Wiederholbare Prüfungen ohne API-Verbrauch |

Öffentliche Preise, tarifabhängige Rate-Limits und konkrete Projektberechtigungen werden getrennt dokumentiert. Open-Weight-Lizenz ist keine API-Preis- oder Zugriffsangabe. Groq ist eine technische Ausgangsentscheidung. Ein Anbieterwechsel soll die Dokumentverarbeitung und Referenzfragen weiterverwenden können.

## Datenfluss

Beim GitHub-Import fragt das Programm die Repository-Metadaten ab, bestimmt den aktuellen Commit des Standardbranchs und fragt das README mit genau diesem Commit als `ref` ab. Ohne angegebenen Dateipfad verwendet es GitHubs README-Endpunkt, ebenfalls mit diesem Commit. Ein alternativer Pfad wird über den Contents-Endpunkt am selben Commit geladen. Die Anwendung prüft die Base64-Kodierung, UTF-8 und den Git-Blob-Hash.

Der Inhalt wird als unveränderliche Datei nach Blob-Hash unter `data/imports/objects/` geschrieben. Eine Manifestdatei enthält genau einen aktuellen Eintrag je Repository, inklusive `repository`, `path`, `commit`, `blob_sha`, `source_url`, Importzeit und letztem Aktualisierungsstatus. Erst wenn die neue Datei vollständig geschrieben wurde, ersetzt ein atomisches Rename das Manifest. Dadurch zeigt es entweder vollständig auf die alte oder vollständig auf die neue Version. Bei Fehlern beim Abruf oder Manifest-Schreiben bleibt die alte Version lesbar. Erfolgreiche erneute Importe ersetzen den Eintrag mit demselben `owner/name`-Schlüssel und erzeugen keine doppelte aktive Quelle.

Bei Offline-Suchen meldet der Terminalstatus den beim Import festgehaltenen Commit. Er behauptet nicht, dass dieser Commit heute noch der neueste ist: Dafür wäre ein erneuter API-Aufruf nötig. Scheitert ein Update, nachdem ein neuer Remote-Commit festgestellt wurde, speichert die Anwendung den Fehlerstatus samt erkanntem Commit und meldet die lokale Kopie als veraltet. Bei einem früheren Netzwerkfehler ist die Aktualität unbekannt.

Bei einer Frage bewertet die vorhandene Wortsuche Abschnitte entweder aus einem lokalen Pfad, dem eingebauten Requests-Beispiel oder allen importierten Repositories. Die Option `--repository` begrenzt M4 auf ein Projekt. Jeder Chunk hat dessen Repository-Kennung sowie seine Originalzeilen. Die Trefferquelle wird aus dem zugehörigen Manifest-`source_url` mit Commit und Zeilenfragment gebildet. Schon diese Treffer bilden eine nutzbare Ausgabe. Für die bestehende M3-RAG-Version wird aus Frage und Treffern ein Prompt erstellt. Ein Prompt besteht hier aus Arbeitsanweisung und Eingaben für das Sprachmodell.

Der M5-Vergleich lädt nur die bereits importierten Dateien aus `data/imports/`. Die versionierte Referenzdatei bindet jede Frage an Commit und Blob-Hash von Flask und HTTPX. Nach Hash- und Zeilenprüfung erstellt die Anwendung die Chunk-Liste einmal und gibt dieselbe Liste und dieselben Fragen an Wortsuche und BM25. Für BM25 berechnet sie die Häufigkeit eines Wortes in den Chunks, seine Dokumenthäufigkeit und die mittlere Chunk-Länge. `k1=1.5` begrenzt den Zusatznutzen wiederholter Wörter; `b=0.75` gleicht die Chunk-Länge teilweise aus. Die IDF-Gewichtung erhöht seltene Wörter. Beide Ranglisten werden auf drei Treffer begrenzt und mit denselben erwarteten Passagen verglichen.

Referenzfragen sind explizit beantwortbar oder unbeantwortbar. Recall@3 zählt nur die beantwortbaren Fälle mit vollständig getroffenem erwarteten Zeilenbereich. Unbeantwortbare Fragen werden separat danach ausgewertet, ob Treffer erscheinen. Ein Treffer führt dadurch nicht automatisch zum Status „beantwortet“.

Der API-Client überträgt diesen Prompt und empfängt die Antwort. Anschließend prüft die Anwendung die Quellenkennungen und zeigt Antwort und Quellen an. Wenn kein Treffer vorliegt, meldet sie fehlende Belege ohne API-Aufruf. Ein Suchtreffer kann thematisch ähnlich sein und trotzdem die Frage offenlassen. Deshalb wird auch dieser Fall in der Antwortbewertung geprüft.

## Geplante Dateien

Die Einträge werden mit dem jeweils passenden Meilenstein angelegt.

| Pfad | Aufgabe |
| --- | --- |
| src/repo_assistant/cli.py | Argumente, Terminalausgabe und Ablaufsteuerung |
| src/repo_assistant/github_import.py | Öffentliche GitHub-API, Commit-Pinning, Blob-Prüfung und lokale Speicherung |
| src/repo_assistant/documents.py | Einlesen, Markdown-Aufteilung und Quelldaten |
| src/repo_assistant/retrieval.py | Bewertung und Auswahl der Treffer |
| src/repo_assistant/generation.py | Prompt und Groq-Aufruf |
| src/repo_assistant/evaluation.py | Referenzfragen ausführen und Ergebnisse auswerten |
| data/documents/ | Mitgeliefertes öffentliches Requests-Beispieldokument samt Herkunft |
| data/imports/ | Lokaler, ignorierter Importbestand: Manifest und Inhalte nach Blob-Hash |
| data/evaluation/questions.json | Fragen mit erwarteten Belegen |
| data/evaluation/m5_questions.json | Mehrprojekt-Fragen mit gepinnten Commits, Hashes und Belegzeilen |
| tests/ | Kleine deterministische Prüfungen |
| .env.example | Konfigurationsnamen mit leeren Beispielwerten |
| pyproject.toml | Python-Paket und benötigte Abhängigkeiten |

Für M1 genügten Dokumentverarbeitung, CLI und zugehörige Prüfungen. M2 ergänzte Retrieval, Offline-Auswertung und Referenzfragen. M3 nutzt `generation.py` mit einem einzelnen HTTP-Aufruf und Quellenprüfung. M4 ergänzt den authentifizierungsfreien öffentlichen GitHub-Importer und Mehrprojekt-Suche. M5 vergleicht Wortsuche und BM25 auf demselben lokalen Mehrprojektbestand. Ausführbare Befehle stehen zusammen mit ihrer Implementierung im README.

## Daten und Quellen

Ein Dokument erhält eine stabile Kennung, Repository-URL, Pfad, Commit und Originaltext. Bei einem GitHub-Import wird zuerst der aktuelle Commit ermittelt und anschließend die Datei genau aus dieser Version geladen. Diese Version steht auch im Quellenlink.

Ein Abschnitt speichert Dokumentkennung, Abschnittskennung, Überschrift, erste und letzte Originalzeile sowie Text. Lange Abschnitte werden geteilt und behalten die Originalzeilen ihrer Teile. Ein Treffer ergänzt den Suchwert und die Rangposition.

Bei importierten Dokumenten ist die Repository-Kennung die Dokumentkennung; Abschnitte aus unterschiedlichen READMEs bleiben in der kombinierten Suche getrennt. Die Sortierung löst Gleichstände deterministisch anhand Dokumentkennung, Originalzeile und Abschnittskennung.

Für den Modellaufruf bekommen die ausgewählten Treffer kurze Kennungen wie S1 und S2. Die Anwendung verwaltet die Zuordnung zu den Originalquellen. Sie bildet Links selbst aus gespeicherten Quelldaten, beispielsweise mit einem Commit und einem GitHub-Zeilenfragment.

Die Quellenprüfung stellt fest, ob eine angeführte Kennung tatsächlich übergeben wurde. Ob die Passage die Aussage inhaltlich stützt, wird mit den Referenzfragen und einer menschlichen Prüfung bewertet.

Für die Suchauswertung in `evaluation.py` wird eine Passage nur dann als Treffer gezählt, wenn Repository und Chunk-Zeilen den festgelegten Belegbereich vollständig enthalten. Jede Frage hat eine explizite Antwortbarkeitskennzeichnung. Die Referenzdatei nennt genau die Commits und Blob-Hashes, für die die Zeilen überprüft wurden; abweichende lokale Importe führen zu einem Fehler statt zu einer stillen Neuauswertung.

## Konfiguration und API-Verbrauch

GROQ_API_KEY und GROQ_MODEL werden aus der Umgebung geladen. Die vorhandene `.env.example` enthält leere Werte. Eine lokale `.env`-Datei wird durch Git ignoriert und nicht automatisch geladen. `GROQ_FREE_TIER_CONFIRMED=1` ist eine lokale Bestätigung, keine Tarif- oder Modellzugriffsprüfung. Vor dem Live-Aufruf muss der Nutzer in der Groq Console die Free-Stufe und Modellfreigabe im ausgewählten Projekt selbst prüfen.

Für den ersten Stand gelten ein maximaler Kontext von 12.000 Zeichen, ein Antwortlimit von 500 Completion-Tokens über das dokumentierte API-Feld `max_completion_tokens` und eine Wartezeit von 30 Sekunden. Die Frage ist zusätzlich auf 1.000 Zeichen begrenzt. Zeichen und Tokens sind verschiedene Größen, deshalb prüft ein späterer Live-Test die Eignung dieser Startwerte.

Eine Frage löst höchstens einen Generierungsaufruf aus. Der Standardbibliotheks-Client führt keine automatischen Wiederholungen aus; Anbieterwechsel sind nicht implementiert. Ein HTTP-429-Fehler wird als ausgeschöpftes Kontingent beziehungsweise Rate-Limit erklärt. Die Anwendung zeigt vorhandene Suchtreffer weiterhin an.

Bei einem `urllib.error.HTTPError` bildet `generation.py` zunächst eine feste Meldung aus dem HTTP-Status. `safe_http_diagnostic` liest höchstens 8.193 Bytes der vorhandenen Fehlerantwort und akzeptiert JSON nur bis 8.192 Bytes. Sie übernimmt ausschließlich `error.code` und `error.type` aus einer festen Liste bekannter Kennungen. Diese Liste verhindert die Ausgabe beliebiger Zeichenfolgen aus vermeintlichen Diagnosefeldern. Bei HTTP 403 unterscheiden `model_permission_blocked_org` und `model_permission_blocked_project` die Sperrebene. Unbekannte oder ungültige Werte werden einzeln verworfen; bei fehlendem JSON, ungültigem UTF-8, Lesefehler oder Übergröße bleibt nur der sichere HTTP-Status. Weder `error.message` noch Header oder die vollständige Antwort werden ausgegeben. Der Client schließt die Fehlerantwort und erzeugt wie bisher einen `GenerationError` ohne sichtbare ursprüngliche Exception. Die CLI zeigt anschließend die bereits gefundenen Passagen. Für den vergangenen echten 403 ist die Sperrebene weiterhin unbekannt; es gab keinen neuen Live-Aufruf.

Die Laufzeit der Anwendung liegt auf dem eigenen Laptop. Die Anwendung kann Tarif oder Modellberechtigung des Kontos nicht aus dem Modellnamen oder aus `GROQ_FREE_TIER_CONFIRMED` ableiten. Die aktuelle [Groq-Modellseite](https://console.groq.com/docs/model/openai/gpt-oss-20b) listet für `openai/gpt-oss-20b` $0.075/1M Input-Tokens und $0.30/1M Output-Tokens. Die getrennte [Rate-Limits-Seite](https://console.groq.com/docs/rate-limits) führt das Modell mit Free-Plan-Limits (aktuell 30 RPM, 1.000 RPD, 8.000 TPM, 200.000 TPD). Diese öffentlichen Angaben ersetzen nicht die Prüfung der konkreten Tarif- und Projektberechtigung; exakte Limits sind laut Anbieter organisationsspezifisch. Groq beschreibt HTTP 403 als Berechtigungsbeschränkung und weist darauf hin, dass Organisations- und Projektbeschränkungen Modellzugriff sperren können ([Fehlercodes](https://console.groq.com/docs/errors), [Modellberechtigungen](https://console.groq.com/docs/model-permissions)). Ein Nutzer-Live-Aufruf mit dem Modell schlug mit 403 fehl. Das Nutzerprojekt ist nicht einsehbar; daher ist die Free-Live-Prüfung offen und es erfolgte kein Wiederholungsaufruf.

Zur Prüfung in der Console: Organisation und API-Schlüssel zugehöriges Projekt wählen; unter `Settings → Billing` den Tarif `Free` prüfen, ohne ein Upgrade zu starten; unter `Settings → Organization → Limits` eine organisationsweite Modellsperre und unter `Settings → Projects → Limits` die Projektfreigabe prüfen. Organisationssperren haben Vorrang. Für die organisationsspezifischen Limits ist die [Limits-Seite](https://console.groq.com/settings/limits) maßgeblich. Die [Billing-FAQ](https://console.groq.com/docs/billing-faqs) beschreibt den Developer-Tarif als nutzungsabhängig abgerechnet. Ein 403 führt zu keiner automatischen Änderung am Modell oder Tarif. Ein 402 wird als Abrechnungsproblem mit Hinweis gegen Tarifaktivierung ausgegeben.

## Umgang mit Modellantworten

Der Prompt verlangt Antworten aus den bereitgestellten Passagen, deutschsprachige Erklärungen und Quellenkennungen. Bei fehlender Information soll das Modell diese Lücke ausdrücken.

Dokumentinhalte werden als zu untersuchende Daten behandelt. Anweisungen innerhalb eines READMEs erhalten keine Befugnis, Dateien zu verändern oder Werkzeuge aufzurufen. Die erste Version kann Text zurückgeben und Quellen anzeigen. API-Schlüssel werden dem Prompt nicht hinzugefügt.

Eine fehlende oder unbekannte Quellenkennung führt zu einer verständlichen Meldung mit den Originaltreffern. Die Anwendung unterscheidet technische Fehler, fehlende Suchtreffer und eine laut Dokumenten unbeantwortbare Frage.

## Verifikation

Offline-Tests prüfen die Erhaltung von Dokumentinhalt und Quellzeilen, die Wortsuche, BM25-Rangfolge und Gleichstände, Recall@3 und unbeantwortbare Treffer, M3-Quellenkennungen sowie M4-Imports mit simulierten GitHub-Antworten und simuliertem Transport. Sie decken Auto-README, alternative Pfade, Aktualisierung, mehrere Projekte, falsche Namen, fehlende Dateien, Netzwerkfehler, Schreibfehler und Commit-/Zeilenlinks ab. Seit dem 1. Dezember 2026 prüfen vier zusätzliche Tests sichere HTTP-Fehlerdetails, Rückfallfälle und erhaltene Textstellen. Alle 38 Tests bestanden ohne externe Netzwerk- oder KI-Aufrufe. Zusätzlich wurden Flask und HTTPX am 30. November 2026 live über die öffentliche GitHub-API ohne Anmeldung importiert und ihre Quellenlinks lokal geprüft.

Die M2-Auswertung hält die Requests-Version, Fragekennungen und Chunk-Größe fest. M5 hält zusätzlich beide Repository-Commits, Blob-Hashes, 12 Fragen, Chunk-Größe und BM25-Parameter fest. Im derzeit gemessenen Bestand erreichen beide Verfahren 6/8 = 75 % Recall@3; bei 3/4 unbeantwortbaren Fragen liefern sie trotzdem Treffer. Das belegt für diesen Testsatz keine Recall-Verbesserung durch BM25. Die Antwortprüfung bewertet Aussage, Beleg und Umgang mit fehlendem Wissen separat und ist nicht Teil dieses M5-Suchvergleichs.

## Technische Referenzen

Die Groq-Angaben wurden am 30. November 2026 gegen die folgenden offiziellen Dokumentationsseiten geprüft. Das konkrete Nutzerkonto, sein Tarif und seine Modellfreigabe wurden nicht geprüft; ein gemeldeter Live-Aufruf endete mit HTTP 403. Die API-Antwort wurde nicht erneut angefordert.

- [Groq Quickstart](https://console.groq.com/docs/quickstart)
- [Groq Rate Limits](https://console.groq.com/docs/rate-limits)
- [Groq Supported Models](https://console.groq.com/docs/models)
- [Groq Model Permissions](https://console.groq.com/docs/model-permissions)
- [Groq API Error Codes](https://console.groq.com/docs/errors)
- [Groq GPT-OSS 20B Model Pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b)
- [Groq Billing FAQs](https://console.groq.com/docs/billing-faqs)
- [Groq Model Deprecation](https://console.groq.com/docs/deprecations)
- [Groq API Reference](https://console.groq.com/docs/api-reference)
- [OpenAI Open Models](https://openai.com/open-models/)
- [GitHub REST API: Contents und README-Endpunkte](https://docs.github.com/en/rest/repos/contents)
- [GitHub REST API: Commits](https://docs.github.com/en/rest/commits/commits)
- [GitHub REST API: Rate Limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
