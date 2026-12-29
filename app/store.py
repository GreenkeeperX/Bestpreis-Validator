"""Kleine JSON-Dateien für den Baustein „Zugang“ (app/zugang.py), der sie wie in den Schwesterprojekten über `store` liest und schreibt.
Alles andere der Kaufzentrale liegt in SQLite (app/db.py).

Eine Datei wird erst vollständig geschrieben und dann umbenannt; eine kaputte bleibt daneben liegen, statt still überschrieben zu werden.
"""
import json
import os
import sys
import threading
from datetime import datetime

from . import db

DATA_DIR = db.DATA_DIR
lock = threading.RLock()


def _path(name):
    return os.path.join(DATA_DIR, name)              # ein ganzer Pfad (gemeinsamer Ordner) geht am Datenordner vorbei


def load_json(name, default):
    with lock:
        try:
            with open(_path(name), encoding="utf-8") as f:
                got = json.load(f)
            if type(got) is type(default):
                return got
            grund = "falsche Form"
        except FileNotFoundError:
            return json.loads(json.dumps(default))
        except ValueError as e:
            grund = str(e)[:80]
        keep = f"{_path(name)}.kaputt-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        try:
            os.replace(_path(name), keep)
            print(f"{name} nicht lesbar ({grund}), aufgehoben als {os.path.basename(keep)}", file=sys.stderr, flush=True)
        except OSError:
            pass
        return json.loads(json.dumps(default))


def save_json(name, obj):
    with lock:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = _path(name) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, _path(name))
