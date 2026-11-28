"""Offline integration and shared synthetic benchmark; no network or automatic confirmation."""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
import hashlib
import json
import unittest
from urllib.parse import urlsplit

from price_probe import extract
from offer_validation import Offer, validate

GTIN = '4006381333931'
NOW = datetime(2026, 11, 28, tzinfo=timezone.utc)
SCHEMA = 'https://schema.org/'


def page(offers, **fields):
    product = {'@type': 'Product', 'name': 'Synthetic item', 'gtin13': GTIN,
               'offers': offers, **fields}
    return '<script type="application/ld+json">' + json.dumps(product) + '</script>'


def offer(**fields):
    return {'@type': 'Offer', 'price': '100.00', 'priceCurrency': 'EUR',
            'availability': SCHEMA + 'InStock', 'itemCondition': SCHEMA + 'NewCondition', **fields}


def fixtures():
    # Expected raw EUR Offer prices, not verified purchasable offers.
    return [
        ('basic', page(offer()), [10000]),
        ('decimal', page(offer(price='705.85')), [70585]),
        ('two_offers', page([offer(), offer(price='99.00')]), [10000, 9900]),
        ('used', page(offer(itemCondition=SCHEMA+'UsedCondition')), [10000]),
        ('sold_out', page(offer(availability=SCHEMA+'OutOfStock')), [10000]),
        ('conditional', page(offer(eligibleCustomerType='Member')), [10000]),
        ('foreign_currency', page(offer(priceCurrency='USD')), []),
        ('aggregate_only', page({'@type': 'AggregateOffer', 'lowPrice': '9.00', 'priceCurrency': 'EUR'}), []),
        ('missing_price', page(offer(price=None)), []),
        ('negative', page(offer(price='-1.00')), []),
        ('bad_precision', page(offer(price='2.999')), []),
        ('malformed_json', '<script type="application/ld+json">{</script>', []),
        ('uvp_only', '<p>UVP 999,00 EUR</p>', []),
        ('microdata', '<div itemscope itemtype="https://schema.org/Product"><div itemprop="offers" itemscope itemtype="https://schema.org/Offer"><meta itemprop="price" content="42.00"><meta itemprop="priceCurrency" content="EUR"></div></div>', [4200]),
        ('referenced_offer', '<script type="application/ld+json">{"@graph":[{"@type":"Product","offers":{"@id":"#offer"}},{"@id":"#offer","@type":"Offer","price":"43.00","priceCurrency":"EUR"}]}</script>', [4300]),
    ]


def benchmark(extractor=extract):
    tp = fp = fn = errors = 0
    rows = []
    for name, html, expected in fixtures():
        try:
            actual = [c['price_cents'] for c in extractor(html)['candidates'] if c['currency'] == 'EUR']
            if any(type(p) is not int or p < 0 for p in actual):
                raise ValueError('invalid normalized candidate')
        except Exception as exc:
            errors += 1
            actual = []
            rows.append({'case': name, 'expected': expected, 'actual': actual, 'error': type(exc).__name__})
        else:
            rows.append({'case': name, 'expected': expected, 'actual': actual})
        e, a = Counter(expected), Counter(actual)
        tp += sum((e & a).values())
        fp += sum((a - e).values())
        fn += sum((e - a).values())
    return {'cases': len(rows), 'tp': tp, 'fp': fp, 'fn': fn, 'errors': errors,
            'precision': tp/(tp+fp) if tp+fp else None,
            'recall': tp/(tp+fn) if tp+fn else None, 'results': rows}


@dataclass(frozen=True)
class Snapshot:
    url: str
    observed_at: datetime
    html: str

    def key(self):
        return hashlib.sha256(json.dumps([self.url, self.observed_at.isoformat(), self.html],
                                         ensure_ascii=False).encode()).hexdigest()


@dataclass(frozen=True)
class Review:
    snapshot_key: str
    candidate_index: int
    variant: str
    seller: str
    quantity: int
    shipping_cents: int | None
    conditional: bool | None
    confirmed: bool = False


def evaluate(snapshot, review, target_gtin, target_variant, now):
    """Manual review is an assertion, not proof of live availability; scope: single new EUR item."""
    try:
        parsed = urlsplit(snapshot.url)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            return None, ['invalid_source_url']
    except ValueError:
        return None, ['invalid_source_url']
    if review is None or review.confirmed is not True:
        return None, ['review_required']
    if review.snapshot_key != snapshot.key():
        return None, ['snapshot_changed']
    data = extract(snapshot.html)
    i = review.candidate_index
    if type(i) is not int or not 0 <= i < len(data['candidates']):
        return None, ['invalid_candidate_index']
    c = data['candidates'][i]
    reasons = []
    if not isinstance(target_variant, str) or not target_variant.strip() or review.variant != target_variant:
        reasons.append('variant_unconfirmed')
    if not isinstance(review.seller, str) or not review.seller.strip():
        reasons.append('seller_unconfirmed')
    if type(review.quantity) is not int or review.quantity != 1:
        reasons.append('quantity_unconfirmed')
    candidate = Offer(gtin=c['gtin'], price_cents=c['price_cents'], shipping_cents=review.shipping_cents,
                      currency=c['currency'], condition='new' if c['condition'] in ('NewCondition', SCHEMA+'NewCondition') else 'unknown_or_other',
                      availability='in_stock' if c['availability'] in ('InStock', SCHEMA+'InStock') else 'unknown_or_unavailable',
                      checked_at=snapshot.observed_at, confirmed=True, conditional=review.conditional)
    total, extra = validate(candidate, target_gtin, now)
    reasons += extra
    return (None, reasons) if reasons else (total, [])


class Tests(unittest.TestCase):
    def setUp(self):
        self.s = Snapshot('https://shop.example/item', NOW, page(offer()))
        self.r = Review(self.s.key(), 0, 'model-blue', 'Example seller', 1, 499, False, True)

    def run_review(self, s=None, r=None):
        return evaluate(s or self.s, r or self.r, GTIN, 'model-blue', NOW)

    def test_benchmark(self):
        result = benchmark()
        self.assertEqual((result['cases'], result['tp'], result['fp'], result['fn'], result['errors']), (15, 7, 0, 2, 0))

    def test_total(self):
        self.assertEqual(self.run_review(), (10499, []))

    def test_no_auto_confirmation(self):
        self.assertEqual(evaluate(self.s, None, GTIN, 'model-blue', NOW), (None, ['review_required']))
        self.assertIsNone(self.run_review(r=replace(self.r, confirmed=False))[0])

    def test_binding(self):
        for s in (replace(self.s, html=page(offer(price='1.00'))), replace(self.s, url='https://other.example/item'), replace(self.s, observed_at=NOW-timedelta(hours=1))):
            self.assertEqual(self.run_review(s=s), (None, ['snapshot_changed']))

    def test_review_fields(self):
        for change in ({'variant':'other'}, {'seller':''}, {'quantity':2}, {'quantity':True}, {'shipping_cents':None}, {'conditional':None}, {'conditional':True}, {'candidate_index':-1}, {'candidate_index':True}):
            with self.subTest(change=change):
                self.assertIsNone(self.run_review(r=replace(self.r, **change))[0])

    def test_page_fields(self):
        for html in (page(offer(), gtin13='4006381333932'), page(offer(itemCondition=SCHEMA+'UsedCondition')), page(offer(availability=SCHEMA+'OutOfStock')), page(offer(availability=None))):
            s = replace(self.s, html=html)
            self.assertIsNone(self.run_review(s=s, r=replace(self.r, snapshot_key=s.key()))[0])

    def test_stale(self):
        s = replace(self.s, observed_at=NOW-timedelta(days=2))
        self.assertIsNone(self.run_review(s=s, r=replace(self.r, snapshot_key=s.key()))[0])

    def test_multiple(self):
        s = replace(self.s, html=page([offer(), offer(price='1.00')]))
        self.assertEqual(self.run_review(s=s, r=replace(self.r, snapshot_key=s.key())), (10499, []))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['test', 'benchmark', 'fixtures'])
    args = p.parse_args()
    if args.mode == 'test':
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    print(json.dumps(benchmark() if args.mode == 'benchmark' else fixtures(), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
