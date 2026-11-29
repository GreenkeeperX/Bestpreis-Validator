"""Versioned, additive source evidence and explicit wish assignment (offline)."""
from revision_guard import NEXT_REVISION
from urllib.parse import urlsplit
from field_validation import BASE_TEXT_LIMITS, checked_text, valid_int


def checked_url(raw):
    if not isinstance(raw,str):
        raise ValueError('Ungültige URL')
    raw = checked_text(raw.strip(),BASE_TEXT_LIMITS['url'])
    if any(c.isspace() or ord(c)<32 or ord(c)==127 or c=='\\' for c in raw):
        raise ValueError('Ungültige URL')
    p = urlsplit(raw)
    if p.scheme not in ('https','http') or not p.hostname or p.username is not None or p.password is not None:
        raise ValueError('Nur HTTP(S)-Produktlinks ohne Zugangsdaten')
    _ = p.port  # Reject invalid/out-of-range ports.
    # No aggressive normalization: query, fragment, variant selectors may matter.
    return raw


def init_sources(db, *, managed=False):
    """Initialize component within a caller transaction, or atomically on its own."""
    if managed:
        if not db.in_transaction:
            raise ValueError('migration transaction required')
        return _init_sources(db)
    try:
        db.execute('BEGIN IMMEDIATE')
        _init_sources(db)
        db.commit()
    except BaseException:
        db.rollback()
        raise


def _init_sources(db):
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    component={'source_component','source_evidence'}
    if tables & component:
        if not component <= tables or [tuple(r) for r in db.execute('SELECT id,version FROM source_component')] != [(1,1)]:
            raise ValueError('incomplete or unsupported source component')
    else:
        db.execute('CREATE TABLE source_component(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL)')
        db.execute("""CREATE TABLE source_evidence(
            wish_id INTEGER NOT NULL REFERENCES wishes(id),
            url TEXT NOT NULL REFERENCES imported_links(url),
            source TEXT NOT NULL, imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(wish_id,url,source))""")
        db.execute('CREATE INDEX source_evidence_url ON source_evidence(url,wish_id)')
        db.execute('INSERT INTO source_evidence SELECT wish_id,url,source,imported_at FROM imported_links')
        db.execute('INSERT INTO source_component VALUES(1,1)')


def _identity_conflicts(db, rows):
    """Find conservative changed-URL conflict hints, never identity matches.

    Stream only relevant removal/inactive evidence once per portal page.
    Full URL identity and existing source-label semantics remain unchanged.
    """
    # Local import avoids the dependency cycle with portal_links.checked_url.
    from portal_links import product_key
    keys={product_key(url) for url,_,_ in rows}-{None}
    if not keys:
        return {}
    result={}
    for row in db.execute("""SELECT c.url,c.source,w.id,w.revision,w.title,w.archived,
        EXISTS(SELECT 1 FROM source_evidence e WHERE e.wish_id=c.wish_id AND e.url=c.url)
        FROM source_changes c JOIN wishes w ON w.id=c.wish_id
        WHERE c.action='remove'
        AND NOT EXISTS(SELECT 1 FROM source_changes n WHERE n.wish_id=c.wish_id
            AND n.url=c.url AND n.source=c.source AND n.id>c.id)
        AND NOT EXISTS(SELECT 1 FROM source_evidence e WHERE e.wish_id=c.wish_id
            AND e.url=c.url AND e.source=c.source)"""):
        old_url,origin,wid,rev,title,archived,has_other=row
        key=product_key(old_url)
        if key in keys:
            result.setdefault(key,[]).append((old_url,origin,has_other,(wid,rev,title,archived,'removed_identity')))
    for row in db.execute("""SELECT DISTINCT e.url,w.id,w.revision,w.title,w.archived
        FROM source_evidence e JOIN wishes w ON w.id=e.wish_id
        LEFT JOIN wish_lifecycle l ON l.wish_id=w.id
        WHERE w.archived=1 OR COALESCE(l.state,'active')!='active'"""):
        old_url,wid,rev,title,archived=row
        key=product_key(old_url)
        if key in keys:
            result.setdefault(key,[]).append((old_url,None,False,(wid,rev,title,archived,'inactive_identity')))
    return result


def plan_import(db, rows, target=None):
    """Read-only preview. Owners and revisions are rechecked under the write lock."""
    if not 1<=len(rows)<=100:
        raise ValueError('invalid import length')
    if target is not None:
        wid, rev=target
        if not valid_int(wid,1) or not valid_int(rev):
            raise ValueError('invalid import target')
        row=db.execute('SELECT revision FROM wishes WHERE id=?',(wid,)).fetchone()
        if row is None or row[0]!=rev:
            raise ValueError('wish missing or revision conflict')
    seen=set()
    for url,title,source in rows:
        if checked_url(url)!=url or url in seen:
            raise ValueError('invalid or duplicate import row')
        checked_text(title,BASE_TEXT_LIMITS['title'])
        checked_text(source,BASE_TEXT_LIMITS['source'])
        seen.add(url)
    from portal_links import product_key
    identity_conflicts=_identity_conflicts(db,rows)
    plan=[]
    for url,title,source in rows:
        owners=tuple(tuple(r) for r in db.execute("""SELECT DISTINCT w.id,w.revision,w.title,w.archived,
            COALESCE(l.state,'active') FROM source_evidence e JOIN wishes w ON w.id=e.wish_id
            LEFT JOIN wish_lifecycle l ON l.wish_id=w.id WHERE e.url=? ORDER BY w.id""",(url,)))
        # Include unresolved removals in the preview snapshot, not as active owners.
        removed=tuple(tuple(r) for r in db.execute("""SELECT DISTINCT w.id,w.revision,w.title,w.archived,'removed'
            FROM source_changes c JOIN wishes w ON w.id=c.wish_id
            WHERE c.url=? AND c.action='remove'
            AND NOT EXISTS(SELECT 1 FROM source_changes n WHERE n.wish_id=c.wish_id AND n.url=c.url
                AND n.source=c.source AND n.id>c.id)
            AND NOT EXISTS(SELECT 1 FROM source_evidence e WHERE e.wish_id=c.wish_id AND e.url=c.url AND e.source=c.source)
            AND (c.source=? OR NOT EXISTS(SELECT 1 FROM source_evidence e WHERE e.wish_id=c.wish_id AND e.url=c.url))
            ORDER BY w.id""",(url,source)))
        # Changed URL: preserve explicit removals and inactive wish decisions.
        # A current exact owner is already known; inactive identity alone must
        # not block reimport of that same wish. An explicitly re-added origin
        # on the new URL is also not an unresolved conflict for that origin.
        exact_ids={o[0] for o in owners}
        exact_origin_ids={r[0] for r in db.execute(
            'SELECT wish_id FROM source_evidence WHERE url=? AND source=?',(url,source)
        )} if owners else set()
        hints=set()
        for old_url,origin,has_other,hint in identity_conflicts.get(product_key(url),()):
            if old_url==url:
                continue
            if hint[4]=='removed_identity':
                if (origin==source or not has_other) and hint[0] not in exact_origin_ids:
                    hints.add(hint)
            elif hint[0] not in exact_ids:
                hints.add(hint)
        plan.append(owners+removed+tuple(sorted(hints)))
    return tuple(plan)


def import_conflict(owners):
    return len(owners)>1 or any(o[4] in ('removed','removed_identity','inactive_identity') for o in owners)


def import_rows(db, rows, *, target=None, expected=None, managed=False):
    """Return (new wishes, rows without a new wish). Never change personal fields.

    Unknown URL without removal history: new wish unless explicitly assigned.
    Removed origin: skip unless explicitly assigned. Known unique URL: retain
    its owner, append source evidence. Multiple owners: no implicit assignment.
    Explicit target can share a URL without merging or moving existing wishes.
    """
    if managed:
        if not db.in_transaction:
            raise ValueError('import transaction required')
        return _import_rows(db,rows,target,expected)
    try:
        db.execute('BEGIN IMMEDIATE')
        result=_import_rows(db,rows,target,expected)
        db.commit()
        return result
    except BaseException:
        db.rollback()
        raise


def _import_rows(db,rows,target,expected):
    new=existing=0
    changed=set()
    actual=plan_import(db,rows,target)
    if expected is not None and actual!=expected:
        raise ValueError('import preview changed')
    for (url,title,source),owners in zip(rows,actual):
        if target is not None:
            wid=target[0]
            existing+=1
        elif import_conflict(owners):
            existing+=1
            continue
        elif owners:
            wid=owners[0][0]
            existing+=1
        else:
            wid=db.execute("INSERT INTO wishes(title,intent,research) VALUES (?,'maybe','idea')",(title,)).lastrowid
            new+=1
        legacy=db.execute('INSERT INTO imported_links(url,wish_id,source) VALUES (?,?,?) ON CONFLICT(url) DO NOTHING',(url,wid,source))
        if legacy.rowcount:
            # Copy the exact timestamp even across a clock-second boundary.
            cur=db.execute('INSERT INTO source_evidence SELECT wish_id,url,source,imported_at FROM imported_links WHERE url=?',(url,))
        else:
            cur=db.execute('INSERT INTO source_evidence(wish_id,url,source) VALUES (?,?,?) ON CONFLICT(wish_id,url,source) DO NOTHING',(wid,url,source))
        if cur.rowcount and (target is not None or owners):
            changed.add(wid)
    for wid in changed:
        db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(wid,))
    return new,existing
