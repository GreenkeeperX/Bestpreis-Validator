"""Offline-only proof of concept: extract EUR Offer candidates from local HTML.

Never selects a best price or fetches URLs. Unknown shipping stays unknown.
"""
import argparse
import json
import re
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
import unittest

MAX_BYTES = 2_000_000


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            self.active = (dict(attrs).get('type') or '').lower() == 'application/ld+json'
            self.parts = []

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == 'script' and self.active:
            self.scripts.append(''.join(self.parts))
            self.active = False


def cents(value):
    if isinstance(value, bool) or value is None:
        return None
    text = str(value)
    if not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,2})?', text):
        return None
    try:
        return int(Decimal(text) * 100)
    except InvalidOperation:
        return None


def typed(node, name):
    t = node.get('@type', [])
    return any(x in (name, 'https://schema.org/' + name, 'http://schema.org/' + name)
               for x in (t if isinstance(t, list) else [t]))


def nodes(value):
    # Deliberately limited to top-level objects and graph members.
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                yield item
    elif isinstance(value, dict):
        yield value
        graph = value.get('@graph')
        if isinstance(graph, list):
            yield from (x for x in graph if isinstance(x, dict))


def text_field(value):
    return value if isinstance(value, str) else None


def strict_json_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError('duplicate JSON-LD property')
        result[key]=value
    return result


def reject_json_constant(value):
    raise ValueError('non-finite JSON-LD number')


def extract(html):
    if len(html.encode('utf-8')) > MAX_BYTES:
        raise ValueError('HTML exceeds limit')
    parser = Scripts()
    parser.feed(html)
    result = {'candidates': [], 'issues': []}
    for script in parser.scripts:
        try:
            value = json.loads(script, parse_float=Decimal, object_pairs_hook=strict_json_object, parse_constant=reject_json_constant)
        except (ValueError, RecursionError):
            result['issues'].append('invalid_jsonld')
            continue
        for product in nodes(value):
            if not typed(product, 'Product'):
                continue
            offers = product.get('offers', [])
            for offer in offers if isinstance(offers, list) else [offers]:
                if not isinstance(offer, dict) or not typed(offer, 'Offer') or typed(offer, 'AggregateOffer'):
                    result['issues'].append('unsupported_offer')
                    continue
                price = cents(offer.get('price'))
                if price is None or offer.get('priceCurrency') != 'EUR':
                    result['issues'].append('unknown_or_unsupported_price')
                    continue
                result['candidates'].append({
                    'name': text_field(product.get('name')), 'gtin': next((product[k] for k in ('gtin', 'gtin13', 'gtin14', 'gtin12', 'gtin8') if isinstance(product.get(k), str)), None),
                    'mpn': text_field(product.get('mpn')), 'price_cents': price, 'currency': 'EUR',
                    'availability': text_field(offer.get('availability')), 'condition': text_field(offer.get('itemCondition')),
                    'shipping_cents': None, 'verified': False,
                    'source': 'jsonld_product_offer',
                })
    if len(result['candidates']) > 1:
        result['issues'].append('multiple_candidates_review_required')
    return result


class Tests(unittest.TestCase):
    def test_ambiguous_jsonld_rejected(self):
        for price in ('"price":"100","price":"1"','"price":NaN'):
            raw='<script type="application/ld+json">{"@type":"Product","offers":{"@type":"Offer","priceCurrency":"EUR",'+price+'}}</script>'
            result=extract(raw)
            self.assertFalse(result['candidates'])
            self.assertIn('invalid_jsonld',result['issues'])


    def page(self, offers, **product):
        value = {'@type': 'Product', 'name': 'Synthetic product', 'offers': offers, **product}
        return '<script type="application/ld+json">' + json.dumps(value) + '</script>'

    def offer(self, **overrides):
        return {'@type': 'Offer', 'price': '743.00', 'priceCurrency': 'EUR', **overrides}

    def test_cents(self):
        self.assertEqual(cents('705.85'), 70585)
        for x in ('1,99', '-1', 'NaN', '1.001', True, None):
            self.assertIsNone(cents(x))

    def test_one(self):
        data = extract(self.page(self.offer(), gtin13='4000000000000'))['candidates'][0]
        self.assertEqual(data['price_cents'], 74300)
        self.assertIsNone(data['shipping_cents'])
        self.assertFalse(data['verified'])

    def test_aggregate(self):
        self.assertFalse(extract(self.page({'@type': 'AggregateOffer', 'lowPrice': '1'}))['candidates'])

    def test_currency(self):
        self.assertFalse(extract(self.page(self.offer(priceCurrency='USD')))['candidates'])

    def test_multiple(self):
        data = extract(self.page([self.offer(), self.offer(price='1')]))
        self.assertEqual(len(data['candidates']), 2)
        self.assertIn('multiple_candidates_review_required', data['issues'])

    def test_missing(self):
        self.assertFalse(extract(self.page(self.offer(price=None)))['candidates'])

    def test_malformed(self):
        self.assertIn('invalid_jsonld', extract('<script type="application/ld+json">{</script>')['issues'])

    def test_no_product(self):
        self.assertFalse(extract('<p>19,99 EUR</p>')['candidates'])

    def test_size(self):
        with self.assertRaises(ValueError):
            extract('x' * (MAX_BYTES + 1))

    def test_malformed_metadata(self):
        data = extract(self.page(self.offer(availability=1.5), name=1.5, gtin13=123))
        self.assertIsNone(data['candidates'][0]['name'])
        self.assertIsNone(data['candidates'][0]['gtin'])
        self.assertIsNone(data['candidates'][0]['availability'])
        json.dumps(data)
        self.assertFalse(extract('<script type>bad</script>')['candidates'])

    def test_graph(self):
        payload = {'@graph': [{'@type': 'Product', 'offers': self.offer()}]}
        html = '<script type="application/ld+json">' + json.dumps(payload) + '</script>'
        self.assertEqual(len(extract(html)['candidates']), 1)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('html', nargs='?', type=Path)
    cli.add_argument('--self-test', action='store_true')
    args = cli.parse_args()
    if args.self_test:
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    if args.html is None:
        cli.error('provide HTML file or --self-test')
    with args.html.open('rb') as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        cli.error('HTML exceeds limit')
    print(json.dumps(extract(raw.decode('utf-8')), ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
