# Entwicklungs- und Lernplan

## Ziel

Eine Person stellt eine Frage über ein Softwareprojekt und erhält eine Antwort mit einer passenden Dokumentationsquelle. Malek kann erklären, wie das Dokument eingelesen, durchsucht und als Kontext für ein Sprachmodell verwendet wurde.

Die Umsetzung beginnt mit einem README im Terminal und wächst anhand gemessener Ergebnisse. Die Reihenfolge ist eine Lernempfehlung und kann durch einen Nutzerauftrag angepasst werden.

## Fortschritt

- [x] Projektkontext und Architektur dokumentiert
- [x] Meilenstein 1 — README einlesen und Abschnitte anzeigen
- [x] Meilenstein 2 — Suche und Referenzfragen
- [x] Meilenstein 3 — KI-Antwort mit Quellen (offline implementiert; Live-Prüfung offen)
- [x] Meilenstein 4 — Mehrere öffentliche GitHub-Projekte
- [x] Meilenstein 5 — Suchqualität vergleichen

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

## Meilenstein 3 — Antworten mit einer gehosteten KI-API

**Lernziel** ist RAG, das Zusammenspiel aus gefundenen Textstellen und einer daraus erzeugten Antwort.

**Umsetzung**

1. Prüfe öffentliche Modellpreise und Free-Tarif-Limits getrennt. Öffentliche Anbieterangaben können nicht den Tarif oder die Modellberechtigung eines konkreten Nutzerprojekts nachweisen.
2. Ergänze eine Beispielkonfiguration mit leeren Werten für GROQ_API_KEY und GROQ_MODEL. Prüfe, dass die echte .env-Datei ignoriert wird.
3. Ergänze einen kleinen Groq-Client. Begrenze Kontextlänge, Antwortlänge und Wartezeit. Deaktiviere automatische SDK-Wiederholungen für diese erste Version.
4. Übergebe nur Frage und ausgewählte Abschnitte mit stabilen Quellenkennungen. Fordere eine deutschsprachige Antwort mit Belegen und eine klare Aussage bei fehlenden Informationen an.
5. Prüfe, dass angeführte Quellenkennungen im übergebenen Kontext vorkommen. Erzeuge Links aus den gespeicherten Quelldaten. Ungültige Quellen führen zu einer Meldung und den tatsächlich gefundenen Passagen.
6. Bei leerer Trefferliste entfällt der Modellaufruf. Bei Rate-Limit, fehlendem Modell, fehlendem Schlüssel, Netzwerkfehler oder Timeout gibt es eine verständliche Meldung. Die Suchtreffer bleiben verfügbar.
7. Führe einen bewusst gestarteten Live-Test aus, sobald ein kostenloser API-Zugang vorhanden ist. Prüfe die zehn Referenzfragen zusätzlich auf korrekte Aussagen, passende Belege und angemessene Antworten bei fehlender Information.

**Fertig**, wenn eine dokumentierte Frage eine belegte Antwort liefert und Fehlerfälle offline mit einem simulierten Client geprüft sind. Ist kein Zugang vorhanden, dokumentiere die Live-Prüfung als ausstehend.

**Übung** — Vergleiche eine Antwort mit vollständigem und eine mit unpassendem Kontext.

**Verifizierter Stand nach M3 am 24. November 2026:** Der eigene Terminalbefehl `--answer` verwendet die unveränderte Wortsuche und bis zu drei Treffer. Er sendet nur Frage, ausgewählte öffentliche Passagen mit `S1` bis `S3` und Arbeitsanweisungen an Groq. Vor dem Aufruf werden die lokale README-Version und Herkunft geprüft. Ein Prompt ist auf 12.000 Zeichen Kontext und 1.000 Zeichen Frage begrenzt; die Anfrage auf 500 Completion-Tokens und 30 Sekunden. Die Implementierung verwendet `urllib` aus der Standardbibliothek und führt keine automatischen Wiederholungen aus. Bei null Treffern gibt es keinen Anbieteraufruf. Bei Modell-, Schlüssel-, Tarif-, Rate-Limit-, Netzwerk- oder Zeitfehlern bleiben die Suchpassagen sichtbar. Die Antwort kommt als JSON mit `answerable`, `answer` und `sources`; Quellenkennungen werden gegen den tatsächlich übertragenen Kontext geprüft und Links aus `requests.source.json` gebildet. Diese Prüfung kontrolliert nur die Zuordnung, nicht die inhaltliche Belegtreue.

**Modell- und Tarifprüfung (30. November 2026):** Anbieter Groq; damals dokumentierter Modellwert `openai/gpt-oss-20b` aus Umgebungsvariable. Die aktuell geprüfte [Groq-Modellseite](https://console.groq.com/docs/model/openai/gpt-oss-20b) zeigt Preise von $0.075/1M Input-Tokens und $0.30/1M Output-Tokens. Die [Rate-Limits-Seite](https://console.groq.com/docs/rate-limits) führt das Modell separat in der Free-Plan-Tabelle mit 30 RPM, 1.000 RPD, 8.000 TPM und 200.000 TPD. Das sind veröffentlichte Preisinformationen bzw. tarifabhängige Limits, keine Aussage darüber, ob das Konto und Projekt des Nutzers aktuell kostenlos berechtigt sind. [OpenAI nennt Apache 2.0 für die offenen Modellgewichte](https://openai.com/open-models/); die Modelllizenz bestimmt nicht den Groq-API-Tarif. Modellname und Schlüssel kommen ausschließlich aus Umgebungsvariablen; `.env.example` enthält leere Werte, `.env` ist durch Git ignoriert. `GROQ_FREE_TIER_CONFIRMED=1` ist nur lokale Nutzerbestätigung und kein Beweis.

**Offline-Verifikation:** Q01 wurde mit simuliertem Client korrekt als Installationsbefehl und gültigem `S1`-Link auf Zeilen 30–39 ausgegeben. Q05 („Verbindungen wiederverwenden“) hatte keinen Worttreffer und keinen Client-Aufruf. Q10 (Lizenz) hatte Worttreffer; die simulierte Antwort enthielt eine klare Nichtbeantwortbarkeit. Unbekannte oder fehlende Quellenkennungen sowie API-Fehler wurden offline geprüft; die echten Treffer bleiben bei Fehlern verfügbar. Alle 23 Offline-Tests bestanden. Die M1- und M2-Befehle samt Recall@3 = 7/8 bleiben erhalten. `git check-ignore .env` bestätigte, dass die lokale Schlüsseldatei ignoriert wird; `.env.example` enthält nur leere Werte.

**Live-Prüfung:** Ein späterer Nutzer-Live-Aufruf mit `openai/gpt-oss-20b` wurde mit HTTP 403 abgewiesen. Groq dokumentiert 403 als Berechtigungsbeschränkung; Modellberechtigungen können auf Organisations- und Projektebene eine Anfrage sperren ([Fehlercodes](https://console.groq.com/docs/errors), [Modellberechtigungen](https://console.groq.com/docs/model-permissions)). Der tatsächliche Kontotarif und die Einstellungen des ausgewählten Nutzerprojekts sind für diese Anwendung nicht sichtbar. Kein weiterer Live-Aufruf wurde ausgeführt. Bis die Console-Prüfung für dasselbe Modell und Projekt bestätigt ist, ist der Free-Live-Test ausstehend. Prüfschritte sind in README.md dokumentiert. Eine bezahlte Tarifaktivierung oder ein Modellwechsel sind nicht erfolgt.

**Nachtrag am 30. November 2026:** Die 403-Meldung benennt nun fehlende Berechtigung, Console-Orte und die Grenzen von `GROQ_FREE_TIER_CONFIRMED=1`; sie gibt keine rohe Anbieterantwort aus. Der 402-Hinweis rät davon ab, einen bezahlten Tarif zu aktivieren. Der vollständige Offline-Testlauf nach diesen Änderungen bestand mit **34/34 Tests**. Es gab dabei keinen Netzwerk- oder Groq-Aufruf.

**Diagnose am 1. Dezember 2026:** Der HTTP-Fehlerpfad liest nun eine begrenzte strukturierte Fehlerantwort und zeigt ausschließlich den numerischen HTTP-Status sowie bekannte `error.code`-/`error.type`-Kennungen aus einer festen Liste. Die Codes `model_permission_blocked_org` und `model_permission_blocked_project` unterscheiden Organisations- und Projektsperren. Fehlende, unbekannte, falsch typisierte, unlesbare oder übergroße Details führen weiterhin zur allgemeinen sicheren Meldung; API-Schlüssel, Header und rohe Fehlertexte werden nicht ausgegeben. Vier neue Offline-Tests prüfen die Sperrebenen, Rückfallfälle, unabhängige Feldprüfung und die Terminalausgabe mit erhaltenen Textstellen. Ein erneuter echter Groq-Aufruf oder eine Kontoänderung erfolgte nicht. Die konkrete Ursache des früheren 403 und der kostenlose Projektzugang bleiben offen.

**Verifikation dieser Diagnose:** `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` bestand mit **38/38 Tests**, einschließlich aller bisherigen M1–M5-Tests. `git diff --check` meldete keine Formatierungsfehler. Die Diagnosetests simulieren HTTP-Transport und Fehlerantworten vollständig offline.

## Meilenstein 4 — Mehrere öffentliche GitHub-Projekte

**Lernziel** ist die nachvollziehbare Zuordnung von Wissen zu Repository, Datei und Version.

**Umsetzung** — Importiere ausdrücklich ausgewählte öffentliche GitHub-READMEs. Ermittle Standardbranch und Commit, speichere Dokumente samt Herkunft lokal und ermögliche eine Suche je Repository oder über alle importierten Dokumente. Ein erneuter Import aktualisiert den Bestand ohne Duplikate. Abruffehler erhalten die letzte vollständige Version.

**Fertig**, wenn mindestens zwei Projekte unterscheidbare Quellen liefern und ein Dokumentwechsel über Commit und erneuten Import nachvollziehbar ist.

**Übung** — Stelle dieselbe Frage einmal für ein einzelnes Repository und einmal für den gesamten Bestand.

**Verifizierter Stand nach M4 am 30. November 2026:** `--import-repo owner/name` nutzt die unauthentifizierte öffentliche GitHub-REST-API. Ohne Pfad wird das bevorzugte README über `/readme?ref=<commit>` ermittelt; mit `--readme-path` wird die angegebene Datei über `/contents/<path>?ref=<commit>` geladen. Beide Wege ermitteln vorher den Commit des Standardbranchs und pinnen den Inhalt auf seine vollständige SHA. Importierte Dateien werden nach geprüftem Git-Blob-Hash unter `data/imports/objects/` gespeichert. Ein atomisch ersetztes `manifest.json` hält einen aktiven Eintrag pro Repository. Bei Abruf- und Schreibfehlern bleibt die letzte vollständige Manifestversion verwendbar; ein gescheitertes Update mit erkanntem neuem Remote-Commit markiert den lokalen Stand als veraltet. Die Offline-Suche meldet ausdrücklich, dass sie den aktuellen Remote-Stand nicht erneut geprüft hat.

**Live-Verifikation am 30. November 2026:** Ohne Anmeldung wurden `pallets/flask` (Commit `49943b5a94413a530761350f04e896f76e8d620e`, Blob `64f56cac4f9d60020a39b9c2f803b1846796cf6d`) und `encode/httpx` (Commit `e347fb5e93b91f7cf63a575f595f33db8d90fe20`, Blob `2ccecd578c3dfdd4fa1f7fc493309cfc944f7cb3`) importiert. `--search-imports "Flask application" --repository pallets/flask` fand den Flask-Abschnitt in README-Zeilen 3–19 mit Link zum richtigen Commit. Eine Suche über alle importierten Projekte funktionierte; `--search-imports "missing lunar database"` meldete keine Treffer. Die mitgelieferte Requests-Demo über `--question` funktionierte weiterhin und `--evaluate` ergab erneut Recall@3 = 7/8 = 87,5 %.

**Offline-Verifikation:** Alle 31 Tests bestanden. Die acht M4-Tests verwenden simulierte API-Antworten und prüfen README-Autofund, alternative Pfade, mehrere Repositories, Update ohne Duplikat, Aufbewahrung der alten Version nach Schreib- oder Netzwerkfehler, falsche Repository-Namen, fehlende README-Dateien sowie Commit- und Zeilenlinks. Kein Test greift auf das Netzwerk zu. Der M3-Groq-Pfad wird weiterhin nur mit simuliertem Client geprüft; ein Live-Aufruf und die inhaltliche Bewertung echter KI-Antworten bleiben ausstehend.

## Meilenstein 5 — Suchqualität vergleichen

**Lernziel** ist zu verstehen, wie eine andere Rangfunktion die Treffer ändert, wie Recall@3 gemessen wird und warum Treffer keine ausreichenden Belege garantieren.

**Umsetzung** — Die bisherige Wortsuche bleibt als Baseline erhalten. `search_bm25` ist eine kleine Standardbibliotheks-Implementierung von Okapi BM25. Der Befehl `--compare-search` lädt die bereits lokal importierten, auf Commit und Blob geprüften Flask- und HTTPX-READMEs, erstellt genau eine Chunk-Liste und wertet beide Methoden auf den gleichen zwölf Fragen aus. Unbeantwortbare Fälle werden aus Recall@3 ausgeschlossen und separat nach vorhandenen Treffern gezählt. Die Fragen und erwarteten Zeilen stehen in `data/evaluation/m5_questions.json`.

**Fertig**, wenn beide Verfahren mit denselben Dokumenten, Chunks und Fragen wiederholbar ausgewertet werden und passende Belegzeilen verifiziert sind. Eine Verbesserung wird nur behauptet, wenn die Kennzahl sie zeigt.

**Verifizierter Stand nach M5 am 30. November 2026:** Die zwei geprüften Dokumente sind `pallets/flask` Commit `49943b5a94413a530761350f04e896f76e8d620e` / Blob `64f56cac4f9d60020a39b9c2f803b1846796cf6d` und `encode/httpx` Commit `e347fb5e93b91f7cf63a575f595f33db8d90fe20` / Blob `2ccecd578c3dfdd4fa1f7fc493309cfc944f7cb3`. Der Fragenbestand umfasst 12 Fälle (8 beantwortbare, 4 unbeantwortbare; 6 deutsche, 6 englische), mit Referenzstellen aus beiden READMEs. Chunk-Größe: maximal 1.200 Zeichen; erzeugt wurden 12 Chunks. BM25-Parameter: `k1=1.5`, `b=0.75`; beide Verfahren geben Top 3 aus.

**Ergebnis:** Wortsuche **6/8 = 75,0 % Recall@3**; BM25 **6/8 = 75,0 %**. Bei beiden haben 3/4 unbeantwortbaren Fragen trotzdem Treffer. BM25 bringt F01 zum erwarteten Flask-Befehl auf Rang 1, während die Wortsuche diese Passage nicht unter Top 3 hat. Bei H02 findet die Wortsuche den Python-Mindestversionsbeleg auf Rang 3, BM25 nicht unter Top 3. Bei F04 („Wer entwickelt und unterstützt Flask?“) helfen beide nicht, da deutsche Frage und englischer Beleg unterschiedliche Wörter nutzen. Daher zeigt dieser kleine Testdatensatz keine allgemeine Verbesserung durch BM25, sondern eine Verschiebung einzelner Ränge.

Die Auswertung liest nur lokale Importdateien und stellt keine GitHub-, Groq- oder Embedding-Anfrage. Sie bricht ab, wenn lokale Commit- oder Blob-Metadaten von den geprüften Referenzen abweichen. Alle 34 Offline-Tests bestanden, einschließlich BM25-Rangfolge für seltene Wörter, deterministischer Gleichstände, leerer Treffer, Belegprüfung im Top 3 und separater Zählung unbeantwortbarer Treffer.

**Grenzen und nächste Option:** Zwölf Fragen zu zwei README-Dateien sind keine repräsentative Qualitätsmessung großer Repositories. BM25 gleicht Wort-Häufigkeit und Abschnittslänge aus, übersetzt aber keine Begriffe und erkennt keine Synonyme. Embeddings bleiben eine spätere Option, falls neue vorher festgelegte semantische Testfragen zeigen, dass BM25 diese Lücke nicht schließt. Vor einer solchen Änderung sind Ressourcenbedarf und Kosten erneut zu prüfen.

**Übung** — Vergleiche F01 mit `--compare-search`. Ändere `command` in einer Kopie der Frage zu einem häufigeren Wort und beobachte die Rangänderung, ohne die festgelegte Evaluation zu verändern.

Eine Portfolio-Demo und eine Bewertung echter KI-Antworten bleiben mögliche spätere Arbeiten, sind nicht Teil dieses Suchvergleichs.

## Mögliche spätere Erweiterungen

Eine Weboberfläche, PDF-Verarbeitung, Quellcodefragen und weitere Anbieter können nach der ersten Demo bewertet werden. Sie erweitern den hier beschriebenen Funktionsumfang und sind eigenständige spätere Aufgaben.
