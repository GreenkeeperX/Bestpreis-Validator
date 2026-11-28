"""Personal categories, purchase projects and tags. No automatic classification."""
from field_validation import valid_int
from revision_guard import NEXT_REVISION
import time
import unicodedata
from import_journal import transaction

KINDS={'category':'Kategorie','project':'Kaufprojekt','tag':'Tag'}
MAX_LABELS=200
MAX_TAGS=20


def normalized(name):
    if not isinstance(name,str):
        raise ValueError('invalid label')
    name=unicodedata.normalize('NFKC',name).strip()
    if not 1<=len(name)<=80 or any(unicodedata.category(c).startswith('C') for c in name):
        raise ValueError('invalid label name')
    return name,name.casefold()


def init_organization(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE organization_labels(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL CHECK(kind IN ('category','project','tag')),
        name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80),
        name_key TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0 CHECK(revision>=0),
        UNIQUE(kind,name_key), UNIQUE(id,kind))""")
    db.execute("""CREATE TABLE wish_labels(
        wish_id INTEGER NOT NULL REFERENCES wishes(id),
        label_id INTEGER NOT NULL, kind TEXT NOT NULL,
        PRIMARY KEY(wish_id,label_id),
        FOREIGN KEY(label_id,kind) REFERENCES organization_labels(id,kind))""")
    db.execute("CREATE UNIQUE INDEX wish_single_label ON wish_labels(wish_id,kind) WHERE kind IN ('category','project')")
    db.execute("CREATE INDEX wish_labels_filter ON wish_labels(label_id,wish_id)")
    db.execute("""CREATE TABLE organization_changes(
        id INTEGER PRIMARY KEY AUTOINCREMENT, wish_id INTEGER NOT NULL REFERENCES wishes(id),
        label_id INTEGER NOT NULL REFERENCES organization_labels(id),
        action TEXT NOT NULL CHECK(action IN ('add','remove')),
        changed_at INTEGER NOT NULL)""")
    db.execute('CREATE INDEX organization_changes_wish ON organization_changes(wish_id,id DESC)')


def create(db,kind,name):
    if kind not in KINDS:
        raise ValueError('unknown label kind')
    name,key=normalized(name)
    with transaction(db):
        if db.execute('SELECT count(*) FROM organization_labels WHERE kind=?',(kind,)).fetchone()[0]>=MAX_LABELS:
            raise ValueError('label limit')
        return db.execute('INSERT INTO organization_labels(kind,name,name_key) VALUES (?,?,?)',(kind,name,key)).lastrowid


def rename(db,lid,revision,name):
    if not valid_int(lid,1) or not valid_int(revision):
        raise ValueError('invalid selection')
    name,key=normalized(name)
    with transaction(db):
        if db.execute(f'UPDATE organization_labels SET name=?,name_key=?,revision={NEXT_REVISION} WHERE id=? AND revision=?',(name,key,lid,revision)).rowcount!=1:
            raise ValueError('stale label')


def assign(db,wid,revision,category,project,tags):
    if any(not valid_int(x,1) for x in [wid,*tags]) or not valid_int(revision):
        raise ValueError('invalid IDs')
    if len(tags)>MAX_TAGS or len(set(tags))!=len(tags):
        raise ValueError('invalid tags')
    wanted={('tag',x) for x in tags}
    for kind,lid in [('category',category),('project',project)]:
        if lid is not None:
            if not valid_int(lid,1):
                raise ValueError('invalid label')
            wanted.add((kind,lid))
    with transaction(db):
        current=_current(db,wid,revision)
        _validate_labels(db,wanted)
        _apply_assignment(db,wid,current,wanted,int(time.time()))


def _current(db,wid,revision):
    row=db.execute('SELECT revision FROM wishes WHERE id=?',(wid,)).fetchone()
    if row is None or row[0]!=revision:
        raise ValueError('stale wish')
    return {(r[0],r[1]) for r in db.execute('SELECT kind,label_id FROM wish_labels WHERE wish_id=?',(wid,))}


def _validate_labels(db,wanted):
    if sum(kind=='tag' for kind,lid in wanted)>MAX_TAGS:
        raise ValueError('tag limit')
    for kind,lid in wanted:
        if db.execute('SELECT 1 FROM organization_labels WHERE id=? AND kind=?',(lid,kind)).fetchone() is None:
            raise ValueError('label kind mismatch')


def _apply_assignment(db,wid,current,wanted,now):
    if current==wanted:
        return
    for action,items in [('remove',current-wanted),('add',wanted-current)]:
        for kind,lid in sorted(items):
            if action=='remove':
                db.execute('DELETE FROM wish_labels WHERE wish_id=? AND label_id=?',(wid,lid))
            else:
                db.execute('INSERT INTO wish_labels VALUES (?,?,?)',(wid,lid,kind))
            db.execute('INSERT INTO organization_changes(wish_id,label_id,action,changed_at) VALUES (?,?,?,?)',(wid,lid,action,now))
    db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(wid,))


def _plan_bulk(db,selections,category,project,add_tags,remove_tags):
    """Called within one transaction. 'keep' leaves a single label unchanged."""
    if not 1<=len(selections)<=50 or any(not valid_int(w,1) or not valid_int(v) for w,v in selections):
        raise ValueError('invalid selection')
    if len({w for w,v in selections})!=len(selections):
        raise ValueError('duplicate wish')
    for value in (category,project):
        if value!='keep' and value is not None and (not valid_int(value,1)):
            raise ValueError('invalid single label')
    for tags in (add_tags,remove_tags):
        if len(tags)>MAX_LABELS or any(not valid_int(x,1) for x in tags) or len(set(tags))!=len(tags):
            raise ValueError('invalid tags')
    if set(add_tags)&set(remove_tags):
        raise ValueError('contradictory tag operation')
    requested={('tag',x) for x in (*add_tags,*remove_tags)}
    for kind,value in [('category',category),('project',project)]:
        if value!='keep' and value is not None:
            requested.add((kind,value))
    # Validate even removals and requests that would have no effect.
    for kind,lid in requested:
        if db.execute('SELECT 1 FROM organization_labels WHERE id=? AND kind=?',(lid,kind)).fetchone() is None:
            raise ValueError('label kind mismatch')
    rows=[]
    relevant=set(requested)
    for wid,rev in selections:
        current=_current(db,wid,rev)
        wanted=set(current)
        for kind,value in [('category',category),('project',project)]:
            if value!='keep':
                wanted={pair for pair in wanted if pair[0]!=kind}
                if value is not None:
                    wanted.add((kind,value))
        wanted-={('tag',x) for x in remove_tags}
        wanted|={('tag',x) for x in add_tags}
        _validate_labels(db,wanted)
        relevant|=current|wanted
        title=db.execute('SELECT title FROM wishes WHERE id=?',(wid,)).fetchone()[0]
        rows.append((wid,rev,title,tuple(sorted(current)),tuple(sorted(wanted))))
    # Bind names/revisions as well as IDs: renames invalidate a displayed preview.
    label_snapshot=tuple(tuple(db.execute(
        'SELECT id,kind,name,revision FROM organization_labels WHERE id=? AND kind=?',(lid,kind)).fetchone())
        for kind,lid in sorted(relevant))
    return (tuple(rows),label_snapshot)


def preview_bulk(db,selections,category='keep',project='keep',add_tags=(),remove_tags=()):
    """Read-only bounded preview; server must retain it until confirmation."""
    with transaction(db):
        return _plan_bulk(db,selections,category,project,add_tags,remove_tags)


def apply_bulk(db,expected,selections,category='keep',project='keep',add_tags=(),remove_tags=()):
    """Recompute under the writer lock, then apply all or none."""
    with transaction(db):
        actual=_plan_bulk(db,selections,category,project,add_tags,remove_tags)
        if actual!=expected:
            raise ValueError('organization preview changed')
        now=int(time.time())
        for wid,rev,title,before,after in actual[0]:
            _apply_assignment(db,wid,set(before),set(after),now)
        return sum(before!=after for wid,rev,title,before,after in actual[0])


def labels(db):
    return db.execute('SELECT * FROM organization_labels ORDER BY kind,name_key,id').fetchall()


def groups(db,archived=False):
    # Count across the entire active/archive scope, independently of page/filter.
    scope="(w.archived=1 OR COALESCE(l.state,'active')!='active')" if archived else "(w.archived=0 AND COALESCE(l.state,'active')='active')"
    return db.execute(f"""SELECT o.*,count(w.id) AS count FROM organization_labels o
        LEFT JOIN wish_labels a ON a.label_id=o.id
        LEFT JOIN (wishes w LEFT JOIN wish_lifecycle l ON l.wish_id=w.id) ON w.id=a.wish_id AND {scope}
        GROUP BY o.id ORDER BY o.kind,o.name_key,o.id""").fetchall()
