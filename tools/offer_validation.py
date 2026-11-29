"""Offline proof of concept; no network, no automatic merge or purchase."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
import unittest


def normalize_gtin(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:[0-9]{8}|[0-9]{12,14})', value):
        return None
    if not any(c != '0' for c in value):
        return None
    checksum = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(value[:-1])))
    return value.zfill(14) if (checksum + int(value[-1])) % 10 == 0 else None


@dataclass(frozen=True)
class VariantEvidence:
    """Offline evidence contract, not raw titles or unverified scraped fields.

    Caller supplies canonical brand/MPN and attribute values from comparable
    evidence. Attribute schemas define keys, units and value normalization.
    A GTIN checksum alone is not a source verification.
    """
    gtin: str | None = None
    brand: str | None = None
    mpn: str | None = None
    pack_quantity: int | None = None
    attribute_schema: str | None = None
    attributes: tuple[tuple[str,str], ...] = ()


def _identity_text(value):
    return (isinstance(value,str) and 0<len(value)<=200 and value==value.strip()
            and not any(ord(c)<32 or 127<=ord(c)<=159 for c in value))


def _identity_attributes(evidence):
    if not isinstance(evidence,VariantEvidence):
        raise ValueError('invalid identity evidence')
    for value in (evidence.brand,evidence.mpn,evidence.attribute_schema):
        if value is not None and not _identity_text(value):
            raise ValueError('invalid canonical identity field')
    if evidence.pack_quantity is not None and (type(evidence.pack_quantity) is not int
            or not 1<=evidence.pack_quantity<=1_000_000):
        raise ValueError('invalid pack quantity')
    if not isinstance(evidence.attributes,tuple) or len(evidence.attributes)>32:
        raise ValueError('invalid identity attributes')
    if evidence.attributes and evidence.attribute_schema is None:
        raise ValueError('attribute schema required')
    result={}
    for pair in evidence.attributes:
        if (not isinstance(pair,tuple) or len(pair)!=2 or not all(map(_identity_text,pair))
                or pair[0] in result):
            raise ValueError('invalid or duplicate identity attribute')
        result[pair[0]]=pair[1]
    return result


def variant_candidate(left,right):
    """Return (status, reasons); never authorizes a merge or an offer.

    conflict means evidence blocks same-variant assignment, not necessarily
    a different product family. candidate still needs human/source review.
    Unknown or differently normalized attributes are not compared.
    """
    a,b=_identity_attributes(left),_identity_attributes(right)
    lg,rg=normalize_gtin(left.gtin),normalize_gtin(right.gtin)
    conflicts=[]
    if lg is not None and rg is not None and lg!=rg:
        conflicts.append('different_gtin')
    if left.brand is not None and right.brand is not None and left.brand!=right.brand:
        conflicts.append('different_brand')
    same_brand=left.brand is not None and left.brand==right.brand
    if same_brand and left.mpn is not None and right.mpn is not None and left.mpn!=right.mpn:
        conflicts.append('different_mpn')
    if (left.pack_quantity is not None and right.pack_quantity is not None
            and left.pack_quantity!=right.pack_quantity):
        conflicts.append('different_pack_quantity')
    if left.attribute_schema is not None and left.attribute_schema==right.attribute_schema:
        if any(a[k]!=b[k] for k in a.keys() & b.keys()):
            conflicts.append('different_variant_attribute')
    if conflicts:
        return 'conflict',tuple(conflicts)
    if (left.gtin is not None and lg is None) or (right.gtin is not None and rg is None):
        return 'unknown',('invalid_gtin',)
    reasons=[]
    if lg is not None and lg==rg:
        reasons.append('same_gtin')
    if same_brand and left.mpn is not None and left.mpn==right.mpn:
        reasons.append('same_brand_mpn')
    return ('candidate',tuple(reasons)) if reasons else ('unknown',('insufficient_identity',))


MAX_VARIANT_GROUP = 32


def variant_group_candidate(members):
    """Bounded offline assessment of a proposed same-variant group.

    Input is an immutable tuple of 2..32 evidence records. Every pair is
    evaluated, including pairs without a candidate edge. Conflict outranks
    unknown, and candidate requires positive identity for every pair. The
    report indexes the supplied tuple and never authorizes a merge.
    """
    if not isinstance(members,tuple) or not 2<=len(members)<=MAX_VARIANT_GROUP:
        raise ValueError('invalid variant group size or type')
    for member in members:
        _identity_attributes(member)
    pairs=[]
    status='candidate'
    for i,left in enumerate(members):
        for j in range(i+1,len(members)):
            pair_status,reasons=variant_candidate(left,members[j])
            pairs.append((i,j,pair_status,reasons))
            if pair_status=='conflict':
                status='conflict'
            elif pair_status=='unknown' and status!='conflict':
                status='unknown'
    return status,tuple(pairs)


@dataclass(frozen=True)
class Offer:
    gtin: str
    price_cents: int | None
    shipping_cents: int | None
    currency: str
    condition: str
    availability: str
    checked_at: datetime
    confirmed: bool = False
    conditional: bool = False


def validate(offer, target_gtin, now, max_age=timedelta(days=1)):
    reasons = []
    target = normalize_gtin(target_gtin)
    if target is None or normalize_gtin(offer.gtin) != target:
        reasons.append('identity_unconfirmed')
    if offer.confirmed is not True:
        reasons.append('offer_unconfirmed')
    if offer.conditional is not False:
        reasons.append('conditional_price')
    if offer.currency != 'EUR':
        reasons.append('currency')
    if offer.condition != 'new':
        reasons.append('condition')
    if offer.availability != 'in_stock':
        reasons.append('availability')
    for field in ('price_cents', 'shipping_cents'):
        value = getattr(offer, field)
        if type(value) is not int or value < 0:
            reasons.append(field)
    if (offer.checked_at.utcoffset() is None or now.utcoffset() is None
            or not timedelta(0) <= now - offer.checked_at <= max_age):
        reasons.append('stale_or_invalid_timestamp')
    return (None, reasons) if reasons else (offer.price_cents + offer.shipping_cents, [])


def best_price(offers, target_gtin, now):
    eligible = []
    for offer in offers:
        price, reasons = validate(offer, target_gtin, now)
        if not reasons:
            eligible.append(price)
    return min(eligible, default=None)


class Tests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 28, tzinfo=timezone.utc)
        self.gtin = '4006381333931'

    def offer(self, **changes):
        values = dict(gtin=self.gtin, price_cents=10000, shipping_cents=499,
                      currency='EUR', condition='new', availability='in_stock',
                      checked_at=self.now, confirmed=True)
        return Offer(**(values | changes))

    def test_gtin(self):
        self.assertEqual(normalize_gtin(self.gtin), '04006381333931')
        self.assertEqual(normalize_gtin('04006381333931'), normalize_gtin(self.gtin))
        for bad in ('4006381333932', '00000000', '123', 'abc', None):
            self.assertIsNone(normalize_gtin(bad))

    def test_total(self):
        self.assertEqual(validate(self.offer(), self.gtin, self.now), (10499, []))
        self.assertEqual(best_price([self.offer(), self.offer(price_cents=10200, shipping_cents=0)], self.gtin, self.now), 10200)

    def test_unknown_shipping(self):
        self.assertIsNone(best_price([self.offer(shipping_cents=None)], self.gtin, self.now))

    def test_exclusions(self):
        for change in (dict(gtin='4006381333932'), dict(confirmed=False),
                       dict(conditional=True), dict(currency='USD'), dict(condition='used'),
                       dict(availability='unknown'), dict(price_cents=True), dict(price_cents=-1),
                       dict(checked_at=self.now-timedelta(days=2)),
                       dict(checked_at=self.now+timedelta(seconds=1)),
                       dict(checked_at=self.now.replace(tzinfo=None))):
            with self.subTest(change=change):
                self.assertIsNone(best_price([self.offer(**change)], self.gtin, self.now))

    def test_variant_candidate_requires_positive_identity(self):
        self.assertEqual(variant_candidate(VariantEvidence(),VariantEvidence()),
                         ('unknown',('insufficient_identity',)))
        a=VariantEvidence(mpn='M1')
        self.assertEqual(variant_candidate(a,a)[0],'unknown')
        a=VariantEvidence(brand='maker',mpn='M1')
        self.assertEqual(variant_candidate(a,a),('candidate',('same_brand_mpn',)))

    def test_variant_candidate_gtin_normalization_and_invalid(self):
        a=VariantEvidence(gtin=self.gtin)
        b=VariantEvidence(gtin='04006381333931')
        self.assertEqual(variant_candidate(a,b),('candidate',('same_gtin',)))
        a=VariantEvidence(gtin='4006381333932',brand='maker',mpn='M1')
        self.assertEqual(variant_candidate(a,a),('unknown',('invalid_gtin',)))

    def test_variant_conflicts_override_matching_gtin(self):
        a=VariantEvidence(gtin=self.gtin,brand='maker',mpn='M1',pack_quantity=1,
                          attribute_schema='display-v1',attributes=(('size_inches','65'),))
        b=VariantEvidence(gtin=self.gtin,brand='maker',mpn='M2',pack_quantity=2,
                          attribute_schema='display-v1',attributes=(('size_inches','55'),))
        expected=('conflict',('different_mpn','different_pack_quantity','different_variant_attribute'))
        self.assertEqual(variant_candidate(a,b),expected)
        self.assertEqual(variant_candidate(b,a),expected)

    def test_variant_conflicting_gtin_or_brand(self):
        a=VariantEvidence(gtin=self.gtin,brand='maker',mpn='M1')
        b=VariantEvidence(gtin='4006381333948',brand='maker',mpn='M1')
        self.assertEqual(variant_candidate(a,b),('conflict',('different_gtin',)))
        b=VariantEvidence(gtin=self.gtin,brand='other',mpn='M1')
        self.assertEqual(variant_candidate(a,b),('conflict',('different_brand',)))

    def test_variant_attributes_only_compare_common_schema(self):
        a=VariantEvidence(attribute_schema='v1',attributes=(('size','65'),))
        b=VariantEvidence(attribute_schema='v2',attributes=(('size','55'),))
        self.assertEqual(variant_candidate(a,b)[0],'unknown')
        b=VariantEvidence(attribute_schema='v1',attributes=(('colour','blue'),))
        self.assertEqual(variant_candidate(a,b)[0],'unknown')
        b=VariantEvidence(attribute_schema='v1',attributes=(('size','55'),))
        self.assertEqual(variant_candidate(a,b),('conflict',('different_variant_attribute',)))

    def test_variant_evidence_validation(self):
        for a in (VariantEvidence(brand=''),VariantEvidence(mpn=' M1'),
                  VariantEvidence(pack_quantity=True),VariantEvidence(pack_quantity=0),
                  VariantEvidence(attributes=(('size','65'),)),
                  VariantEvidence(attribute_schema='v1',attributes=(('size','65'),('size','55'))),
                  VariantEvidence(attribute_schema='v1',attributes=(('size',''),))):
            with self.subTest(evidence=a),self.assertRaises(ValueError):
                variant_candidate(a,VariantEvidence())

    def test_group_rejects_transitive_conflict(self):
        from itertools import permutations
        a=VariantEvidence(brand='maker',mpn='M1',attribute_schema='display-v1',
                          attributes=(('size_inches','55'),))
        b=VariantEvidence(brand='maker',mpn='M1',attribute_schema='display-v1')
        c=VariantEvidence(brand='maker',mpn='M1',attribute_schema='display-v1',
                          attributes=(('size_inches','65'),))
        for group in permutations((a,b,c)):
            status,pairs=variant_group_candidate(group)
            self.assertEqual(status,'conflict')
            self.assertEqual(len(pairs),3)
            self.assertEqual(sorted(p[2] for p in pairs),['candidate','candidate','conflict'])
            i,j,_,reasons=next(p for p in pairs if p[2]=='conflict')
            self.assertEqual({group[i],group[j]},{a,c})
            self.assertEqual(reasons,('different_variant_attribute',))

    def test_group_requires_positive_evidence_for_every_pair(self):
        a=VariantEvidence(gtin=self.gtin)
        b=VariantEvidence(gtin=self.gtin,brand='maker',mpn='M1')
        c=VariantEvidence(brand='maker',mpn='M1')
        status,pairs=variant_group_candidate((a,b,c))
        self.assertEqual(status,'unknown')
        self.assertEqual(pairs[1],(0,2,'unknown',('insufficient_identity',)))
        self.assertEqual(variant_group_candidate((a,b))[0],'candidate')

    def test_group_conflict_overrides_unknown_and_retains_all_pairs(self):
        a=VariantEvidence(gtin=self.gtin,brand='maker')
        b=VariantEvidence()
        c=VariantEvidence(gtin='4006381333948',brand='other')
        status,pairs=variant_group_candidate((a,b,c))
        self.assertEqual(status,'conflict')
        self.assertEqual(pairs,((0,1,'unknown',('insufficient_identity',)),
                                (0,2,'conflict',('different_gtin','different_brand')),
                                (1,2,'unknown',('insufficient_identity',))))

    def test_group_bound_and_validation(self):
        a=VariantEvidence(gtin=self.gtin)
        for group in ((),(a,),[a,a],(a,)*(MAX_VARIANT_GROUP+1),
                      (a,VariantEvidence(pack_quantity=True)),(a,None)):
            with self.subTest(group_type=type(group)),self.assertRaises(ValueError):
                variant_group_candidate(group)
        status,pairs=variant_group_candidate((a,)*MAX_VARIANT_GROUP)
        self.assertEqual(status,'candidate')
        self.assertEqual(len(pairs),496)
        self.assertEqual(len({(p[0],p[1]) for p in pairs}),496)

    def test_group_invalid_gtin_stays_unknown(self):
        a=VariantEvidence(gtin=self.gtin,brand='maker',mpn='M1')
        b=VariantEvidence(gtin='4006381333932',brand='maker',mpn='M1')
        self.assertEqual(variant_group_candidate((a,b)),
                         ('unknown',((0,1,'unknown',('invalid_gtin',)),)))

    def test_no_valid_offer(self):
        self.assertIsNone(best_price([], self.gtin, self.now))


if __name__ == '__main__':
    unittest.main()
