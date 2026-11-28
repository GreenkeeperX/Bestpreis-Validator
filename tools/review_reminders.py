"""Calendar rules for personal review reminders (no persistence or side effects)."""
from datetime import date, datetime
import unittest

DEFAULT_REVIEW_DAYS = 180


def parse_date(value):
    """Accept only canonical ISO calendar dates; empty means no reminder."""
    if value is None or value == '':
        return None
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError('invalid reminder date')
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError('invalid reminder date')
    return parsed


def review_days(value):
    if type(value) is not int or not 1 <= value <= 3650:
        raise ValueError('invalid review interval')
    return value


def reminder_due(value, state, archived, *, today=None):
    """Inclusive local calendar day; never reactivate a wish."""
    due = parse_date(value)
    today = date.today() if today is None else today
    if type(today) is not date:
        raise ValueError('invalid calendar day')
    return bool(due is not None and not archived and
                state in ('active', 'deferred') and due <= today)


def review_due(reviewed_at, now, days=DEFAULT_REVIEW_DAYS):
    """Preserve existing strict elapsed-time boundary for personal reviews."""
    return reviewed_at is None or reviewed_at < now - review_days(days)*86400


class Tests(unittest.TestCase):
    def test_calendar_boundary(self):
        today = date(2026, 11, 28)
        for value, expected in [('2026-11-27', True), ('2026-11-28', True),
                                ('2026-11-29', False), (None, False), ('', False)]:
            self.assertEqual(reminder_due(value, 'active', False, today=today), expected)

    def test_lifecycle(self):
        for state, archived, expected in [('active', False, True),
                ('deferred', False, True), ('done', False, False),
                ('discarded', False, False), ('deferred', True, False),
                ('active', True, False)]:
            self.assertEqual(reminder_due('2026-01-01', state, archived,
                             today=date(2026, 11, 28)), expected)

    def test_invalid_dates(self):
        for value in ('2026-02-29', '20261128', '2026-1-01', '2026-W01-1',
                      '2026-11-28T00:00', 20261128, True, ' 2026-11-28'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_date(value)
        self.assertEqual(parse_date('2028-02-29'), date(2028, 2, 29))
        with self.assertRaises(ValueError):
            reminder_due('2026-01-01', 'active', False, today=datetime(2026, 11, 28))

    def test_review_interval(self):
        for invalid in (0, 3651, True, '180', 1.5, None):
            with self.assertRaises(ValueError):
                review_days(invalid)
        self.assertEqual(review_days(1), 1)
        self.assertEqual(review_days(3650), 3650)
        now = 200*86400
        self.assertTrue(review_due(None, now))
        self.assertFalse(review_due(now-180*86400, now))
        self.assertTrue(review_due(now-180*86400-1, now))
        self.assertTrue(review_due(now-2*86400, now, 1))
        self.assertFalse(review_due(now-2*86400, now, 3))


if __name__ == '__main__':
    unittest.main()
