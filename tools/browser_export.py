"""Build a copyable bookmarklet from the checked-in script; no script execution here."""
from pathlib import Path
from urllib.parse import quote

SCRIPT=Path(__file__).with_name('browser_export.js')


def bookmarklet():
    # The entire source is percent encoded, including newlines and JS comments.
    # A void expression prevents accidental replacement of the current document.
    return 'javascript:void('+quote(SCRIPT.read_text(encoding='utf-8').strip().removesuffix(';'),safe='')+')'
