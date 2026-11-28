"""Conservative offline review of v2 candidates. No live offer verification."""
from dataclasses import dataclass, replace
import hashlib
import json
import unittest
from urllib.parse import urlsplit

from extraction_v2 import extract_v2
from offline_pipeline import Snapshot, Review, NOW, GTIN, SCHEMA, page, offer
from offer_validation import Offer, validate

EXTRACTOR_VERSION = 'v2.1'


def review_key(snapshot, index, data):
    if type(index) is not int or not 0 <= index < len(data['candidates']):
        raise ValueError('invalid candidate index')
    payload = [EXTRACTOR_VERSION, snapshot.key(), index, data]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@dataclass(frozen=True)
class ReviewV2:
    candidate_key: str
    review: Review


def evaluate_v2(snapshot, approval, target_gtin, target_variant, now):
    if not isinstance(approval, ReviewV2) or approval.review.confirmed is not True:
        return None, ['review_required']
    r = approval.review
    if r.snapshot_key != snapshot.key():
        return None, ['snapshot_changed']
    try:
        url = urlsplit(snapshot.url)
        if url.scheme not in ('http', 'https') or not url.hostname or url.username is not None or url.password is not None:
            return None, ['invalid_source_url']
        data = extract_v2(snapshot.html)
        key = review_key(snapshot, r.candidate_index, data)
    except (ValueError, RecursionError):
        return None, ['invalid_snapshot_or_candidate']
    if key != approval.candidate_key:
        return None, ['candidate_or_extractor_changed']
    c = data['candidates'][r.candidate_index]
    reasons = list(c['review_flags'])
    if set(data['issues']) - {'multiple_candidates_review_required'}:
        reasons.append('extraction_issues')
    if not isinstance(target_variant, str) or not target_variant.strip() or r.variant != target_variant:
        reasons.append('variant_unconfirmed')
    if not isinstance(r.seller, str) or not r.seller.strip():
        reasons.append('seller_unconfirmed')
    elif c['seller_hint'] and c['seller_hint'].strip().casefold() != r.seller.strip().casefold():
        reasons.append('seller_conflict')
    if type(r.quantity) is not int or r.quantity != 1:
        reasons.append('quantity_unconfirmed')
    candidate = Offer(gtin=c['gtin'], price_cents=c['price_cents'], shipping_cents=r.shipping_cents,
                      currency=c['currency'], condition='new' if c['condition'] in ('NewCondition', SCHEMA+'NewCondition') else 'unknown',
                      availability='in_stock' if c['availability'] in ('InStock', SCHEMA+'InStock') else 'unknown',
                      checked_at=snapshot.observed_at, confirmed=True, conditional=r.conditional)
    total, extra = validate(candidate, target_gtin, now)
    reasons += extra
    return (None, reasons) if reasons else (total, [])


class Tests(unittest.TestCase):
    def approved(self, html=None, **changes):
        s = Snapshot('https://shop.example/item', NOW, html or page(offer()))
        fields = dict(snapshot_key=s.key(), candidate_index=0, variant='blue', seller='Shop', quantity=1,
                      shipping_cents=499, conditional=False, confirmed=True)
        r = Review(**(fields | changes))
        return s, ReviewV2(review_key(s,r.candidate_index,extract_v2(s.html)),r)

    def check(self,s,r):
        return evaluate_v2(s,r,GTIN,'blue',NOW)

    def test_success(self):
        self.assertEqual(self.check(*self.approved()),(10499,[]))

    def test_old_review(self):
        s,r = self.approved()
        self.assertEqual(self.check(s,r.review),(None,['review_required']))

    def test_terms(self):
        self.assertIn('offer_terms_review_required',self.check(*self.approved(page(offer(eligibleCustomerType='member'))))[1])

    def test_seller(self):
        self.assertIn('seller_conflict',self.check(*self.approved(page(offer(seller={'name':'Other'}))))[1])

    def test_conflict(self):
        self.assertIn('gtin_invalid_or_conflicting',self.check(*self.approved(page(offer(),gtin='4006381333932')))[1])

    def test_binding(self):
        s,r = self.approved()
        self.assertIn('candidate_or_extractor_changed',self.check(s,replace(r,candidate_key='old'))[1])
        self.assertIn('snapshot_changed',self.check(replace(s,html=page(offer(price='1.00'))),r)[1])


if __name__ == '__main__':
    unittest.main()
