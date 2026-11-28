"""Personal categories, purchase projects and tags. No automatic classification."""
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
    name,key=normalized(name)
    with transaction(db):
        if db.execute('UPDATE organization_labels SET name=?,name_key=?,revision=revision+1 WHERE id=? AND revision=?',(name,key,lid,revision)).rowcount!=1:
            raise ValueError('stale label')


def assign(db,wid,revision,category,project,tags):
    if any(type(x) is not int or x<=0 for x in [wid,*tags]) or type(revision) is not int or revision<0:
        raise ValueError('invalid IDs')
    if len(tags)>MAX_TAGS or len(set(tags))!=len(tags):
        raise ValueError('invalid tags')
    wanted={('tag',x) for x in tags}
    for kind,lid in [('category',category),('project',project)]:
        if lid is not None:
            if type(lid) is not int or lid<=0:
                raise ValueError('invalid label')
            wanted.add((kind,lid))
    with transaction(db):
        row=db.execute('SELECT revision FROM wishes WHERE id=?',(wid,)).fetchone()
        if row is None or row[0]!=revision:
            raise ValueError('stale wish')
        for kind,lid in wanted:
            if db.execute('SELECT 1 FROM organization_labels WHERE id=? AND kind=?',(lid,kind)).fetchone() is None:
                raise ValueError('label kind mismatch')
        current={(r[0],r[1]) for r in db.execute('SELECT kind,label_id FROM wish_labels WHERE wish_id=?',(wid,))}
        if current==wanted:
            return
        now=int(time.time())
        for action,items in [('remove',current-wanted),('add',wanted-current)]:
            for kind,lid in sorted(items):
                if action=='remove':
                    db.execute('DELETE FROM wish_labels WHERE wish_id=? AND label_id=?',(wid,lid))
                else:
                    db.execute('INSERT INTO wish_labels VALUES (?,?,?)',(wid,lid,kind))
                db.execute('INSERT INTO organization_changes(wish_id,label_id,action,changed_at) VALUES (?,?,?,?)',(wid,lid,action,now))
        db.execute('UPDATE wishes SET revision=revision+1 WHERE id=?',(wid,))


def labels(db):
    return db.execute('SELECT * FROM organization_labels ORDER BY kind,name_key,id').fetchall()


def groups(db,archived=False):
    # Count across the entire active/archive scope, independently of page/filter.
    scope="(w.archived=1 OR COALESCE(l.state,'active')!='active')" if archived else "(w.archived=0 AND COALESCE(l.state,'active')='active')"
    return db.execute(f"""SELECT o.*,count(w.id) AS count FROM organization_labels o
        LEFT JOIN wish_labels a ON a.label_id=o.id
        LEFT JOIN (wishes w LEFT JOIN wish_lifecycle l ON l.wish_id=w.id) ON w.id=a.wish_id AND {scope}
        GROUP BY o.id ORDER BY o.kind,o.name_key,o.id""").fetchall()
