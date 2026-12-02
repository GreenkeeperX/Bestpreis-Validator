# Roadmap

Nur Geplantes, Offenes und Entscheidungen. Was sich je Version geändert hat, steht in `NEUIGKEITEN` (`app/sources.py`),
in Commits und Pull Requests.

## Entscheidungen

- **02.12.2026: Neubau statt Weiterbau.** Die erste Fassung (Preisprüfung mit Mehrquellen-Import, Konten, Passwörtern,
  Unix-Socket, eigener Prüfpipeline) war für den Kern zu groß. Kern: Kaufvorhaben und Preisvergleiche an einem Ort,
  Tabelle als Hauptansicht, Import aus den bisherigen Listen, Preise mit Shop und Datum als Beleg. Die alte Fassung
  bleibt in der Git-Geschichte.
- **Kein Abruf von Shops durch den Server.** Shops sperren automatische Abrufe, Preise auf fremden Seiten ändern sich
  ständig und ein Server im Heimnetz soll nicht ins Netz greifen. Stattdessen liest das Lesezeichen „Seite lesen“
  im eigenen Browser, was man ohnehin gerade ansieht.
- **Keine Anmeldung.** Ein Nutzer, Heimnetz, Schutz über Host-Prüfung und Origin wie in den Schwesterprojekten. Wer
  von außen zugreifen will, setzt einen Reverse-Proxy mit Anmeldung davor.
- **Beträge in Cent, unbekannt ist nie 0.** Fehlender Versand bleibt unbekannt (≈) und zählt nicht als belegter
  bester Preis.

## Geplant

- Preisverlauf als kleine Linie je Vorhaben (Daten sind schon da).
- Hinweis, wenn ein Preis das Ziel erreicht (zunächst nur in der Oberfläche, kein Versand nach außen).
- Wiederherstellen einer Sicherung aus der Oberfläche statt von Hand.
- Varianten (Farbe, Größe) eines Vorhabens, wenn sich zeigt, dass das gebraucht wird.

## Offen

- Leser für Amazon-Wunschlisten, Geizhals und Idealo sind gegen nachgebaute Seiten geprüft, nicht gegen die echten
  Seiten. Erste Rückmeldung aus dem Betrieb abwarten.
- Name des Repositories: Das Tool heißt jetzt Kaufzentrale, das Repository noch Bestpreis-Validator.
