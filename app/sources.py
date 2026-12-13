"""Version und Neuigkeiten. Jede Version bekommt eine neue Nummer und einen Eintrag oben in NEUIGKEITEN."""

VERSION = "0.2.0"

# (Version, Datum, Text): die Oberfläche zeigt die Einträge seit dem letzten Besuch unter „Was ist neu?“
NEUIGKEITEN = [
    ("0.2.0", "2026-12-02", "Anmeldung mit Passwort: beim ersten Aufruf festlegen, unter Einstellungen ändern oder alle "
                            "Geräte abmelden. Sachlichere Kopfleiste; hinter einem Reverse-Proxy zählt für die Sperre die echte Adresse "
                            "(TRUSTED_PROXY)."),
    ("0.1.0", "2026-12-02", "Erste Fassung: Vorhaben mit Links und Preisen, Eingang, Einlesen aus Listen, Tabellen, "
                            "Lesezeichen und Webseiten, Sicherung."),
]
