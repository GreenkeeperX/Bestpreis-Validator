"""Experimental offline extractor; all outputs remain unconfirmed."""
import json
from collections import defaultdict
from decimal import Decimal
from html.parser import HTMLParser
import unittest

from price_probe import Scripts, MAX_BYTES, cents, nodes, typed, text_field, strict_json_object, reject_json_constant
from offer_validation import normalize_gtin
from offline_pipeline import benchmark, page, offer, GTIN

GTIN_FIELDS = ('gtin', 'gtin8', 'gtin12', 'gtin13', 'gtin14')
CONDITIONS = ('eligibleCustomerType', 'eligibleQuantity', 'eligibleTransactionVolume',
              'priceSpecification', 'membershipPointsEarned', 'validForMemberTier',
              'eligibleRegion', 'priceValidUntil')
VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())


def identity(product):
    raw = [product[k] for k in GTIN_FIELDS if k in product]
    normalized = [normalize_gtin(v) for v in raw]
    if raw and (None in normalized or len(set(normalized)) != 1):
        return None, ['gtin_invalid_or_conflicting']
    return (normalized[0] if normalized else None), []


def candidate(product, item, source):
    if not isinstance(item, dict) or not typed(item, 'Offer') or typed(item, 'AggregateOffer'):
        return None, ['unsupported_offer']
    amount = cents(item.get('price'))
    if amount is None or item.get('priceCurrency') != 'EUR':
        return None, ['unknown_or_unsupported_price']
    gtin, flags = identity(product)
    if any(k in item for k in CONDITIONS):
        flags.append('offer_terms_review_required')
    seller = item.get('seller')
    if isinstance(seller, dict):
        seller = seller.get('name')
    return {'name': text_field(product.get('name')), 'gtin': gtin,
            'mpn': text_field(product.get('mpn')), 'price_cents': amount,
            'currency': 'EUR', 'availability': text_field(item.get('availability')),
            'condition': text_field(item.get('itemCondition')), 'seller_hint': text_field(seller),
            'shipping_cents': None, 'verified': False, 'source': source,
            'review_flags': flags}, []


class Microdata(HTMLParser):
    """Restricted subset: explicit scopes and meta/link properties only."""
    def __init__(self):
        super().__init__()
        self.stack = []
        self.products = []
        self.invalid = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        parent = self.stack[-1][1] if self.stack else None
        scope = parent
        prop = attrs.get('itemprop')
        if 'itemscope' in attrs:
            scope = {'@type': (attrs.get('itemtype') or '').split()}
            if 'itemref' in attrs:
                self.invalid = True
            if typed(scope, 'Product') and parent is None:
                self.products.append(scope)
            elif parent is not None and typed(parent, 'Product') and prop == 'offers':
                existing = parent.setdefault('offers', [])
                if isinstance(existing, list):
                    existing.append(scope)
                else:
                    self.invalid = True
            # Unknown nested scopes isolate their properties from their parent.
        elif parent is not None and tag in ('meta', 'link') and prop:
            val = attrs.get('content' if tag == 'meta' else 'href')
            if val is not None:
                if prop in parent and parent[prop] != val:
                    self.invalid = True
                else:
                    parent[prop] = val
        if tag not in VOID:
            self.stack.append((tag, scope))
            if len(self.stack) > 200:
                raise ValueError('HTML nesting limit')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()
        else:
            self.invalid = True


def extract_v2(html):
    if len(html.encode('utf-8')) > MAX_BYTES:
        raise ValueError('HTML exceeds limit')
    parser = Scripts()
    parser.feed(html)
    result = {'candidates': [], 'issues': []}
    records = []
    for script in parser.scripts:
        try:
            records.extend(nodes(json.loads(script, parse_float=Decimal, object_pairs_hook=strict_json_object, parse_constant=reject_json_constant)))
        except (ValueError, RecursionError):
            result['issues'].append('invalid_jsonld')
    by_id = defaultdict(list)
    for record in records:
        if isinstance(record.get('@id'), str):
            by_id[record['@id']].append(record)
    for product in records:
        if not typed(product, 'Product'):
            continue
        offers = product.get('offers', [])
        for item in offers if isinstance(offers, list) else [offers]:
            if isinstance(item, dict) and set(item) == {'@id'}:
                ref = item['@id']
                matches = by_id.get(ref, []) if isinstance(ref, str) and ref.startswith('#') else []
                if len(matches) != 1:
                    result['issues'].append('unresolved_or_ambiguous_offer_reference')
                    continue
                item = matches[0]
            c, issues = candidate(product, item, 'jsonld_v2')
            result['issues'].extend(issues)
            if c is not None:
                result['candidates'].append(c)
    # Use microdata only when JSON-LD supplies no candidate; never silently merge formats.
    if not result['candidates']:
        m = Microdata()
        m.feed(html)
        m.close()
        if m.invalid or m.stack:
            result['issues'].append('microdata_structure_untrusted')
        else:
            for product in m.products:
                for item in product.get('offers', []):
                    c, issues = candidate(product, item, 'microdata_v2')
                    result['issues'].extend(issues)
                    if c is not None:
                        result['candidates'].append(c)
    if len(result['candidates']) > 1:
        result['issues'].append('multiple_candidates_review_required')
    return result


class Tests(unittest.TestCase):
    def test_ambiguous_jsonld_rejected(self):
        for price in ('"price":"100","price":"1"','"price":NaN'):
            raw='<script type="application/ld+json">{"@type":"Product","offers":{"@type":"Offer","priceCurrency":"EUR",'+price+'}}</script>'
            result=extract_v2(raw)
            self.assertFalse(result['candidates'])
            self.assertIn('invalid_jsonld',result['issues'])


    def test_benchmark(self):
        r = benchmark(extract_v2)
        self.assertEqual((r['cases'], r['tp'], r['fp'], r['fn'], r['errors']), (15, 9, 0, 0, 0))

    def test_conflicting_gtin(self):
        c = extract_v2(page(offer(), gtin='4006381333932'))['candidates'][0]
        self.assertIsNone(c['gtin'])
        self.assertIn('gtin_invalid_or_conflicting', c['review_flags'])

    def test_equivalent_gtin(self):
        c = extract_v2(page(offer(), gtin='04006381333931'))['candidates'][0]
        self.assertEqual(c['gtin'], '04006381333931')
        self.assertFalse(c['verified'])

    def test_conditions(self):
        c = extract_v2(page(offer(eligibleCustomerType='member', seller={'name': 'Test'})))['candidates'][0]
        self.assertIn('offer_terms_review_required', c['review_flags'])
        self.assertEqual(c['seller_hint'], 'Test')
        self.assertIsNone(c['shipping_cents'])

    def test_duplicate_reference(self):
        a = {'@id': '#offer', **offer()}
        p = {'@type': 'Product', 'offers': {'@id': '#offer'}}
        html = '<script type="application/ld+json">'+json.dumps({'@graph': [p, a, a]})+'</script>'
        self.assertFalse(extract_v2(html)['candidates'])

    def test_nested_scope(self):
        html = '<div itemscope itemtype="https://schema.org/Product"><div itemprop="offers" itemscope itemtype="https://schema.org/Offer"><div itemscope itemtype="https://schema.org/Organization"><meta itemprop="price" content="1.00"></div><meta itemprop="priceCurrency" content="EUR"></div></div>'
        self.assertFalse(extract_v2(html)['candidates'])

    def test_duplicate_property(self):
        html = '<div itemscope itemtype="https://schema.org/Product"><div itemprop="offers" itemscope itemtype="https://schema.org/Offer"><meta itemprop="price" content="1.00"><meta itemprop="price" content="2.00"><meta itemprop="priceCurrency" content="EUR"></div></div>'
        self.assertFalse(extract_v2(html)['candidates'])

    def test_scalar_offers(self):
        html = '<div itemscope itemtype="https://schema.org/Product"><meta itemprop="offers" content="bad"><div itemprop="offers" itemscope itemtype="https://schema.org/Offer"><meta itemprop="price" content="1.00"><meta itemprop="priceCurrency" content="EUR"></div></div>'
        self.assertFalse(extract_v2(html)['candidates'])

    def test_no_cross_product(self):
        html = '<div itemscope itemtype="https://schema.org/Product"><meta itemprop="price" content="1.00"></div><div itemscope itemtype="https://schema.org/Offer"><meta itemprop="price" content="1.00"><meta itemprop="priceCurrency" content="EUR"></div>'
        self.assertFalse(extract_v2(html)['candidates'])


if __name__ == '__main__':
    unittest.main()
