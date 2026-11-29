"""Persistent local import batches. Data and journal progress commit together."""
import hashlib
import hmac
import json
import re
import secrets
import time
from contextlib import contextmanager
from source_links import plan_import, import_rows, import_conflict
from field_validation import valid_int

PAGE=100
MAX_OPEN=4
MAX_BATCHES=30
STATES={'pending':'Offen','new':'Neu','existing':'Vorhanden / zugeordnet','ambiguous':'Mehrdeutig','skipped':'Übersprungen','cancelled':'Abgebrochen'}


def init_journal(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE import_batches(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('open','done','cancelled')),
        source TEXT NOT NULL, total INTEGER NOT NULL, duplicates INTEGER NOT NULL,
        rejected INTEGER NOT NULL, row_count INTEGER NOT NULL CHECK(row_count BETWEEN 1 AND 2000),
        offset INTEGER NOT NULL DEFAULT 0 CHECK(offset>=0 AND offset<=row_count),
        target_id INTEGER REFERENCES wishes(id), target_revision INTEGER,
        preview_key TEXT UNIQUE, preview_hashes TEXT,
        CHECK((target_id IS NULL)=(target_revision IS NULL)),
        CHECK((preview_key IS NULL)=(preview_hashes IS NULL)))""")
    db.execute("""CREATE TABLE import_entries(
        batch_id INTEGER NOT NULL REFERENCES import_batches(id) ON DELETE CASCADE,
        position INTEGER NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL, source TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','new','existing','ambiguous','skipped','cancelled')),
        wish_id INTEGER REFERENCES wishes(id), decided_at INTEGER,
        PRIMARY KEY(batch_id,position), UNIQUE(batch_id,url))""")


@contextmanager
def transaction(db):
    db.execute('BEGIN IMMEDIATE')
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def validate_stats(total,duplicates,rejected,row_count):
    if (not valid_int(row_count,1,2000) or not valid_int(total,1,2000)
            or not valid_int(duplicates,0,2000) or not valid_int(rejected,0,2000)
            or total!=row_count+duplicates+rejected):
        raise ValueError('inconsistent import counters')


def inspect_progress(db,bid=None):
    """Structural journal invariants, separate from scalar package diagnosis."""
    if db.execute("""SELECT 1 FROM import_batches b WHERE (? IS NULL OR b.id=?) AND (
        b.row_count!=(SELECT count(*) FROM import_entries e WHERE e.batch_id=b.id)
        OR b.offset!=(SELECT count(*) FROM import_entries e WHERE e.batch_id=b.id AND e.status!='pending')
        OR (b.status='open')!=(b.offset<b.row_count)
        OR (b.status='cancelled')!=EXISTS(SELECT 1 FROM import_entries e WHERE e.batch_id=b.id AND e.status='cancelled')
        OR (b.target_id IS NOT NULL AND b.row_count>?)
        OR EXISTS(SELECT 1 FROM import_entries e WHERE e.batch_id=b.id AND
            (typeof(e.position)!='integer' OR e.position<0 OR e.position>=b.row_count
             OR (e.position<b.offset)=(e.status='pending')
             OR (e.status IN ('new','existing'))!=(e.wish_id IS NOT NULL)
             OR (e.status='pending')!=(e.decided_at IS NULL)
             OR (b.target_id IS NOT NULL AND (e.status IN ('new','ambiguous')
                    OR (e.status='existing' AND e.wish_id!=b.target_id)))
             OR (e.status='cancelled' AND EXISTS(SELECT 1 FROM import_entries later
                    WHERE later.batch_id=e.batch_id AND later.position>e.position
                    AND later.status!='cancelled'))))) LIMIT 1""",(bid,bid,PAGE)).fetchone():
        raise ValueError('inconsistent import journal')


def checked_preview_hashes(raw,n):
    # Preview tokens are transient, not personal package data. A malformed
    # stored hash list may never authorize any wish/source write.
    if not isinstance(raw,str) or len(raw)>PAGE*70+2:
        raise ValueError('invalid import preview')
    try:
        values=json.loads(raw)
    except (ValueError,RecursionError):
        raise ValueError('invalid import preview') from None
    if not isinstance(values,list) or len(values)!=n or any(
            not isinstance(v,str) or not re.fullmatch(r'[0-9a-f]{64}',v) for v in values):
        raise ValueError('invalid import preview')
    return values


def create(db,rows,stats,target):
    if not db.in_transaction:
        raise ValueError('journal transaction required')
    if not 1<=len(rows)<=2000 or (target is not None and len(rows)>PAGE):
        raise ValueError('invalid journal length')
    if not isinstance(stats,dict) or set(stats)!={'total','duplicates','rejected'}:
        raise ValueError('invalid import counters')
    validate_stats(stats['total'],stats['duplicates'],stats['rejected'],len(rows))
    if db.execute("SELECT count(*) FROM import_batches WHERE status='open'").fetchone()[0]>=MAX_OPEN:
        raise ValueError('four open imports; resume or cancel one')
    if db.execute('SELECT count(*) FROM import_batches').fetchone()[0]>=MAX_BATCHES:
        raise ValueError('journal full; remove finished imports explicitly')
    # Validate each page and global URL uniqueness before writing any rows.
    for off in range(0,len(rows),PAGE):
        plan_import(db,rows[off:off+PAGE],target)
    if len({r[0] for r in rows})!=len(rows):
        raise ValueError('duplicate import row across pages')
    now=int(time.time())
    tid,rev=target or (None,None)
    bid=db.execute("""INSERT INTO import_batches(created_at,updated_at,status,source,total,duplicates,rejected,row_count,target_id,target_revision)
        VALUES (?,?,'open',?,?,?,?,?,?,?)""",(now,now,rows[0][2],stats['total'],stats['duplicates'],stats['rejected'],len(rows),tid,rev)).lastrowid
    db.executemany('INSERT INTO import_entries(batch_id,position,url,title,source) VALUES (?,?,?,?,?)',
                   ((bid,i,*r) for i,r in enumerate(rows)))
    return bid


def batch(db,bid):
    if not valid_int(bid,1):
        raise ValueError('invalid selection')
    row=db.execute('SELECT * FROM import_batches WHERE id=?',(bid,)).fetchone()
    if row is None:
        raise ValueError('unknown import')
    return row


def counts(db,bid):
    values={r[0]:r[1] for r in db.execute('SELECT status,count(*) FROM import_entries WHERE batch_id=? GROUP BY status',(bid,))}
    return {s:values.get(s,0) for s in STATES}


def target_of(b):
    return (b['target_id'],b['target_revision']) if b['target_id'] is not None else None


def page_rows(db,b):
    return [tuple(r) for r in db.execute('SELECT url,title,source FROM import_entries WHERE batch_id=? AND position>=? ORDER BY position LIMIT ?',(b['id'],b['offset'],PAGE))]


def hash_plan(owners):
    return hashlib.sha256(json.dumps(owners,ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()


def scoped_preview_key(key,scope):
    # The database stores only a session-bound lookup digest. The session
    # scope is supplied by the server, never by a request field.
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{32}',key):
        return None
    if not isinstance(scope,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',scope):
        raise ValueError('invalid import preview scope')
    return hmac.new(scope.encode('ascii'),b'bpv-import-preview-v1:'+key.encode('ascii'),hashlib.sha256).hexdigest()


def preview(db,bid,*,scope):
    b=batch(db,bid)
    if b['status']!='open':
        raise ValueError('import not open')
    inspect_progress(db,bid)
    rows=page_rows(db,b)
    plan=plan_import(db,rows,target_of(b))
    key=secrets.token_urlsafe(24)
    db.execute('UPDATE import_batches SET preview_key=?,preview_hashes=? WHERE id=?',
               (scoped_preview_key(key,scope),json.dumps([hash_plan(o) for o in plan]),bid))
    return b,rows,plan,key,counts(db,bid)


def apply(db,key,action,picked,*,scope):
    """Caller owns transaction. Return (batch id, notice, conflict).
    A stale selected row never mutates wishes or progress.
    """
    lookup=scoped_preview_key(key,scope)
    b=db.execute("SELECT * FROM import_batches WHERE preview_key=? AND status='open'",(lookup,)).fetchone()
    if b is None:
        return None,'Vorschau abgelaufen oder bereits verwendet',True
    bid=b['id']
    inspect_progress(db,bid)
    rows=page_rows(db,b)
    n=len(rows)
    if action=='cancel':
        cancel(db,bid)
        return bid,'Rest abgebrochen. Bereits bestätigte Seiten bleiben erhalten.',False
    if action not in ('all','selected','skip'):
        raise ValueError('unknown import action')
    if action in ('all','selected'):
        if len(set(picked))!=len(picked) or any(type(i) is not int or not 0<=i<n for i in picked):
            raise ValueError('invalid selection')
        if action=='selected' and not picked:
            raise ValueError('empty selection')
    indices=sorted(picked) if action=='selected' else list(range(n)) if action=='all' else []
    chosen=[rows[i] for i in indices]
    target=target_of(b)
    now=int(time.time())
    outcomes={}
    if chosen:
        expected=checked_preview_hashes(b['preview_hashes'],n)
        try:
            current=plan_import(db,chosen,target)
        except ValueError:
            db.execute('UPDATE import_batches SET preview_key=NULL,preview_hashes=NULL WHERE id=?',(bid,))
            return bid,'Vorhaben geändert. Bitte erneut prüfen oder Rest abbrechen.',True
        if any(hash_plan(o)!=expected[i] for i,o in zip(indices,current)):
            db.execute('UPDATE import_batches SET preview_key=NULL,preview_hashes=NULL WHERE id=?',(bid,))
            return bid,'Zuordnung geändert. Bitte neue Vorschau ausdrücklich bestätigen.',True
        import_rows(db,chosen,target=target,expected=current,managed=True)
        for i,owners in zip(indices,current):
            if target is not None:
                outcomes[i]=('existing',target[0])
            elif import_conflict(owners):
                outcomes[i]=('ambiguous',None)
            elif owners:
                outcomes[i]=('existing',owners[0][0])
            else:
                wid=db.execute('SELECT wish_id FROM imported_links WHERE url=?',(rows[i][0],)).fetchone()[0]
                outcomes[i]=('new',wid)
    for i in range(n):
        status,wid=outcomes.get(i,('skipped',None))
        cur=db.execute("""UPDATE import_entries SET status=?,wish_id=?,decided_at=?
            WHERE batch_id=? AND position=? AND status='pending'""",(status,wid,now,bid,b['offset']+i))
        if cur.rowcount!=1:
            raise ValueError('journal row conflict')
    offset=b['offset']+n
    db.execute("""UPDATE import_batches SET offset=?,status=?,updated_at=?,preview_key=NULL,preview_hashes=NULL
        WHERE id=?""",(offset,'done' if offset==b['row_count'] else 'open',now,bid))
    new=sum(s=='new' for s,w in outcomes.values())
    ambiguous=sum(s=='ambiguous' for s,w in outcomes.values())
    return bid,f'{new} neu, {len(outcomes)-new} ohne neues Vorhaben (davon {ambiguous} mehrdeutig übersprungen). {n-len(outcomes)} nicht ausgewählt.',False


def cancel(db,bid):
    b=batch(db,bid)
    if b['status']!='open':
        raise ValueError('import not open')
    inspect_progress(db,bid)
    now=int(time.time())
    db.execute("UPDATE import_entries SET status='cancelled',decided_at=? WHERE batch_id=? AND status='pending'",(now,bid))
    db.execute("""UPDATE import_batches SET status='cancelled',offset=row_count,updated_at=?,preview_key=NULL,preview_hashes=NULL
        WHERE id=?""",(now,bid))


def forget(db,bid):
    if not valid_int(bid,1):
        raise ValueError('invalid selection')
    if db.execute("DELETE FROM import_batches WHERE id=? AND status!='open'",(bid,)).rowcount!=1:
        raise ValueError('only finished imports may be removed')
