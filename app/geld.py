"""Geldbeträge immer als ganze Cent. Unbekannt ist None, nie 0."""
import re

_DE = re.compile(r"^(\d{1,3}(?:[.\s  ']\d{3})+|\d+)(?:,(\d{1,2}|-{1,2}))?$")
_EN = re.compile(r"^(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?$")


def cents(text):
    """'1.234,56 €', '1234.56', '12,-', '19,9', 1299 -> Cent. Leer -> None. Unklar -> ValueError.

    Ein Punkt mit genau drei Ziffern danach ist ein Tausenderpunkt („1.299“ = 1299 €), ein Komma mit drei
    Ziffern („1,299“) ist mehrdeutig und wird abgelehnt."""
    if text is None:
        return None
    if isinstance(text, bool):
        raise ValueError("Kein Betrag")
    if isinstance(text, (int, float)):            # Zahl aus einer Tabelle: Euro
        if text != text or text < 0 or text > 100_000_000:
            raise ValueError(f"Kein gültiger Betrag: {text}")
        return round(text * 100)
    s = re.sub(r"(?i)\s*(€|eur|euro)\s*", "", str(text)).strip()
    if not s:
        return None
    if re.fullmatch(r"\d+,\d{3}", s):
        raise ValueError(f"Mehrdeutiger Betrag: {text}")
    m = _DE.match(s)
    if m and not re.fullmatch(r"\d{1,3}\.\d{1,2}", s):
        euros, frac = m.group(1), m.group(2) or ""
    else:
        m = _EN.match(s)
        if not m:
            raise ValueError(f"Kein gültiger Betrag: {text}")
        euros, frac = m.group(1), m.group(2) or ""
    value = int(re.sub(r"\D", "", euros)) * 100
    if frac and not frac.startswith("-"):
        value += int(frac.ljust(2, "0"))
    if value > 100_000_000_00:
        raise ValueError(f"Betrag zu groß: {text}")
    return value


def wert(v):
    """Betrag aus der Oberfläche: ganze Zahl = Cent, Text = Eingabe wie „12,99“, leer = unbekannt."""
    if v is None or v == "":
        return None
    if isinstance(v, int) and not isinstance(v, bool):
        if v < 0:
            raise ValueError("Betrag darf nicht negativ sein")
        return v
    if isinstance(v, str):
        return cents(v)
    raise ValueError("Betrag als Text oder ganze Cent")


def text(value, empty="–"):
    if value is None:
        return empty
    euros, rest = divmod(int(value), 100)
    return f"{euros:,}".replace(",", ".") + f",{rest:02d} €"
