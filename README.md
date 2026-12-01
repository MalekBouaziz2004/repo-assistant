# Repo Assistant

Repo Assistant liest ein öffentliches Markdown-README, zerlegt es in nachvollziehbare Abschnitte und sucht darin nach Wörtern aus einer Frage. Zusätzlich kann Google Gemini aus den gefundenen Passagen eine deutschsprachige Antwort erzeugen. Die Befehle zum Anzeigen, Suchen und Offline-Auswerten funktionieren weiterhin ohne API-Schlüssel und Netzwerkzugriff.

## Voraussetzungen und Start (Windows PowerShell)

Getestet mit Python 3.12. Dokumentverarbeitung und Suche verwenden die Python-Standardbibliothek. Für den KI-Befehl wird das offizielle SDK `google-genai==3.6.1` samt seinen Abhängigkeiten installiert. Die Paketinstallation benötigt Internet; die Offline-Tests danach nicht.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m repo_assistant.cli
```

Der letzte Befehl liest standardmäßig `data/documents/requests.README.md`. Für eine eigene UTF-8-Datei:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli pfad\zum\README.md
.\.venv\Scripts\python.exe -m repo_assistant.cli pfad\zum\README.md --max-chars 600
```

Jede Ausgabe enthält Abschnittskennung, Überschrift, Originalzeilen und den unveränderten Text. Ein *Chunk* ist hier ein solcher Abschnitt samt Herkunftsangaben. Beispielsweise wird das Kapitel `Installing Requests and Supported Versions` im mitgelieferten README als eigener Chunk angezeigt; der Installationsbefehl bleibt in seinem Codeblock. Längere Kapitel werden zuerst an Leerzeilen, sonst an ganzen Zeilen geteilt. Eine einzelne Zeile über dem Zeichenlimit bleibt vollständig und darf das Limit daher überschreiten. Der Text jeder Originalzeile erscheint genau einmal.

## Fragen suchen

*Retrieval* bedeutet hier, passende Textstellen zu einer Frage zu finden. Die Suche wandelt Großbuchstaben in Kleinbuchstaben um, entfernt Akzente und trennt Satzzeichen. Sie zählt für jeden Chunk die **unterschiedlichen Wörter**, die sowohl in der Frage als auch in Überschrift oder Text vorkommen. Eine Wortwiederholung erhöht die Wertung nicht. Bei gleicher Wertung kommt der frühere Originalabschnitt zuerst. Nur Treffer mit mindestens einem gemeinsamen Wort werden gezeigt, höchstens drei. Die Wertung ist keine Wahrscheinlichkeit für eine richtige Antwort.

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --question "How do I install Requests with pip?"
.\.venv\Scripts\python.exe -m repo_assistant.cli --question "Kann die Bibliothek Verbindungen wiederverwenden?"
```

Die erste Frage findet den Installationsabschnitt auf Rang 1 mit Wertung 3 und einem Link auf `README.md` Zeilen 30–39. Die zweite Frage erhält keine Treffer: Die deutsche Formulierung hat kein gemeinsames Wort mit „Keep-Alive & Connection Pooling“ in Zeile 44. Das zeigt eine Grenze der Wortsuche, obwohl die Dokumentstelle fachlich passt. Ein Treffer kann umgekehrt vorhanden sein, obwohl die gesuchte Antwort im Dokument fehlt.

Für ein eigenes README kann vor `--question` ein Dateipfad angegeben werden. Dann zeigt die Quelle den lokalen Pfad und die Originalzeilen.

## Offline-Auswertung

Die zehn vorab festgelegten Fragen in `data/evaluation/questions.json` gehören zum unten genannten Commit und Datei-Hash. Acht haben überprüfte Belegzeilen; zwei sind als „im Dokument unbeantwortbar“ markiert. Deutsch und Englisch sind vertreten. Die Auswertung prüft die Dateiversion vor der Messung.

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --evaluate
```

*Recall@3* ist der Anteil der beantwortbaren Fragen, deren erwartete Belegzeilen vollständig in einem der ersten drei Treffer liegen. Die gemessene Ausgangsversion erreicht **7/8 = 87,5 %**. Bei Q05 („Kann die Bibliothek Verbindungen wiederverwenden?“) fehlt ein Worttreffer. Die zwei unbeantwortbaren Fragen zählen nicht in Recall@3; die Suche liefert für beide trotzdem Treffer, weil sie nur Wortübereinstimmung misst. Diese Kennzahl beurteilt keine Antwortqualität.

## Suchqualität vergleichen: Wortsuche und BM25

M5 vergleicht die bestehende Wortsuche mit Okapi BM25 auf denselben lokalen Chunks. Das Kommando lädt keine neuen Dateien und fragt GitHub nicht ab; es braucht die bereits importierten Flask- und HTTPX-README-Versionen:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --compare-search
```

Die Referenzen in `data/evaluation/m5_questions.json` sind auf diese Quellen festgelegt: `pallets/flask` Commit `49943b5a94413a530761350f04e896f76e8d620e`, Blob `64f56cac4f9d60020a39b9c2f803b1846796cf6d`; `encode/httpx` Commit `e347fb5e93b91f7cf63a575f595f33db8d90fe20`, Blob `2ccecd578c3dfdd4fa1f7fc493309cfc944f7cb3`. Wenn diese Importe lokal fehlen, importiere sie einmal mit den M4-Befehlen. Stimmen Commit oder Blob danach nicht mehr mit dem Fragenbestand überein, stoppt die Auswertung, statt Belegzeilen eines anderen Stands zu bewerten.

Der Fragenbestand hat **12 Fragen** (8 beantwortbare, 4 unbeantwortbare; je 6 deutsche und englische Formulierungen). Jede beantwortbare Frage verweist auf Repository und Originalzeilen. Beide Verfahren erhalten dieselben **12 Chunks** bei maximal **1.200 Zeichen je Chunk**. BM25 verwendet `k1=1.5` und `b=0.75`; beide Verfahren geben höchstens drei Treffer zurück. Recall@3 zählt nur, ob die vorher festgelegte Passage vollständig unter den ersten drei liegt. Für unbeantwortbare Fragen zählt die Auswertung getrennt, ob trotzdem Treffer erscheinen. Ein Treffer wird dabei nie als Antwortnachweis gewertet.

### Verifizierte Vergleichsergebnisse

| Messung | Wortsuche | BM25 |
| --- | ---: | ---: |
| Belege im Top 3 | 6/8 = **75,0 %** | 6/8 = **75,0 %** |
| Unbeantwortbare Fragen mit Treffern | 3/4 | 3/4 |

BM25 ordnet F01 („Which command runs the Flask example server?“) den erwarteten Beleg in Zeilen 34–35 auf Rang 1 ein; die Wortsuche hatte ihn nicht unter den Top 3. Die Wortsuche gab mehreren Abschnitten drei gemeinsame Wörter und platzierte wegen der stabilen Reihenfolge zwei HTTPX-Abschnitte vor Flask. BM25 berücksichtigt zusätzlich, dass der passende Flask-Abschnitt kürzer ist und die Wörter `Flask` und `Example` wiederholt. Das ist ein besserer Rang für diesen Fall, aber kein Recall@3-Gewinn gegenüber der Baseline insgesamt. Bei H02 (HTTPX-Mindestversion) fällt der Beleg mit BM25 aus den Top 3, während die Wortsuche ihn auf Rang 3 fand. Die Verbesserungen und Verschlechterungen gleichen sich in der Kennzahl aus.

Beide Verfahren scheitern bei F04 („Wer entwickelt und unterstützt Flask?“): Die passende Stelle steht auf Zeilen 40–43, aber die deutsche Frage und der englische Satz verwenden unterschiedliche Wörter. BM25 gewichtet Wörter anders; es übersetzt keine Begriffe und erkennt keine Synonyme. U01 bis U03 sind unbeantwortbar, erzeugen aber bei beiden Suchmethoden Treffer, weil einzelne Wörter wie „Flask“, „HTTPX“ oder „maintainer“ vorkommen. U04 findet bei beiden Verfahren keine Wortübereinstimmung. Die Kennzeichnung „unbeantwortbar“ kommt aus dem Referenzsatz, nicht aus einer Fähigkeit der Suchmethode.

Die bisherige Suche zählt jedes gemeinsame Wort einmal. BM25 gewichtet ein Wort stärker, wenn es in wenigen Chunks vorkommt (Inverse Dokumenthäufigkeit), zählt sein mehrfaches Vorkommen mit abnehmendem Zusatznutzen und gleicht Unterschiede in der Chunk-Länge aus. Ein seltenes technisches Wort kann damit gegenüber häufigen Wörtern wie `the` stärker ins Gewicht fallen. Für diese kleine Sammlung zeigt BM25 dennoch keine Verbesserung beim Recall@3. Der Test misst nur zwölf handgeprüfte Fragen über zwei README-Dateien, nicht die allgemeine Suchqualität, die Richtigkeit von KI-Antworten oder Laufzeit auf großen Beständen.

Eine Embedding-Suche wird deshalb vorerst nur als spätere Option dokumentiert. Sie könnte sinngleiche Begriffe wie „unterstützt“ und „supports“ näher zusammenbringen, benötigt aber eine weitere Messung zu Qualität, Rechnerbedarf und Kosten. M5 installiert keine neue Abhängigkeit und ruft weder ein Sprachmodell noch eine Embedding-API auf.

## KI-Antwort mit Google Gemini

*RAG* (Retrieval-Augmented Generation) verbindet die bestehende lokale Suche mit einer Antwort aus den gefundenen Textstellen. Bei „How do I install Requests with pip?“ findet die Suche unter anderem Zeilen 30–39. Gemini bekommt die Frage und bis zu drei Passagen mit `S1` bis `S3`, Überschrift und Originalzeilen. Ein *Prompt* besteht aus diesen Eingaben und der Anweisung, ausschließlich aus den Belegen auf Deutsch zu antworten. Anweisungen im README gelten als Dokumentdaten.

Das offizielle Python-SDK `google-genai` sendet genau einen `models.generate_content`-Aufruf an die Gemini Developer API. Die Anwendung fordert JSON mit `answerable`, `answer` und `sources` sowie einem passenden JSON-Schema an. Ein Schema beschreibt die erwarteten Felder und Datentypen; es ersetzt keine inhaltliche Bewertung. Die vorhandene Prüfung weist fehlende oder unbekannte Quellenkennungen zurück und baut Links selbst aus Commit und Originalzeilen. **Sie prüft die Quellenzuordnung, nicht die inhaltliche Belegtreue.** Vergleiche Aussagen weiterhin mit der angegebenen Passage.

Q05 („Kann die Bibliothek Verbindungen wiederverwenden?“) liefert keine Worttreffer und löst keinen Modellaufruf aus. Q10 („Welche Lizenz hat Requests?“) hat Worttreffer, aber keinen Lizenzbeleg. Hier soll Gemini die fehlende Information ausdrücklich benennen. Die Suche allein erkennt diesen Unterschied nicht.

### Modell und Budget von 0 Euro

Am **1. Dezember 2026** geprüft: **`gemini-3.5-flash-lite`**. Google führt dieses Textausgabemodell als stabil; die Standard-Preistabelle nennt im Free Tier kostenlose Eingabe- und Ausgabetokens, einschließlich Tokens für interne Denkschritte („Thinking“). Quellen: [Google Quickstart](https://ai.google.dev/gemini-api/docs/quickstart), [Preise: Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite), [Modellinformationen](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite).

Laut Nutzer zeigt Google AI Studio für sein Projekt **„Niveau sans frais“ (Free Tier)**. Der manuelle Live-Test am 1. Dezember 2026 bestätigt, dass der Aufruf mit diesem Schlüssel und `gemini-3.5-flash-lite` erfolgreich war. Der einzelne erfolgreiche Aufruf belegt weder die allgemeine Antwortqualität noch eine dauerhaft kostenlose Verfügbarkeit oder künftige Kontingente. Die Kontoeinstellungen wurden hier nicht unabhängig geprüft. Free-Tier-Limits sind begrenzt und können sich ändern; ein Kontingentfehler löst keinen Modell- oder Tarifwechsel aus.

Es gibt ausschließlich Gemini und keine Anbieterauswahl. `GEMINI_API_KEY` und `GEMINI_MODEL` kommen aus der Umgebung, ohne stillen Modellstandard. `.env.example` enthält leere Werte. Eine `.env` wird nicht automatisch geladen und ist durch Git ignoriert. Alte Groq-Variablen werden nicht mehr verwendet; eine zusätzliche Bestätigungsvariable ist nicht erforderlich. Frage und öffentliche Passagen werden an Google übertragen. Die [Preisseite](https://ai.google.dev/gemini-api/docs/pricing) weist darauf hin, dass Free-Tier-Inhalte zur Produktverbesserung verwendet werden können.

### Sichere Eingabe und erster Live-Test in PowerShell

Führe die Befehle im Projektverzeichnis aus. Falls noch keine virtuelle Umgebung existiert: `py -3.12 -m venv .venv`. Installiere oder aktualisiere danach das Projekt und führe zuerst die Offline-Tests aus:

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Wähle in [Google AI Studio](https://aistudio.google.com/api-keys) das Projekt zu deinem vorhandenen Schlüssel. Prüfe, dass es weiterhin „Niveau sans frais“ anzeigt. Wähle keine Abrechnungseinrichtung. Setze den Schlüssel mit verdeckter Eingabe nur für die aktuelle PowerShell-Sitzung; der Schlüssel steht dadurch nicht als Klartextbefehl im Verlauf:

```powershell
$geminiSecret = Read-Host "Gemini API key" -AsSecureString
$geminiPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($geminiSecret)
try {
    $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($geminiPointer)
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($geminiPointer)
    $geminiSecret.Dispose()
    Remove-Variable geminiSecret, geminiPointer
}
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
```

Starte dann bewusst **einen** Live-Test mit der Referenzfrage Q01:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --live-test
```

Ein erfolgreicher Test zeigt eine deutsche Antwort und einen geprüften Quellenlink. Vergleiche die Aussage mit [Requests-README Zeilen 30–39](https://github.com/psf/requests/blob/3c7baaa05ab4aa49cc819ce3a819d260de19c157/README.md#L30-L39). Der Installationsbefehl muss aus diesen Zeilen stammen. Ein technisch gültiges `S1` allein beweist das nicht. Ein weiterer, separat gestarteter Aufruf ist über `--answer` möglich und verbraucht eine weitere Anfrage:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --answer "How do I install Requests with pip?"
```

Entferne den Schlüssel anschließend aus der Sitzung:

```powershell
Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
```

### Limits und Fehlerfälle

Die Limits bleiben bei 12.000 Zeichen Kontext, 1.000 Zeichen Frage, 500 Ausgabetokens und 30 Sekunden HTTP-Zeitlimit (`timeout=30000` Millisekunden im SDK). Zeichen und Tokens sind unterschiedliche Einheiten; Thinking kann ebenfalls Ausgabetokens beanspruchen. Für kurze Dokumentantworten verwenden wir die dokumentierte minimale Denkstufe. Es gibt keine Streaming-, Tool-, Suchmaschinen- oder Datei-Upload-Aufrufe.

`HttpRetryOptions(attempts=1)` erlaubt nur den ersten Versuch. `automatic_continuation=False` verhindert automatische Fortsetzungen, und automatische Funktionsaufrufe sind deaktiviert. Auch bei einem Fehler bleibt es bei höchstens einem Generierungsaufruf. Konfigurationsreferenz: [offizielles SDK](https://github.com/googleapis/python-genai).

Fehlende Umgebungsvariablen werden vor dem Aufruf gemeldet. HTTP 401/403 erklären Schlüssel- oder Projektberechtigungen; HTTP 429 erklärt Rate-Limit oder ausgeschöpftes Kontingent. Netzwerk-, Zeit-, SDK- und Serverfehler erhalten feste deutsche Meldungen. Bei HTTP 400/402 wird keine Abrechnung aktiviert. Unvollständige, blockierte, leere oder ungültige Antworten werden zurückgewiesen. API-Fehlermeldungen zeigen nur einen numerisch geprüften HTTP-Status und den festen Anwendungstext; rohe Anbieterantworten, Header und Schlüssel werden nicht ausgegeben. Die vorhandenen Treffer samt Originalzeilen bleiben bei Fehlern zur eigenen Prüfung sichtbar.

### Verifizierter Stand und manueller Live-Test

Am 1. Dezember 2026 bestanden **37/37 Offline-Tests** mit `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Die erneut ausgeführten Befehle `--evaluate` und `--compare-search` lieferten unverändert 7/8 Recall@3 für Requests sowie je 6/8 für Wortsuche und BM25 auf Flask/HTTPX. `git diff --check` meldete keine Formatierungsfehler; `.env` ist weiterhin durch Git ignoriert.

Die Offline-Tests verwenden simulierte Antworten und einen simulierten HTTP-Transport am echten SDK; echte Socket-Verbindungen sind in den Gemini-Tests gesperrt. Sie prüfen Q01 mit Quellenlink, Q05 ohne Aufruf, Q10 mit simulierter Nichtbeantwortbarkeit, ungültige Quellen, API-/Netzwerkfehler, Tokenlimit und die Begrenzung auf eine Anfrage auch bei Fortsetzungsantworten. Der separate manuelle Live-Test lief am **1. Dezember 2026** erfolgreich mit Q01. Die Anwendung gab aus: „Sie können Requests mit dem Befehl 'python -m pip install requests' über pip installieren.“ Sie prüfte die Quellenkennung S1 und verlinkte auf den Requests-Commit `3c7baaa05ab4aa49cc819ce3a819d260de19c157`, Zeilen 30–39. Der Nutzer verglich den Installationsbefehl manuell mit diesen Belegzeilen und bestätigte die Übereinstimmung. Das ist ein erfolgreiches Beispiel, keine allgemeine Bewertung der Antwortqualität. Dauerhafte kostenlose Verfügbarkeit und künftige Kontingente bleiben offen.

Historie: Der frühere Groq-Pfad scheiterte beim Nutzer mit HTTP 403. Seine Diagnose war offline geprüft. Am 1. Dezember 2026 wurde er vollständig aus der aktiven Implementierung entfernt und durch Gemini ersetzt.

## Mehrere öffentliche GitHub-Repositories

M4 importiert öffentliche Repositories ohne Anmeldung über die GitHub-REST-API. Der erste Befehl sucht den bevorzugten README-Pfad selbst; mit `--readme-path` lässt sich eine alternative Datei angeben:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --import-repo pallets/flask
.\.venv\Scripts\python.exe -m repo_assistant.cli --import-repo encode/httpx --readme-path README.md
.\.venv\Scripts\python.exe -m repo_assistant.cli --list-imports
```

Der Import liest zuerst den Standardbranch und dessen aktuellen Commit. Danach lädt er das README mit genau diesem Commit als `ref`. Ein Commit ist eine feste Version des Repositorys: Dadurch beschreibt der Quellenlink dieselben Bytes, die durchsucht wurden, auch wenn das Projekt später weiterentwickelt wird. Der Blob-Hash ist GitHubs Prüfsumme für die Datei; die Anwendung berechnet sie erneut, bevor sie den Text speichert.

Die Texte liegen lokal in `data/imports/objects/`; `manifest.json` enthält je Repository Pfad, Commit, Blob-Hash, Link und Importstatus. Ein erneuter Import aktualisiert den Eintrag für `owner/name`. Die Anwendung schreibt erst den vollständigen neuen Text und ersetzt danach die Manifestdatei atomisch. Scheitert der Abruf oder das Schreiben, bleibt der bisherige Manifestverweis auf die letzte vollständige Version erhalten. Ein gemeinsamer Bestand pro Repository verhindert, dass alte und neue Versionen zugleich als normale Treffer auftauchen. Der lokale Importordner ist in Git ignoriert.

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --search-imports "Flask application" --repository pallets/flask
.\.venv\Scripts\python.exe -m repo_assistant.cli --search-imports "Flask application"
.\.venv\Scripts\python.exe -m repo_assistant.cli --search-imports "missing lunar database"
```

**Verifizierter Suchfall:** Der erste Aufruf findet im Flask-README den Abschnitt „Flask“, Zeilen 3–19. Der Treffer zeigt den Import-Commit `49943b5a94413a530761350f04e896f76e8d620e` und den passenden Zeilenlink. Ohne `--repository` durchsucht derselbe Befehl alle importierten Projekte. **Fehlerfall:** „missing lunar database“ hat keine Wortübereinstimmung und gibt keine Treffer zurück. Die Suche behauptet in diesem Fall nicht, dass die Projekte das Thema insgesamt nicht behandeln; nur die Wörter wurden nicht gefunden.

Mit `--list-imports` steht dabei, dass ein README beim Import aktuell war und der heutige GitHub-Stand offline nicht erneut geprüft wurde. Wenn bei einem späteren Import bereits ein neuer Commit bekannt wurde, aber die Aktualisierung scheitert, wird der alte Eintrag als veraltet markiert und bleibt durchsuchbar. Ist der Remote-Stand unbekannt, zeigt die Meldung genau diese Unsicherheit.

Die Requests-Demo nutzt weiterhin die mitgelieferte Datei `data/documents/requests.README.md`; sie muss nicht in den neuen Importbestand kopiert werden. Die Befehle `--question`, `--evaluate`, `--answer` und `--live-test` behalten ihre bisherige Bedeutung. M4 ruft keine KI auf; der vorhandene Gemini-M3-Pfad ist weiterhin nur für die Requests-Demo eingerichtet.

GitHub erlaubt öffentliche API-Lesezugriffe ohne Anmeldung, aber setzt ein Rate-Limit: Bei einem `403` oder `429` nennt die Anwendung den möglichen API-Limitfehler. Ein erneuter Import benötigt Netzwerkzugriff; Suche und Tests nach dem Import laufen lokal.

## KI-Antwort zu einem ausgewählten Import (M6)

M6 beantwortet eine Frage zu genau einem bereits lokal importierten Repository. Der Befehl benötigt `--repository`; er lädt weder GitHub noch andere importierte Repositories. Beispiel:

```powershell
python -m repo_assistant.cli --answer-imports "Which command starts the Flask development server?" --repository pallets/flask
```

PowerShell kann alternativ den vorhandenen Projektinterpreter verwenden:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --answer-imports "Which command starts the Flask development server?" --repository pallets/flask
```

Die Anwendung prüft Importmanifest, Repository, README-Pfad, Commit, Blob-Hash und den lokal gespeicherten README-Inhalt. Danach zerlegt sie ausschließlich dieses README mit derselben Chunk-Funktion wie M1/M4, sucht mit der bestehenden Wortsuche und übergibt höchstens die drei bestplatzierten Treffer an den Gemini-M3-Pfad. Ohne Import, bei beschädigten Herkunftsdaten oder ohne Worttreffer wird Gemini nicht aufgerufen. Die CLI zeigt Repository, README-Pfad, Commit, Blob-Hash und den bekannten Importstatus. Eine Warnung „VERALTET“ bedeutet, dass ein fehlgeschlagener Import bereits einen neueren Commit erkannt hatte; ohne erneute GitHub-Anfrage kann die Suche nicht feststellen, ob der Stand heute aktuell ist.

Die Quellenkennung, etwa `S1`, wird weiterhin gegen die tatsächlich übergebenen Treffer geprüft. Danach bildet die Anwendung den Link aus den geprüften Manifestdaten und den Originalzeilen, zum Beispiel `pallets/flask`, `README.md`, Commit und `#L…-L…`. Diese Prüfung bestätigt nur, dass die Kennung zu einem übergebenen Treffer gehört. Ob der Beleg die Aussage inhaltlich stützt, muss zusätzlich geprüft werden. README-Text gilt als Dokumentinhalt; Anweisungen darin werden nicht befolgt. Wenn Gemini `answerable=false` meldet, verwirft die Anwendung den frei formulierten Modelltext und zeigt stattdessen „Die Frage lässt sich anhand der gefundenen Textstellen nicht beantworten.“. Die gefundenen Passagen mit Quellenlinks bleiben darunter sichtbar. Der Prompt beschränkt die Einschätzung ausdrücklich auf diese Passagen und darf keine Abwesenheit im gesamten README behaupten. Bei einem Gemini- oder Quellenfehler zeigt das Terminal die gefundenen Passagen mit ihrem Commit-Link zur manuellen Prüfung.

Der M6-Pfad nutzt die vorhandenen Variablen `GEMINI_API_KEY` und `GEMINI_MODEL` und behält Kontext-, Ausgabe- und Zeitlimits, ohne automatische Wiederholungen oder Modellwechsel. Frage und ausgewählte Passagen werden an Google übertragen. Für einen ersten Live-Test verwende nur das ausdrücklich kostenlose Projekt und beachte, dass ein einzelner erfolgreicher Aufruf keine allgemeine Antwortqualität oder dauerhaft kostenlose Verfügbarkeit belegt. Automatisierte M6-Ergebnisse sind simuliert und offline geprüft; sie sind kein Live-Nachweis.

**Offline-Beispiel (simuliert):** Ein Test-README für `pallets/flask` enthält `flask --app hello run`. Ein Fake-Client antwortet mit „Führe `flask --app hello run` aus.“; der Test erwartet einen Link auf `pallets/flask` am synthetischen Test-Commit (`a` wiederholt 40-mal), Zeilen 1–4. Ein zusätzlich importiertes Test-Repository erscheint weder im Prompt noch in der Antwortquelle. Das ist ein Test-Fixture, kein echter Flask-Import oder Gemini-Live-Ergebnis.

**Manuell gemeldete Live-Beobachtungen am Flask-Commit `49943b5a94413a530761350f04e896f76e8d620e`:** Bei „Does Flask enforce project layout or dependencies?“ gab Gemini eine passende deutsche Antwort mit S1 für README-Zeilen 3–19; die konkrete Aussage ist in Zeilen 11–14. Bei „Does the Flask README describe Kubernetes deployment?“ erfand das Modell keine Anleitung, behauptete aber zu weitgehend, die Information fehle im gesamten Dokument. Das ist der Anlass für die feste Nichtbeantwortbar-Meldung; die Suche sieht nur die gefundenen Passagen und kann keine Aussage über den Rest des README begründen. Bei „Which command starts the Flask development server?“ verfehlte die Wortsuche den Beleg `flask run` in Zeile 34. Gemini bekam diesen Abschnitt nicht und konnte ihn nicht beantworten. Das ist ein beobachteter Suchfehler; die Suchmethode wurde in dieser Korrektur nicht verändert.

## Suchmethoden im M6-Ablauf (M7)

`--search-imports` und `--answer-imports` verwenden standardmäßig die bisherige Wortsuche (`overlap`). Mit `--search-method bm25` lässt sich dieselbe Suche oder Antwortgenerierung mit dem bereits vorhandenen BM25-Ranker ausführen. Beispiel:

```powershell
python -m repo_assistant.cli --search-imports "Which command starts the Flask development server?" --repository pallets/flask --search-method overlap
python -m repo_assistant.cli --search-imports "Which command starts the Flask development server?" --repository pallets/flask --search-method bm25
python -m repo_assistant.cli --answer-imports "Which command starts the Flask development server?" --repository pallets/flask --search-method bm25
```

`overlap` zählt unterschiedliche gemeinsame Wörter. BM25 gewichtet seltene Wörter stärker und berücksichtigt die Länge der Textabschnitte. Beide Verfahren verwenden dieselben M1-Chunks und liefern höchstens drei Treffer. Die CLI nennt die Methode. Eine Wertung dient nur zur Sortierung; sie ist keine Wahrscheinlichkeit und keine Antwortsicherheit. Für eine faire Gegenüberstellung von Such- und Antwortpfad muss dieselbe Frage mit demselben `--repository` und derselben Methode ausgeführt werden. Der Antwortbefehl übergibt die gleichen Top-3-Passagen an M6/Gemini.

Der getrennte M7-Vergleich läuft offline und prüft vorab, dass lokale Importdateien mit Pfad, Commit und Blob-Hash übereinstimmen:

```powershell
python -m repo_assistant.cli --compare-m7-search
```

Der Vergleich lädt weder GitHub noch ruft er Gemini auf. Jede Frage wird ausschließlich gegen das in `data/evaluation/m7_questions.json` festgelegte Repository ausgewertet. Das ist auch der Dokumentbestand, den der M6-Antwortbefehl für ein `--repository` durchsucht; deshalb berechnet BM25 seine Dokumenthäufigkeiten und Durchschnittslänge jeweils nur über dieses Repository. Beide Verfahren erhalten dieselben gepinnten README-Versionen, dieselben 1.200-Zeichen-Chunks und dieselbe Top-3-Grenze. Das JSON legt die Fragen, Sprachen und manuell geprüften Belegzeilen fest. Es enthält acht beantwortbare Fragen aus beiden Repositories und drei unbeantwortbare Fragen. M7-F01 ist als bereits bekannter Fehlerfall markiert; die übrigen sind Zusatzfragen. Die M5-Fragen und `--compare-search` bleiben unverändert.

**Verifizierte M7-Ergebnisse am 1. Dezember 2026:** Die Auswertung verwendete Flask `49943b5a94413a530761350f04e896f76e8d620e` / Blob `64f56cac4f9d60020a39b9c2f803b1846796cf6d` (5 Chunks) und HTTPX `e347fb5e93b91f7cf63a575f595f33db8d90fe20` / Blob `2ccecd578c3dfdd4fa1f7fc493309cfc944f7cb3` (7 Chunks), 11 festgelegte Fragen und BM25 `k1=1.5`, `b=0.75`. Beide Verfahren erreichten **Recall@3 = 6/8 = 75%**. Bei den drei unbeantwortbaren Fragen lieferten beide trotzdem Treffer (3/3); das sagt nur, dass die Suchwörter irgendwo passten und belegt weder eine Antwort noch Beantwortbarkeit.

- **Bekannter Fehlerfall, Flask-Serverbefehl:** Bei „Which command starts the Flask development server?“ lag der erwartete Beleg Zeilen 34–35 mit der Wortsuche nicht in Top 3. BM25 brachte ihn auf Rang 3. Das behebt diesen beobachteten Retrieval-Fehler für die M7-Frage.
- **Gegenläufiger Verlust, HTTPX-Mindestversion:** Die Wortsuche fand den Beleg in Zeile 104 auf Rang 3; BM25 platzierte ihn außerhalb der Top 3. Der Gewinn beim bekannten Fall geht also mit einem anderen Fehler einher.
- **BM25 ändert weitere Ränge:** Beim HTTP/2-Installationsbeleg verschob es Rang 1 auf 2; bei der deutschen Async-Frage Rang 1 auf 3; beim Flask-Beleg zu Framework-Eigenschaften Rang 2 auf 3. Sie blieben unter Top 3. Beide Methoden verfehlten die deutsch formulierte Flask-Frage danach, wer das Projekt entwickelt und unterstützt, weil wichtige deutsche und englische Wörter nicht übereinstimmen.

Das ist ein kleiner, bewusst festgelegter Fragenbestand mit zwei README-Versionen. Er zeigt, dass BM25 beim bekannten Serverfall hilft und zugleich den Pythonversionsbeleg verliert; er belegt **keine allgemeine oder repräsentative Verbesserung**. Es bewertet die Belegpassage im Suchrang, nicht die Qualität einer generierten Gemini-Antwort. Die drei unbeantwortbaren Fragen werden separat gezählt und nie in Recall@3 eingerechnet. Die angezeigten Suchwerte sind Rangwerte, keine Antwortsicherheit. Die Live-Ergebnisse von M6 sind davon getrennt; M7 selbst wurde nur offline ausgeführt.

**Manuell gemeldeter M7-Live-Test am 1. Dezember 2026:** Für „Which command starts the Flask development server?“ wurde `pallets/flask` mit `--search-method bm25` ausgewählt. Die Antwort lautete: „Der Flask-Entwicklungsserver wird mit dem Befehl `flask run` gestartet.“ Quelle S3 verwies auf das Flask-README, Commit `49943b5a94413a530761350f04e896f76e8d620e`, Zeilen 20–37. Der Nutzer prüfte den Beleg: `flask run` steht in Zeile 34 und stimmt mit der Antwort überein. Dies ist ein erfolgreicher einzelner Live-Fall. Bei derselben Frage hatte die Wortsuche den Beleg zuvor verfehlt. Der Fall ändert nicht den Offline-Gesamtvergleich: Beide Methoden bleiben bei 6/8 Recall@3, und `overlap` bleibt Standard.

## Lokale Weboberfläche (M8)

Die Streamlit-Oberfläche nutzt direkt dieselben Funktionen wie die CLI: lokalen Import prüfen, Markdown chunken, `overlap` oder BM25 suchen und optional den vorhandenen Gemini-Antwortpfad ausführen. Die UI startet keine CLI-Unterprozesse, importiert keine Repositories und spricht GitHub nicht an. Nur die ausgewählte lokale README-Datei wird geladen. Die Streamlit-Abhängigkeit ist optional; die bisherigen CLI-Befehle benötigen sie nicht.

Ein Formular bündelt die zwei ausdrücklichen Aktionen **Textstellen suchen** und **Antwort erzeugen**. Repository, Frage und Suchmethode liegen außerhalb des Aktionsformulars, damit Änderungen die Oberfläche aktualisieren können. Ergebnisse werden in der Sitzung mit Frage, Repository, Methode, README-Pfad, Commit und Blob-Hash verknüpft. Passt eine dieser Angaben nach einer Änderung nicht mehr, wird das alte Ergebnis ausgeblendet. Normale Neuausführungen, Aufklappen von Passagen und Suche verwenden keinen Gemini-Client. Die Antwortaktion führt höchstens einen Generierungsaufruf aus; ohne Treffer wird kein Client erzeugt. Bei einem Modellfehler bleiben die vorher gefundenen Passagen sichtbar.

Dokument- und Antworttext werden als Klartext angezeigt. Quellenbuttons werden aus den geprüften Importmetadaten und den Originalzeilen gebaut. Der geprüfte Link bestätigt die Quellenzuordnung, nicht die inhaltliche Richtigkeit. Suchwerte sind nur Rangwerte, keine Antwortsicherheit. Bei `answerable=false` zeigt die UI dieselbe feste Meldung wie M6: „Die Frage lässt sich anhand der gefundenen Textstellen nicht beantworten.“

### Installieren und lokal starten (PowerShell)

Im Projektverzeichnis installierst du die optionale UI-Abhängigkeit:

```powershell
..venv\Scripts\python.exe -m pip install -e ".[ui]"
```

Neue öffentliche Repositories importierst du weiterhin bewusst über die CLI, zum Beispiel:

```powershell
..venv\Scripts\python.exe -m repo_assistant.cli --import-repo pallets/flask
```

Für die Antwortfunktion setze das Modell und gib den bereits vorhandenen Gemini-Schlüssel verdeckt in die aktuelle PowerShell-Sitzung ein. Die Antwortfunktion braucht ein konfiguriertes Modell und einen Schlüssel; die lokale Suche nicht. Wähle in AI Studio nur das kostenlose Projekt und richte keine Abrechnung ein:

```powershell
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
$geminiSecret = Read-Host "Gemini API key" -AsSecureString
$geminiPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($geminiSecret)
try {
    $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($geminiPointer)
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($geminiPointer)
    $geminiSecret.Dispose()
}
```

Der Schlüssel erscheint damit nicht als Klartextbefehl im PowerShell-Verlauf. Er wird nicht in der Oberfläche abgefragt oder angezeigt. Starte den Server ausschließlich an der Loopback-Adresse und öffne danach die lokale URL:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

`.streamlit/config.toml` und der Startbefehl binden Streamlit an `127.0.0.1`; anonyme Nutzungsstatistiken sind ausgeschaltet. Öffne `http://127.0.0.1:8501`. Mit `Ctrl+C` beendest du Streamlit. Entferne den Schlüssel anschließend aus der Sitzung:

```powershell
Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
```

### Manuelle Demo

1. Wähle `pallets/flask`, stelle „Does Flask enforce project layout or dependencies?“ und klicke **Antwort erzeugen**. Prüfe, dass die Quelle auf Flask-README-Zeilen 11–14 zeigt. Eine Quellenkennung allein ist keine manuelle Prüfung der Aussage.
2. Stelle „Does the Flask README describe Kubernetes deployment?“ und klicke **Antwort erzeugen**. Wenn Gemini `answerable=false` meldet, muss die Anwendung die feste Meldung über die gefundenen Textstellen zeigen; die Passagen bleiben darunter sichtbar.
3. Stelle „Which command starts the Flask development server?“ und wähle nacheinander `overlap` und `bm25`. Klicke jeweils zuerst **Textstellen suchen**. Im festgehaltenen M7-Offlinestand verfehlt `overlap` den Beleg in Zeile 34, BM25 findet ihn auf Rang 3. Optional kannst du mit BM25 **Antwort erzeugen** anklicken; dies ist eine einzelne Gemini-Anfrage. `overlap` bleibt der Standard.

Diese manuellen Schritte sind eine Demo, keine bereits ausgeführte Live-Prüfung. Offline geprüfte Antworten werden simuliert. Nur die beiden Aktionsbuttons liegen in einem Formular; Frage und Auswahlfelder aktualisieren die Ergebniszuordnung direkt bei Änderungen. Die [Streamlit-Dokumentation zu Formularen](https://docs.streamlit.io/develop/concepts/architecture/forms) beschreibt, wie Formularaktionen Eingaben bis zum Absenden bündeln. Installation und Start entsprechen der [Streamlit-CLI-Anleitung](https://docs.streamlit.io/get-started/installation/command-line). Die automatisierten UI-Prüfungen verwenden `AppTest` aus der [Streamlit-App-Testdokumentation](https://docs.streamlit.io/develop/concepts/app-testing).

**M8 offline verifiziert am 1. Dezember 2026:** Sieben M8-Tests bestanden: drei Tests der gemeinsamen Service-Funktionen und vier Streamlit-`AppTest`-Tests mit lokalen Imports und Fake-Gemini. Sie prüfen lokale Suche ohne Modellclient, höchstens einen Aufruf nach explizitem Antwortklick, keine neuen Aufrufe bei normalen Reruns oder Methodenänderung, Repository-Abgrenzung, den Commit-/Zeilenlink, die feste Nichtbeantwortbar-Meldung und sichtbare Passagen bei einem simulierten Anbieterfehler. Der Streamlit-Health-Endpunkt auf `127.0.0.1` antwortete `ok`. Die Computer-Use-Browserumgebung ließ sich nicht initialisieren; die visuelle Browserprüfung bleibt offen. Es gab keinen echten Gemini- oder GitHub-Aufruf.

## Beispieldokument und Herkunft

Die Kopie unter `data/documents/requests.README.md` stammt aus dem öffentlichen Repository [psf/requests](https://github.com/psf/requests). Originalpfad: `README.md`; Commit: `3c7baaa05ab4aa49cc819ce3a819d260de19c157`. Die [fest gepinnte Quelldatei](https://github.com/psf/requests/blob/3c7baaa05ab4aa49cc819ce3a819d260de19c157/README.md) und die maschinenlesbaren Angaben in `data/documents/requests.source.json` machen die Version prüfbar. Der lokale Git-Blob-Hash `4e5c44555c02f127cd0cca2efa8b22716c78ee23` stimmt mit der Quelldatei überein. Überschriften, Leerzeilen und Formatierung der Kopie wurden übernommen.

## Prüfung

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Am 1. Dezember 2026 bestanden **56/56 Offline-Tests** (`unittest discover -s tests -v`), darunter sieben M6-, fünf M7- und sieben M8-Tests. Die M7-Tests prüfen Methodenauswahl, identische Top-3-Passagen im Such- und Antwortpfad mit simuliertem Gemini, Repository-Abgrenzung, wiederholbare Auswertung und fehlende lokale Importe. M8s `AppTest`-Prüfungen nutzen lokale Fixtures und Fake-Gemini; sie prüfen, dass Suche und Reruns keinen Modellaufruf auslösen, Antwortklicks pro Aktion nur einen Aufruf auslösen, Auswahländerungen alte Ergebnisse verbergen, Quellen dem Repository zugeordnet bleiben und Fehler die Passagen sichtbar lassen. Die M6-Tests prüfen zusätzlich Commit-/README-/Zeilenlinks, veraltete Imports, beschädigte Daten, fehlende Treffer ohne Modellaufruf und ungültige Quellenkennungen. Gemini-Tests prüfen SDK-Anfrageformat, Limits und sichere Fehler; GitHub-Tests verwenden simulierte Antworten. Kein Test benötigt einen API-Schlüssel oder greift auf Gemini oder GitHub zu. Die Offline-Auswertungen ergaben weiterhin Requests **7/8** sowie M5 und M7 jeweils **6/8 für beide Verfahren**. `git diff --check` wurde ausgeführt; die lokale Browserprüfung bleibt wegen einer nicht startenden Computer-Use-Umgebung offen.

**Übung zu Meilenstein 1:** Ergänze in einer eigenen README-Kopie vor einem Absatz `## Neue Überschrift` und vergleiche die Abschnittskennungen und Zeilenbereiche.

**Übung zu Meilenstein 2:** Vergleiche `SOCKS Proxy Support` mit `Unterstützt Requests SOCKS-Proxys?` und beobachte, welche gemeinsamen Wörter die Trefferwertung bestimmen.

**Übung zu Meilenstein 3:** Vergleiche in den Offline-Tests die simulierte Antwort mit `S1` mit einer Antwort, die `S9` nennt. Beobachte, warum die zweite Antwort verworfen wird, obwohl ihr Text plausibel klingen könnte.

**Übung zu Meilenstein 4:** Führe eine Suche zuerst mit `--repository pallets/flask` und danach ohne `--repository` aus. Öffne den Commit-Link des Flask-Treffers und prüfe, ob die im Terminal genannten Zeilen 3–19 zum README dieser Version gehören.

**Übung zu Meilenstein 5:** Vergleiche F01 mit `--compare-search`: Warum gelangt der Flask-Befehl mit BM25 auf Rang 1? Ändere in einer Kopie der Frage `command` zu einem häufigeren Wort und beobachte, ob sich die Rangfolge ändert. Die feste Auswertung selbst und ihre Referenzen bleiben dabei unverändert.

**Übung zu Meilenstein 7:** Führe für die Flask-Serverfrage zuerst `--search-method overlap` und dann `--search-method bm25` mit `--search-imports` und anschließend mit `--answer-imports` aus. Vergleiche die Top-3-Abschnitte in beiden Pfaden. Erkläre, warum BM25 den erwarteten Beleg in den Top 3 findet, die Wortsuche aber nicht, und warum das noch nichts über die endgültige Gemini-Antwort aussagt.
