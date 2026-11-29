"""Optional offline title-similarity experiment, not a product matcher.

Run with an independently installed RapidFuzz; no network, DB or production
integration. All pairs are hand-authored synthetic examples, not a holdout.
"""
import json
from difflib import SequenceMatcher
from importlib.metadata import version


PAIRS = (
    ('p01', True, 'Samsung QE65S90D OLED', 'Samsung S90D 65 Zoll OLED', 'same model'),
    ('p02', True, 'Bosch GSR 18V-55 Professional', 'GSR 18V-55 Bosch Professional', 'word order'),
    ('p03', True, 'Sony WH-1000XM5 schwarz', 'Sony WH1000XM5 Black', 'format and language'),
    ('p04', True, 'Crucial MX500 1 TB SATA SSD', 'Crucial MX500 1000GB SSD SATA', 'units'),
    ('p05', True, 'Logitech MX Master 3S Graphite', 'MX Master 3S Logitech Graphite', 'word order'),
    ('p06', True, 'Apple iPad Air M2 128 GB Wi-Fi', 'Apple iPad Air M2 128GB WLAN', 'spacing and language'),
    ('p07', True, 'LEGO 10316 Rivendell', 'LEGO Der Herr der Ringe 10316 Bruchtal', 'localized title'),
    ('p08', True, 'Canon EOS R50 Body', 'Canon EOS R50 Gehäuse', 'localized title'),
    ('n01', False, 'Samsung QE65S90D OLED', 'Samsung QE55S90D OLED', 'size'),
    ('n02', False, 'Bosch GSR 18V-55 Professional', 'Bosch GSB 18V-55 Professional', 'model'),
    ('n03', False, 'Sony WH-1000XM5 schwarz', 'Sony WH-1000XM5 silber', 'colour'),
    ('n04', False, 'Crucial MX500 1 TB SATA SSD', 'Crucial MX500 2 TB SATA SSD', 'capacity'),
    ('n05', False, 'Logitech MX Master 3S Graphite', 'Logitech MX Master 3 Graphite', 'model'),
    ('n06', False, 'Apple iPad Air M2 128 GB Wi-Fi', 'Apple iPad Air M2 128 GB Cellular', 'connectivity'),
    ('n07', False, 'Kaffee Bohnen 1 kg', 'Kaffee Bohnen 1 kg 2er Pack', 'pack quantity'),
    ('n08', False, 'Canon EOS R50', 'Canon EOS R50', 'same title; body vs kit known only from attributes'),
)
THRESHOLDS = (70, 80, 90, 95)


def normalized(s):
    return ' '.join(s.casefold().split())


def metrics(rows, threshold):
    tp = sum(match and score >= threshold for match, score in rows)
    fp = sum(not match and score >= threshold for match, score in rows)
    fn = sum(match and score < threshold for match, score in rows)
    tn = sum(not match and score < threshold for match, score in rows)
    return dict(tp=tp, fp=fp, fn=fn, tn=tn)


def benchmark():
    from rapidfuzz import fuzz
    scorers = {
        'sequence_matcher': lambda a, b: 100 * SequenceMatcher(None, a, b, autojunk=False).ratio(),
        'ratio': fuzz.ratio,
        'token_sort_ratio': fuzz.token_sort_ratio,
        'token_set_ratio': fuzz.token_set_ratio,
    }
    results = {}
    for name, scorer in scorers.items():
        rows = []
        for case, match, a, b, note in PAIRS:
            score = float(scorer(normalized(a), normalized(b)))
            if not 0 <= score <= 100:
                raise ValueError('invalid similarity score')
            rows.append(dict(case=case, expected_same_variant=match, score=score, note=note))
        results[name] = dict(rows=rows, thresholds={str(t): metrics(
            [(r['expected_same_variant'], r['score']) for r in rows], t) for t in THRESHOLDS})
    return dict(suite='synthetic-title-pairs-v1', rapidfuzz=version('rapidfuzz'), cases=len(PAIRS),
                warning='Title score is only a candidate signal; never an automatic identity or merge decision.',
                results=results)


if __name__ == '__main__':
    print(json.dumps(benchmark(), indent=2, ensure_ascii=False))
