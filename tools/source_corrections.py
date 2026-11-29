"""Explicit, audited removal and restoration of individual source evidence."""
from field_validation import valid_int, checked_text, BASE_TEXT_LIMITS
from revision_guard import NEXT_REVISION
import time
from import_journal import transaction
from source_links import checked_url


def init_corrections(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE source_changes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        wish_id INTEGER NOT NULL REFERENCES wishes(id),
        url TEXT NOT NULL, source TEXT NOT NULL, imported_at TEXT NOT NULL,
        action TEXT NOT NULL CHECK(action IN ('remove','restore')),
        changed_at INTEGER NOT NULL,
        undo_of INTEGER UNIQUE REFERENCES source_changes(id),
        CHECK((action='restore')=(undo_of IS NOT NULL)))""")
    db.execute('CREATE INDEX source_changes_wish ON source_changes(wish_id,id DESC)')
    db.execute('CREATE INDEX source_changes_evidence ON source_changes(wish_id,url,source,id DESC)')


def check_revision(db,wid,revision):
    if not valid_int(wid,1) or not valid_int(revision):
        raise ValueError('invalid wish/revision')
    row=db.execute('SELECT revision FROM wishes WHERE id=?',(wid,)).fetchone()
    if row is None or row[0]!=revision:
        raise ValueError('wish revision conflict')


def remove(db,wid,revision,url,source):
    """Remove exactly one origin; retain historical evidence in the audit."""
    checked_text(source,BASE_TEXT_LIMITS['source'])
    if checked_url(url)!=url:
        raise ValueError('invalid source')
    with transaction(db):
        check_revision(db,wid,revision)
        row=db.execute('SELECT imported_at FROM source_evidence WHERE wish_id=? AND url=? AND source=?',(wid,url,source)).fetchone()
        if row is None:
            raise ValueError('source missing')
        stamp=row[0]
        db.execute('DELETE FROM source_evidence WHERE wish_id=? AND url=? AND source=?',(wid,url,source))
        # The legacy anchor must always identify an extant evidence row.
        anchor=db.execute('SELECT wish_id,source FROM imported_links WHERE url=?',(url,)).fetchone()
        if anchor is None:
            raise ValueError('missing original anchor')
        if tuple(anchor)==(wid,source):
            replacement=db.execute('SELECT wish_id,source,imported_at FROM source_evidence WHERE url=? ORDER BY imported_at,wish_id,source LIMIT 1',(url,)).fetchone()
            if replacement:
                db.execute('UPDATE imported_links SET wish_id=?,source=?,imported_at=? WHERE url=?',(*replacement,url))
            else:
                db.execute('DELETE FROM imported_links WHERE url=?',(url,))
        event=db.execute("""INSERT INTO source_changes(wish_id,url,source,imported_at,action,changed_at)
            VALUES (?,?,?,?,'remove',?)""",(wid,url,source,stamp,int(time.time()))).lastrowid
        db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(wid,))
        return event


def restore(db,wid,revision,event):
    """Restore the latest removed evidence, never move another wish's link."""
    if not valid_int(event,1):
        raise ValueError('invalid removal ID')
    with transaction(db):
        check_revision(db,wid,revision)
        row=db.execute("SELECT * FROM source_changes WHERE id=? AND wish_id=? AND action='remove'",(event,wid)).fetchone()
        if row is None:
            raise ValueError('removal missing')
        url,source,stamp=row['url'],row['source'],row['imported_at']
        last=db.execute('SELECT id FROM source_changes WHERE wish_id=? AND url=? AND source=? ORDER BY id DESC LIMIT 1',(wid,url,source)).fetchone()
        if last[0]!=event or db.execute('SELECT 1 FROM source_evidence WHERE wish_id=? AND url=? AND source=?',(wid,url,source)).fetchone():
            raise ValueError('removal superseded or already restored')
        db.execute('INSERT INTO imported_links(url,wish_id,source,imported_at) VALUES (?,?,?,?) ON CONFLICT(url) DO NOTHING',(url,wid,source,stamp))
        db.execute('INSERT INTO source_evidence(wish_id,url,source,imported_at) VALUES (?,?,?,?)',(wid,url,source,stamp))
        db.execute("""INSERT INTO source_changes(wish_id,url,source,imported_at,action,changed_at,undo_of)
            VALUES (?,?,?,?,'restore',?,?)""",(wid,url,source,stamp,int(time.time()),event))
        db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(wid,))
