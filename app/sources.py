"""Version und Neuigkeiten. Jede Version bekommt eine neue Nummer und einen Eintrag oben in NEUIGKEITEN."""

VERSION = "0.9.4"

# (Version, Datum, Text): die Oberfläche zeigt die Einträge seit dem letzten Besuch unter „Was ist neu?“
NEUIGKEITEN = [
    ("0.9.4", "2026-12-29", "Die Karte „Benachrichtigungen“ steht in den Einstellungen jetzt in allen Tools an derselben Stelle, hinter „Sicherung“."),
    ("0.9.3", "2026-12-29", "Die Karte „Benachrichtigungen“ ist jetzt in allen Tools gleich aufgebaut: Adresse, Kanal und Token stehen am PC in einer Reihe, "
                            "Überschriften und Haken sind überall gleich groß. „Was gemeldet wird“ trennt Preise und Störungen."),
    ("0.9.2", "2026-12-29", "Kästchen in den Einstellungen schalten nur noch um, wenn du das Kästchen oder seinen Text anklickst, nicht mehr bei einem Klick "
                            "auf die leere Fläche daneben. Ebenso lösen Knöpfe in Formularen nicht mehr aus, wenn du knapp darüber klickst."),
    ("0.9.1", "2026-12-29", "Adresse und Token von ntfy liegen jetzt bei der gemeinsamen Geräteliste, damit auch die anderen Tools sie benutzen können. "
                            "Kanal und Auswahl der Nachrichten bleiben je Tool. Wer für die Kaufzentrale einen eigenen Zugang will, setzt unter "
                            "Einstellungen, Benachrichtigungen den Haken dafür."),
    ("0.9.0", "2026-12-29", "Kein Passwort mehr nötig: Freigeschaltete Geräte gehören dir, alle anderen sind Gäste. Weitere Geräte schaltest du unter "
                            "Einstellungen, Anmeldung per QR-Code oder Code frei. Das allererste Gerät braucht den Startcode aus dem Protokoll des Containers, "
                            "oder du bestätigst es in einem anderen Tool. Ein vorhandenes Passwort gilt weiter und lässt sich dort entfernen."),
    ("0.8.2", "2026-12-29", "Portainer zeigt den Container jetzt auch dann als „unhealthy“, wenn Preisabruf, Sicherung oder Benachrichtigungen im "
                            "Hintergrund abgestürzt sind. Ein Fehler bei den Konten der Gäste hält die tägliche Sicherung nicht mehr auf."),
    ("0.8.1", "2026-12-29", "Der Port ist jetzt 8791 statt 8790, im Container und auf dem Server. In einem vorhandenen Stack „8791:8791“ eintragen."),
    ("0.8.0", "2026-12-29", "Gemeinsame Geräteliste mit Pokédex, eShopKompass und VR-Navigator: Was dort freigeschaltet ist, braucht hier kein "
                            "Passwort mehr. Dafür das Volume „geraete“ im Stack einhängen; verwalten und abschalten unter Einstellungen, "
                            "Anmeldung. Das Passwort gilt weiter."),
    ("0.7.3", "2026-12-28", "Benachrichtigung „Preissturz“ für Vorhaben ohne Zielpreis: mindestens 15 % und 5 € unter dem üblichen Preis der "
                            "letzten 30 Tage und zugleich der tiefste seit 90 Tagen."),
    ("0.7.2", "2026-12-28", "Benachrichtigungen mit sinnvollen Schwellen: Ein erreichter Zielpreis meldet sich erst wieder, wenn der Preis um weitere "
                            "5 % fällt oder mehr als 3 % über dem Ziel lag. Wochenübersicht samstags, nur wenn etwas dazugekommen ist. Neu "
                            "sind Meldungen, wenn der Preisabruf steht oder ein Shop keine Preise mehr liefert; je Art ein Haken."),
    ("0.7.1", "2026-12-28", "Benachrichtigungen: je Art ein Haken, jetzt auch für erreichte Zielpreise. Bisherige Einstellungen bleiben."),
    ("0.7.0", "2026-12-28", "Benachrichtigungen aufs Handy über einen eigenen ntfy-Server: erreichte Zielpreise, Wochenübersicht und Störungen, "
                            "nachts still. Einzurichten unter Einstellungen, anfangs aus. Datum und Uhrzeit im Container folgen jetzt der "
                            "deutschen Zeit."),
    ("0.6.0", "2026-12-28", "Gast-Modus: Wer die Seite ohne dein Passwort öffnet, sieht nichts von dir und kann ein eigenes Konto mit eigenen "
                            "Vorhaben und Einstellungen führen; weitere Geräte kommen per Code oder QR-Code dazu. Abschalten und verwalten "
                            "unter Einstellungen. Neu sind dort auch die Statuskarte und die feste Reihenfolge. Filter lassen sich "
                            "zuklappen, aktive Filter einzeln entfernen. Farben und Neuigkeiten stehen in der Kopfzeile. Die Liste lädt nur "
                            "noch, wenn sich etwas geändert hat."),
    ("0.5.3", "2026-12-28", "Idealo: wie bei Geizhals zählt jetzt das günstigste Angebot inklusive Versand, mit Name des Händlers. "
                            "Sammelseiten mit mehreren Farben oder Größen ergeben höchstens einen Vorschlag."),
    ("0.5.2", "2026-12-28", "Geizhals: aus der Angebotsliste zählt jetzt das günstigste Angebot mit Versand, mit Name des Händlers; alle "
                            "Angebote stehen beim Link. Versandregel je Shop (Pauschale, frei ab), wenn eine Seite den Versand nicht "
                            "nennt. Verbindungstest für mehrere Adressen, Trefferquote je Shop und ein Protokoll zum Kopieren. "
                            "Suche nach EAN per Klick."),
    ("0.5.1", "2026-12-28", "Alternativen: mehrere Produkte je Vorhaben mit eigenen Links und Preisen, das Vorhaben zählt einmal. "
                            "Mehrere Käufe je Vorhaben mit Menge, Betrag und Cashback; die Liste zeigt, was noch fehlt. Bisherige "
                            "Käufe sind übernommen."),
    ("0.5.0", "2026-12-28", "Preiswecker: erreicht ein Preis dein Ziel, steht es oben in der Liste und unter „Zu prüfen“, bis du "
                            "es abhakst. Verlaufslinie, Preis bei Aufnahme und Tief der letzten 90 Tage. Kaufmonat und "
                            "Schätzpreis am Vorhaben; die Liste lässt sich nach Kaufmonat gruppieren. Beim Tief zählen Preise "
                            "ohne bekannten Versand nur noch, wenn es keine anderen gibt."),
    ("0.4.0", "2026-12-28", "Rückgängig nach Änderungen und Löschen, Preise bearbeiten, Zustand am Preis (Gebrauchtes wird nie "
                            "golden), Tags, Filter „Ziel erreicht“ und Herkunft. Aus dem Eingang wird „Zu prüfen“: dazu kommen "
                            "fällige Wiedervorlagen, Vorschläge und lange nicht Angesehenes. Sicherungen lassen sich in den "
                            "Einstellungen wiederherstellen."),
    ("0.3.0", "2026-12-14", "Automatischer Preisabruf: Links offener Vorhaben werden etwa täglich abgerufen. Eindeutige "
                            "Preise kommen von selbst (⟳), unklare als Vorschlag. Shops, die ablehnen, ruhen 24 Stunden. "
                            "Unter Einstellungen: Zustand je Shop und Verbindungstest. „Nicht lieferbar“ zählt nicht als "
                            "bester Preis; EAN am Vorhaben."),
    ("0.2.0", "2026-12-02", "Anmeldung mit Passwort: beim ersten Aufruf festlegen, unter Einstellungen ändern oder alle "
                            "Geräte abmelden. Sachlichere Kopfleiste; hinter einem Reverse-Proxy zählt für die Sperre die echte Adresse "
                            "(TRUSTED_PROXY)."),
    ("0.1.0", "2026-12-02", "Erste Fassung: Vorhaben mit Links und Preisen, Eingang, Einlesen aus Listen, Tabellen, "
                            "Lesezeichen und Webseiten, Sicherung."),
]
