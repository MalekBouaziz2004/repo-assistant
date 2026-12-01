# Projektkontext für Codex

## Ziel und Nutzer

Malek ist Informatikstudent mit Erfahrung in C++, Java und Webentwicklung. Er nutzt KI im Alltag und möchte die Grundlagen von KI und generativer KI durch eigene Projekte verstehen. Codex unterstützt die Implementierung und erklärt die Entscheidungen verständlich auf Deutsch.

Repo Assistant verarbeitet das mitgelieferte Requests-README und ausdrücklich importierte öffentliche GitHub-READMEs. Die bestehende Wortsuche findet passende Abschnitte mit überprüfbaren Quellenlinks; M5 vergleicht sie offline mit BM25. Für das Requests-Beispiel kann der vorhandene M3-Pfad über Groq eine Antwort erzeugen. M4- und M5-Suchen bleiben lokal und benötigen keine KI.

Ein aktuelles Beispiel ist „How do I install Requests with pip?“: Die Suche findet den Installationsabschnitt und übergibt ihn mit einer Quellenkennung an die Generierung. Die Mehr-Repository-Suche ist in M4 implementiert.

## Verbindliche Rahmenbedingungen

- Das Projektbudget beträgt 0 Euro. Verwende kostenlose Software und nur nachweislich kostenlose API-Nutzung. Kostenpflichtige Infrastruktur, Guthabenkäufe und automatische Wechsel zu bezahlten Angeboten brauchen einen neuen ausdrücklichen Nutzerauftrag.
- Der Laptop eignet sich laut Nutzer nicht für ein lokales Sprachmodell. Die Textgenerierung erfolgt über eine gehostete API. Die Anwendung und die erste Dokumentsuche laufen auf dem Laptop.
- Groq ist die erste API-Integration; `GROQ_MODEL` kommt aus der Umgebung und ist nicht automatisch auf ein bestimmtes Modell gesetzt. Groqs aktuelle öffentliche Seiten nennen Tokenpreise für `openai/gpt-oss-20b` und führen es separat in Free-Plan-Limits. Das bestätigt weder den Tarif noch die Modellberechtigung eines Kontos/Projekts. Ein Nutzer-Live-Aufruf wurde für dieses Modell mit HTTP 403 abgewiesen; vor einem weiteren Live-Aufruf muss der Nutzer den Free-Tarif und die Modellfreigabe in der Groq Console für genau das ausgewählte Projekt bestätigen. `GROQ_FREE_TIER_CONFIRMED=1` ist nur lokale Bestätigung.
- Modellname und API-Schlüssel kommen aus Umgebungsvariablen. Halte Schlüssel aus Git, Terminalausgaben, Testdaten und Fehlermeldungen heraus.
- Die erste Version arbeitet mit öffentlichen Projektdokumenten. Beim Generieren werden Frage und ausgewählte Textstellen an den API-Anbieter übertragen.
- Open Source und kostenlose API-Nutzung sind unterschiedliche Eigenschaften. Dokumentiere Anbieter und Modell separat und behaupte keine unbegrenzte oder dauerhaft garantierte Gratisnutzung.

## Stand und Einstieg

Stand am 1. Dezember 2026 sind M1 bis M5 implementiert. M4 importiert öffentliche READMEs über die unauthentifizierte GitHub-REST-API, pinnt Datei und Link auf einen Commit und durchsucht den lokalen Bestand. M5 vergleicht Wortsuche und BM25 auf denselben zwölf Chunks und Fragen; beide erreichen 6/8 = 75,0 % Recall@3. Nach der Erweiterung der sicheren Groq-Diagnose bestanden alle 38 Offline-Tests. Die Diagnose übernimmt aus begrenzten Fehlerantworten nur bekannte Codes und Typen aus einer festen Liste; Organisations- und Projektsperre werden unterschieden, falls der jeweilige Code vorhanden ist. Bei fehlenden Details bleibt die allgemeine Meldung, und die CLI zeigt weiterhin die Textstellen. Ein früherer echter Groq-Aufruf wurde mit HTTP 403 (Berechtigung) abgewiesen; es wurde kein erneuter Aufruf gestartet. Konto-Tarif und Projektfreigabe bleiben ungeprüft.

Lies vor einer Implementierung [ARCHITECTURE.md](ARCHITECTURE.md) und [PLAN.md](PLAN.md). Ein Nutzerauftrag zur Planung allein beauftragt keine Implementierung. Ein möglicher nächster Schritt ist eine Portfolio-Demo oder später eine kontrollierte Bewertung echter KI-Antworten. M3-Live-Prüfung bleibt ausstehend, bis das Konto und die Berechtigung für ein Modell im Free-Tarif in der Console geprüft wurden.

Prüfe bei späteren Arbeiten zuerst den tatsächlichen Code und den Plan. Vermerke abgeschlossene Meilensteine und überprüfbare Ergebnisse in PLAN.md. Trenne dabei bestehende Funktionen und geplante Erweiterungen deutlich.

## Zusammenarbeit und Lernen

- Erkläre vor einer Änderung knapp, welches Problem sie löst und welche Dateien betroffen sind.
- Implementiere den beauftragten Umfang vollständig in nachvollziehbaren Schritten. Bei einem Auftrag für mehrere Meilensteine arbeite diese der Reihe nach ab.
- Erkläre neue Begriffe beim ersten Auftreten mit einem Beispiel aus dieser Anwendung.
- Zeige nach der Änderung den Datenfluss an einer konkreten Frage und nenne den passenden Ausführungsbefehl.
- Fasse die Verifikation und ihre Ergebnisse zusammen. Kennzeichne live nicht geprüfte API-Aufrufe.
- Gib pro Meilenstein eine kleine Übung, etwa einen Suchbegriff zu verändern und die Treffer zu vergleichen. Eine Verständnisfrage ist eine Lernhilfe und keine zusätzliche Freigabe.
- Halte Code und Bezeichner auf Englisch. Erklärungen, Lernnotizen und die erste Benutzeroberfläche sind auf Deutsch.

## Implementierungsstil

Verwende übersichtliche Python-Module und kleine Funktionen. Beginne mit Standardbibliothek und einer Terminaloberfläche. Füge Abhängigkeiten hinzu, wenn der aktuelle Meilenstein sie benötigt.

Die Architektur beschreibt einen schrittweisen Zielaufbau. Lege Module erst an, wenn sie verwendet werden. Die Baseline-Suche zählt nachvollziehbare Wortübereinstimmungen; BM25 ist als gemessene Vergleichsmethode vorhanden. Embeddings und Vektorsuche werden erst anhand einer verbleibenden semantischen Schwäche untersucht.

Prüfe konkrete Fehlerfälle mit kleinen, aussagekräftigen Tests. Automatisierte Tests laufen ohne API-Schlüssel und ohne externe Netzwerkaufrufe; GitHub-Antworten werden simuliert. Ein bewusst gestarteter CLI-Import darf öffentliche GitHub-Daten ohne Anmeldung abrufen. Der separate M3-Live-Test benötigt in der Groq Console bestätigten Free-Tarif und Modellzugang; eine Umgebungsvariable kann diese Prüfung nicht ersetzen.

## Fertigstellung eines Implementierungsauftrags

Der beauftragte Ablauf funktioniert über den dokumentierten Einstieg. Neue Funktionen haben passende Beispiele und aussagekräftige Prüfungen. Fehlermeldungen helfen beim nächsten Schritt. PLAN.md bildet den verifizierten Fortschritt ab, und README.md erklärt den jeweils vorhandenen Stand.
