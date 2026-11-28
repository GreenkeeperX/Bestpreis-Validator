"""Calendar rules for personal review reminders (no persistence or side effects)."""
from field_validation import valid_int
from revision_guard import NEXT_REVISION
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

# Persistent web component, initialized only by the central migration.
TABLES = {'wish_reminders', 'reminder_changes', 'reminder_preferences'}


def init_reminders(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE wish_reminders(
        wish_id INTEGER PRIMARY KEY REFERENCES wishes(id),
        due_date TEXT NOT NULL CHECK(length(due_date)=10))""")
    db.execute("""CREATE TABLE reminder_changes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        wish_id INTEGER NOT NULL REFERENCES wishes(id),
        old_date TEXT CHECK(old_date IS NULL OR length(old_date)=10),
        new_date TEXT CHECK(new_date IS NULL OR length(new_date)=10),
        changed_at INTEGER NOT NULL CHECK(changed_at>=0),
        CHECK(old_date IS NOT new_date))""")
    db.execute('CREATE INDEX reminder_changes_wish ON reminder_changes(wish_id,id DESC)')
    db.execute('CREATE INDEX wish_reminders_date ON wish_reminders(due_date,wish_id)')
    db.execute("""CREATE TABLE reminder_preferences(
        id INTEGER PRIMARY KEY CHECK(id=1),
        review_days INTEGER NOT NULL CHECK(review_days BETWEEN 1 AND 3650))""")


def get_review_days(db):
    row = db.execute('SELECT review_days FROM reminder_preferences WHERE id=1').fetchone()
    return review_days(row[0]) if row else DEFAULT_REVIEW_DAYS


def set_review_days(db, days):
    days = review_days(days)
    with db:
        db.execute("""INSERT INTO reminder_preferences VALUES(1,?)
            ON CONFLICT(id) DO UPDATE SET review_days=excluded.review_days""", (days,))


def set_reminder(db, wid, revision, value, *, now=None):
    import time
    if not valid_int(wid,1) or not valid_int(revision):
        raise ValueError('invalid wish selection')
    parsed = parse_date(value)
    new = parsed.isoformat() if parsed else None
    now = int(time.time()) if now is None else now
    if type(now) is not int or not 0 <= now <= 253402300799:
        raise ValueError('invalid timestamp')
    if db.in_transaction:
        raise ValueError('unexpected transaction')
    try:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT revision FROM wishes WHERE id=?', (wid,)).fetchone()
        if row is None or row[0] != revision:
            raise ValueError('wish missing or revision conflict')
        row = db.execute('SELECT due_date FROM wish_reminders WHERE wish_id=?', (wid,)).fetchone()
        old = row[0] if row else None
        if old != new:
            db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?', (wid,))
            if new is None:
                db.execute('DELETE FROM wish_reminders WHERE wish_id=?', (wid,))
            else:
                db.execute("""INSERT INTO wish_reminders VALUES(?,?)
                    ON CONFLICT(wish_id) DO UPDATE SET due_date=excluded.due_date""", (wid,new))
            db.execute('INSERT INTO reminder_changes(wish_id,old_date,new_date,changed_at) VALUES(?,?,?,?)',
                       (wid,old,new,now))
        db.commit()
    except BaseException:
        db.rollback()
        raise


def inspect_reminders(db):
    for (value,) in db.execute('SELECT due_date FROM wish_reminders'):
        if parse_date(value) is None:
            raise ValueError('empty reminder date')
    for old,new in db.execute('SELECT old_date,new_date FROM reminder_changes'):
        for value in (old,new):
            if value is not None and parse_date(value) is None:
                raise ValueError('empty audit date')
    get_review_days(db)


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
