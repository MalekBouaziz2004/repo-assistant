# Projektkontext für Codex

## Ziel und Nutzer

Malek ist Informatikstudent mit Erfahrung in C++, Java und Webentwicklung. Er nutzt KI im Alltag und möchte die Grundlagen von KI und generativer KI durch eigene Projekte verstehen. Codex unterstützt die Implementierung und erklärt die Entscheidungen verständlich auf Deutsch.

Repo Assistant verarbeitet das mitgelieferte Requests-README und ausdrücklich importierte öffentliche GitHub-READMEs. Die bestehende Wortsuche findet passende Abschnitte mit überprüfbaren Quellenlinks; M5 vergleicht sie offline mit BM25. M3 beantwortet Fragen zum Requests-Beispiel; M6 kann Antworten zu einem ausdrücklich ausgewählten lokalen Repository-Import mit derselben Suche und ausschließlich über Google Gemini erzeugen. Eine Anbieterauswahl ist nicht vorgesehen. Import, Chunking und Suche bleiben lokal.

Ein aktuelles Beispiel ist „How do I install Requests with pip?“: Die Suche findet den Installationsabschnitt und übergibt ihn mit einer Quellenkennung an die Generierung. Die Mehr-Repository-Suche ist in M4 implementiert.

## Verbindliche Rahmenbedingungen

- Das Projektbudget beträgt 0 Euro. Verwende kostenlose Software und nur nachweislich kostenlose API-Nutzung. Kostenpflichtige Infrastruktur, Guthabenkäufe und automatische Wechsel zu bezahlten Angeboten brauchen einen neuen ausdrücklichen Nutzerauftrag.
- Der Laptop eignet sich laut Nutzer nicht für ein lokales Sprachmodell. Die Textgenerierung erfolgt über eine gehostete API. Die Anwendung und die erste Dokumentsuche laufen auf dem Laptop.
- Google Gemini ist der einzige Anbieter der Antwortgenerierung. Verwende das offizielle Python-SDK `google-genai==3.6.1` und `GEMINI_API_KEY`/`GEMINI_MODEL` aus der Umgebung. Am 1. Dezember 2026 weisen Googles offizielle Preise für `gemini-3.5-flash-lite` kostenlose Eingabe- und Ausgabetokens im Free Tier aus. Der Nutzer meldete in AI Studio „Niveau sans frais“ und einen erfolgreichen einzelnen Q01-Live-Test am selben Tag. Dieser Einzelfall belegt keine allgemeine Antwortqualität oder dauerhaft kostenlose Verfügbarkeit. Es gibt keine zusätzliche Bestätigungsvariable, keine automatischen Wiederholungen, Fortsetzungen oder Modellwechsel.
- Modellname und API-Schlüssel kommen aus Umgebungsvariablen. Halte Schlüssel aus Git, Terminalausgaben, Testdaten und Fehlermeldungen heraus.
- Die erste Version arbeitet mit öffentlichen Projektdokumenten. Beim Generieren werden Frage und ausgewählte Textstellen an den API-Anbieter übertragen.
- Open Source und kostenlose API-Nutzung sind unterschiedliche Eigenschaften. Dokumentiere Anbieter und Modell separat und behaupte keine unbegrenzte oder dauerhaft garantierte Gratisnutzung.

## Stand und Einstieg

Stand am 1. Dezember 2026 sind M1 bis M8 implementiert. M7 ergänzt overlap/BM25-Auswahl und einen lokalen M6-Vergleich pro Repository; beide Verfahren ergaben 6/8 Recall@3. M8 bietet eine lokale Streamlit-Oberfläche, die dieselbe geprüfte Service-Schicht `imported.py` wie die M6-CLI nutzt. Streamlit ist optional, die UI bindet an `127.0.0.1`, und Antwortgenerierung erfolgt nur nach ausdrücklichem Klick. Alle 56 Offline-Tests bestanden, darunter sieben M8-Tests mit `AppTest` und simuliertem Gemini. Ein lokaler Health-Check antwortete `ok`; die visuelle Browserprüfung blieb offen, weil die Computer-Use-Umgebung nicht startete. Der frühere Groq-Pfad scheiterte beim Nutzer mit HTTP 403 und ist vollständig durch Gemini ersetzt. Ein manueller Gemini-Live-Test für Requests Q01 war erfolgreich; M8 wurde ohne echte Gemini- oder GitHub-Aufrufe geprüft. Die Einzelfälle belegen keine allgemeine Belegtreue oder dauerhaft kostenlose Verfügbarkeit.

Lies vor einer Implementierung [ARCHITECTURE.md](ARCHITECTURE.md) und [PLAN.md](PLAN.md). Ein Nutzerauftrag zur Planung allein beauftragt keine Implementierung. Für weitere Live-Prüfungen muss der Nutzer sie bewusst starten; verlange keinen Schlüssel im Chat und aktiviere keine Abrechnung. M6-/M8-Tests und Dokumentationsbeispiele dürfen keine echten Gemini- oder GitHub-Aufrufe auslösen.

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

Die Architektur beschreibt einen schrittweisen Zielaufbau. Lege Module erst an, wenn sie verwendet werden. Die Baseline-Suche zählt nachvollziehbare Wortübereinstimmungen (`overlap`); BM25 ist als alternative, gemessene Methode für M5/M7 vorhanden. `overlap` bleibt Standard. M7 misst die beiden Verfahren auch im selben Repository-Umfang wie M6. Embeddings und Vektorsuche werden erst anhand einer verbleibenden semantischen Schwäche untersucht.

Prüfe konkrete Fehlerfälle mit kleinen, aussagekräftigen Tests. Automatisierte Tests laufen ohne API-Schlüssel und ohne externe Netzwerkaufrufe; GitHub-Antworten sowie M6/M8-Modellantworten werden simuliert. Ein bewusst gestarteter CLI-Import darf öffentliche GitHub-Daten ohne Anmeldung abrufen. M3/M6/M8-Antwortpfade verwenden Gemini, und jede ausdrücklich gestartete Antwortaktion darf höchstens einen Generierungsaufruf senden. Ein API-Schlüssel beweist keinen Tarif; das Budget bleibt 0 Euro. Automatische SDK-Wiederholungen, Fortsetzungen und Funktionsaufrufe müssen deaktiviert bleiben. Streamlit bleibt optional, und die lokale UI darf nicht an öffentliche Netzwerkadressen gebunden werden.

## Fertigstellung eines Implementierungsauftrags

Der beauftragte Ablauf funktioniert über den dokumentierten Einstieg. Neue Funktionen haben passende Beispiele und aussagekräftige Prüfungen. Fehlermeldungen helfen beim nächsten Schritt. PLAN.md bildet den verifizierten Fortschritt ab, und README.md erklärt den jeweils vorhandenen Stand.
