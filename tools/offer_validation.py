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

    def test_no_valid_offer(self):
        self.assertIsNone(best_price([], self.gtin, self.now))


if __name__ == '__main__':
    unittest.main()
