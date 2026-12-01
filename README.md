# Repo Assistant

Repo Assistant liest ein öffentliches Markdown-README, zerlegt es in nachvollziehbare Abschnitte und sucht darin nach Wörtern aus einer Frage. Zusätzlich kann Groq aus den gefundenen Passagen eine deutschsprachige Antwort erzeugen. Die Befehle zum Anzeigen, Suchen und Offline-Auswerten funktionieren weiterhin ohne API-Schlüssel und Netzwerkzugriff.

## Voraussetzungen und Start (Windows PowerShell)

Getestet mit Python 3.12. Die Anwendung verwendet nur die Python-Standardbibliothek; für den KI-Befehl wird eine HTTPS-Anfrage an Groq gesendet.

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

## KI-Antwort mit Groq

*RAG* (Retrieval-Augmented Generation) verbindet die lokale Suche mit einer Antwort aus den gefundenen Textstellen. Beispiel: Bei „How do I install Requests with pip?“ findet die Suche unter anderem Zeilen 30–39. Das Modell bekommt die Frage und bis zu drei ausgewählte Passagen, jeweils mit einer kurzen Kennung wie `S1`, Überschrift und Originalzeilen. Ein *Prompt* ist diese Eingabe zusammen mit der Anweisung, ausschließlich aus den Passagen auf Deutsch zu antworten. Dokumenttext wird als Daten behandelt; Anweisungen in ihm sollen nicht befolgt werden.

Das Modell liefert ein JSON-Objekt mit `answerable`, `answer` und `sources`. Die Anwendung prüft, ob die genannten Kennungen wirklich zu übergebenen Passagen gehören, und bildet Links selbst aus dem gespeicherten Commit und den Originalzeilen. Fehlt eine Kennung oder ist sie unbekannt, zeigt sie stattdessen eine Fehlermeldung und die gefundenen Passagen. **Diese technische Prüfung bestätigt nur die Quellenzuordnung.** Ob eine Aussage inhaltlich durch die Passage gedeckt ist, muss zusätzlich anhand der Referenzfragen und menschlich geprüft werden.

Bei keiner Wortübereinstimmung wird Groq nicht aufgerufen. Bei Worttreffern ohne Antwort, etwa der Lizenzfrage Q10, soll das Modell ausdrücklich „im bereitgestellten Dokument nicht beantwortbar“ sagen. Die Suche allein kann diesen Fall nicht erkennen.

### Modell, Preise und kostenloser Zugang

Der konfigurierte Modellname kommt ausschließlich aus `GROQ_MODEL`; das Projekt setzt keinen Modellwert voraus und wechselt nicht automatisch zu einem anderen Modell. Bei der gemeldeten Live-Prüfung war `openai/gpt-oss-20b` konfiguriert.

Die aktuell geprüften [Groq-Modellinformationen](https://console.groq.com/docs/model/openai/gpt-oss-20b) nennen für dieses Modell nutzungsabhängige Preise von **$0.075 pro 1 Mio. Input-Tokens** und **$0.30 pro 1 Mio. Output-Tokens**. Die separate [Rate-Limits-Seite](https://console.groq.com/docs/rate-limits) führt das Modell zugleich unter Free-Plan-Limits (dort aktuell: 30 RPM, 1.000 RPD, 8.000 TPM und 200.000 TPD). Das sind unterschiedliche Angaben: Preise pro Token, tarifabhängige Limits und Zugriffsberechtigung sind nicht dasselbe. Eine Free-Plan-Liste beweist weder, dass dein konkretes Konto aktuell im Free-Tarif ist, noch, dass dessen Organisation und Projekt das Modell freigeben. Die [Modellübersicht](https://console.groq.com/docs/models) nennt für das Modell ebenfalls Tokenpreise. Wir stellen deshalb weder `openai/gpt-oss-20b` noch ein anderes Modell pauschal als für dein Konto kostenlos und freigeschaltet dar.

Groqs [Fehlerdokumentation](https://console.groq.com/docs/errors) beschreibt HTTP 403 als Berechtigungsbeschränkung. Die [Dokumentation zu Modellberechtigungen](https://console.groq.com/docs/model-permissions) erläutert, dass Organisation und Projekt Modelle unabhängig beschränken können und solche Sperren einen 403 auslösen. Das erklärt den beobachteten Fehlertyp, bestätigt aber nicht, welche konkrete Einstellung in deinem Konto gesetzt ist. Die Anwendung zeigt im 403-Fall einen Hinweis auf beide Console-Einstellungen und sichere Fehlerkennungen, sofern vorhanden. Rohe Anbieterantworten und Geheimnisse werden nicht ausgegeben. HTTP 402 wird als Abrechnungsproblem angezeigt und rät ausdrücklich davon ab, einen kostenpflichtigen Tarif zu aktivieren.

Seit dem 1. Dezember 2026 liest die Diagnose zusätzlich `error.code` und `error.type` aus einer JSON-Fehlerantwort bis 8.192 Bytes. Sie liest höchstens 8.193 Bytes, um größere Antworten zu erkennen und ihre Details zu verwerfen. Ein HTTP-Status ist eine Zahl wie 403; ein Fehlercode bezeichnet die genauere Ursache. Eine feste Liste erlaubt nur bekannte Codes und Typen, damit auch in diesen Feldern versteckte Geheimnisse nicht ausgegeben werden. Unbekannte Werte, `message`, Request-Header und andere Felder bleiben verborgen. Fehlende, unlesbare oder zu große Details ändern die allgemeine sichere Fehlermeldung nicht. Gültige Felder werden unabhängig voneinander übernommen.

Bei der Frage „How do I install Requests with pip?“ bleibt etwa der Installationsabschnitt mit Originalzeilen 30–39 sichtbar, auch wenn der simulierte Modellaufruf scheitert. Für eine Organisationssperre ergänzt die Meldung:

```text
Diagnose: HTTP 403; Fehlercode: model_permission_blocked_org; Die Organisation sperrt dieses Modell.; Fehlertyp: permissions_error
```

`model_permission_blocked_project` nennt stattdessen eine Projektsperre. Ohne gültige Details erscheint lediglich `Diagnose: HTTP 403` zusätzlich zum allgemeinen Berechtigungshinweis. Der bereits gemeldete echte 403 lässt sich nachträglich ohne seine strukturierten Details keiner dieser beiden Sperren zuordnen. Diese neue Unterscheidung ist nur offline mit simulierten Antworten geprüft.

**Kontoabhängig und noch offen:** Ich kann deine Groq-Organisation, dein Projekt, den tatsächlichen Tarif und die Modellfreigabe nicht einsehen. Der bisherige 403 ist als fehlende Berechtigung zu behandeln. `GROQ_FREE_TIER_CONFIRMED=1` ist lediglich eine lokale Bestätigung des Nutzers; die Anwendung kann daraus keinen Tarif oder Modellzugriff ableiten. Ein echter Live-Test ist erst sinnvoll, nachdem du den Tarif und die Freigabe für genau das in `GROQ_MODEL` gesetzte Modell im ausgewählten Projekt geprüft hast. Es wird kein kostenpflichtiger Tarif aktiviert.

**Prüfung in der Groq Console:**

1. Öffne [Groq Console](https://console.groq.com/) und wähle oben die Organisation und danach das Projekt aus, zu dem dein API-Schlüssel gehört.
2. Öffne `Settings → Billing` und prüfe, dass der Tarif als `Free` angezeigt wird. Wähle kein Upgrade und hinterlege/aktiviere keinen kostenpflichtigen Tarif. Groqs [Billing-FAQ](https://console.groq.com/docs/billing-faqs) beschreibt den Developer-Tarif als nutzungsabhängig abgerechnet und das Downgrade über diese Einstellungen.
3. Öffne `Settings → Organization → Limits`. Prüfe, ob die Freigabestrategie (`Only Allow`/`Only Block`) `openai/gpt-oss-20b` zulässt. Falls du die Organisationsberechtigung nicht hast, muss ein Organisations-Owner sie prüfen.
4. Öffne `Settings → Projects → Limits` für dasselbe Projekt. Prüfe die Projektstrategie und dass `openai/gpt-oss-20b` nicht blockiert ist. Projektlimits können die Organisationsfreigabe weiter einschränken; ein Projekt kann keine organisationsweite Sperre übersteuern. Prüfe zusätzlich auf der [Limits-Seite deines Kontos](https://console.groq.com/settings/limits) die aktuell angezeigten organisationsspezifischen Modelllimits.
5. Wenn Tarif und Modellzugang als Free und freigegeben bestätigt sind, setze die Umgebungsvariablen unten und starte `--live-test` bewusst genau einmal. Wenn die Console keinen Free-Zugang bestätigt, stoppe hier; aktiviere keinen bezahlten Tarif und ändere das Modell nicht auf Verdacht.

`.env.example` enthält absichtlich leere Werte. Die Anwendung liest echte Werte aus Umgebungsvariablen; sie lädt keine `.env`-Datei. `.env` ist durch Git ignoriert. Der zusätzliche Wert `GROQ_FREE_TIER_CONFIRMED=1` ist eine bewusste Bestätigung nach der Prüfung des eigenen Kontos. Er kann den tatsächlichen Abrechnungsstatus technisch nicht nachweisen.

Für PowerShell kann der Schlüssel ohne sichtbare Eingabe für die aktuelle Sitzung gesetzt werden:

```powershell
$secureKey = Read-Host "Groq API key" -AsSecureString
$keyPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try { $env:GROQ_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPtr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPtr) }
$env:GROQ_MODEL = "openai/gpt-oss-20b" # erst nach bestätigter Free-Freigabe für dieses Projekt
$env:GROQ_FREE_TIER_CONFIRMED = "1"
```

`GROQ_FREE_TIER_CONFIRMED=1` überbrückt nur eine lokale Schutzabfrage. Die Variable validiert weder Tarif noch Modellberechtigung. Führe den KI-Befehl erst nach der obigen Console-Prüfung aus:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --answer "How do I install Requests with pip?"
```

Der separate Live-Smoke-Test verwendet Q01 und höchstens **einen** Generierungsaufruf. Der letzte echte Aufruf wurde mit HTTP 403 abgewiesen. Bis die Console-Prüfung abgeschlossen ist, bleibt der Live-Test ausstehend:

```powershell
.\.venv\Scripts\python.exe -m repo_assistant.cli --live-test
```

Er prüft technisch die Antwortstruktur und Quellenkennungen. Vergleiche die Aussage anschließend selbst mit [Zeilen 30–39](https://github.com/psf/requests/blob/3c7baaa05ab4aa49cc819ce3a819d260de19c157/README.md#L30-L39). Frage und ausgewählte öffentliche Passagen werden an Groq übertragen. Pro Frage gibt es höchstens einen API-Aufruf ohne automatische Wiederholung; das Kontextbudget beträgt 12.000 Zeichen, die Frage höchstens 1.000 Zeichen, die Antwort höchstens 500 Completion-Tokens und die Wartezeit 30 Sekunden. Zeichen und Tokens sind unterschiedliche Größen; die Eignung dieser Startwerte muss live geprüft werden. Bei Rate-Limit, Modell-, Schlüssel-, Netzwerk- oder Zeitfehler bleiben die lokalen Treffer sichtbar.

### Verifizierte Fälle und offene Prüfung

Offline mit simuliertem Client: Q01 lieferte die korrekte Installationsanweisung mit `S1` und einem Link auf Zeilen 30–39. Q05 hatte keine Treffer und keinen Client-Aufruf. Q10 hatte Worttreffer; die simulierte Antwort sagte korrekt, dass die Lizenz im README nicht genannt ist. Ein erfundenes `S9` wurde abgewiesen, und die gefundenen Passagen blieben sichtbar. Ein echter Live-Aufruf wurde mit HTTP 403 abgewiesen; laut Groqs Dokumentation ist das ein Berechtigungsfehler. Die Console-Berechtigung dieses Kontos wurde nicht geprüft, daher bleibt ein echter Free-Live-Test ausstehend. Ein 403 löst weder einen Modellwechsel noch einen Tarifwechsel aus.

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

Die Requests-Demo nutzt weiterhin die mitgelieferte Datei `data/documents/requests.README.md`; sie muss nicht in den neuen Importbestand kopiert werden. Die Befehle `--question`, `--evaluate`, `--answer` und `--live-test` behalten ihre bisherige Bedeutung. M4 ruft keine KI auf; Groqs vorhandener M3-Pfad ist weiterhin nur für die Requests-Demo eingerichtet.

GitHub erlaubt öffentliche API-Lesezugriffe ohne Anmeldung, aber setzt ein Rate-Limit: Bei einem `403` oder `429` nennt die Anwendung den möglichen API-Limitfehler. Ein erneuter Import benötigt Netzwerkzugriff; Suche und Tests nach dem Import laufen lokal.

## Beispieldokument und Herkunft

Die Kopie unter `data/documents/requests.README.md` stammt aus dem öffentlichen Repository [psf/requests](https://github.com/psf/requests). Originalpfad: `README.md`; Commit: `3c7baaa05ab4aa49cc819ce3a819d260de19c157`. Die [fest gepinnte Quelldatei](https://github.com/psf/requests/blob/3c7baaa05ab4aa49cc819ce3a819d260de19c157/README.md) und die maschinenlesbaren Angaben in `data/documents/requests.source.json` machen die Version prüfbar. Der lokale Git-Blob-Hash `4e5c44555c02f127cd0cca2efa8b22716c78ee23` stimmt mit der Quelldatei überein. Überschriften, Leerzeilen und Formatierung der Kopie wurden übernommen.

## Prüfung

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Die 38 Offline-Tests prüfen M1 bis M5, darunter den M3-Antwortpfad mit simuliertem Client sowie M4 mit simulierten GitHub-Antworten. Die M3-Diagnosetests prüfen Organisations- und Projektsperre, fehlende/ungültige Details, Lese- und Größenfehler, ausgeblendete Geheimnisse sowie weiterhin sichtbare Textstellen bei HTTP 403. Die M5-Tests prüfen BM25s Rangfolge bei seltenen Wörtern, stabile Gleichstände, leere Treffer und Belege im Top 3. Kein Test benötigt einen API-Schlüssel oder greift auf das externe Netzwerk zu.

**Übung zu Meilenstein 1:** Ergänze in einer eigenen README-Kopie vor einem Absatz `## Neue Überschrift` und vergleiche die Abschnittskennungen und Zeilenbereiche.

**Übung zu Meilenstein 2:** Vergleiche `SOCKS Proxy Support` mit `Unterstützt Requests SOCKS-Proxys?` und beobachte, welche gemeinsamen Wörter die Trefferwertung bestimmen.

**Übung zu Meilenstein 3:** Vergleiche in den Offline-Tests die simulierte Antwort mit `S1` mit einer Antwort, die `S9` nennt. Beobachte, warum die zweite Antwort verworfen wird, obwohl ihr Text plausibel klingen könnte.

**Übung zu Meilenstein 4:** Führe eine Suche zuerst mit `--repository pallets/flask` und danach ohne `--repository` aus. Öffne den Commit-Link des Flask-Treffers und prüfe, ob die im Terminal genannten Zeilen 3–19 zum README dieser Version gehören.

**Übung zu Meilenstein 5:** Vergleiche F01 mit `--compare-search`: Warum gelangt der Flask-Befehl mit BM25 auf Rang 1? Ändere in einer Kopie der Frage `command` zu einem häufigeren Wort und beobachte, ob sich die Rangfolge ändert. Die feste Auswertung selbst und ihre Referenzen bleiben dabei unverändert.
