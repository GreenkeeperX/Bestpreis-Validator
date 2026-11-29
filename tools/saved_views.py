"""Bounded personal view presets. No executable or external URL state."""
from field_validation import valid_int
from revision_guard import NEXT_REVISION
import json
import unicodedata
from import_journal import transaction
from list_import import unique_object

TABLES={'saved_views'}
MAX_VIEWS=50
MAX_STATE=8192
COLUMNS=('title','category','project','intent','state','priority','price','target','reviewed','reminder')
DEFAULT={'archived':'0','review':'0','q':'','intent':'','sort':'id','dir':'desc','state':'',
         'category':'','project':'','tag':'','reminder':'','group':'','columns':'','collapsed':''}


def init_views(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE saved_views(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80),
        name_key TEXT NOT NULL UNIQUE,
        view_state TEXT NOT NULL CHECK(length(view_state) BETWEEN 1 AND 8192),
        revision INTEGER NOT NULL DEFAULT 0 CHECK(revision>=0))""")


def normalized_name(value):
    if not isinstance(value,str):
        raise ValueError('invalid view name')
    value=unicodedata.normalize('NFKC',value).strip()
    if not 1<=len(value)<=80 or any(unicodedata.category(c).startswith('C') for c in value):
        raise ValueError('invalid view name')
    return value,value.casefold()


def label_id(value):
    if not isinstance(value,str) or not value.isascii() or not value.isdecimal() or len(value)>19 or not 1<=int(value)<=2**63-1 or str(int(value))!=value:
        raise ValueError('invalid label id')
    return int(value)


def checked_state(state,db=None):
    if not isinstance(state,dict) or set(state)!=set(DEFAULT) or any(not isinstance(v,str) for v in state.values()):
        raise ValueError('invalid view state')
    out=dict(state)
    for key,choices in {
        'archived':('0','1'),'review':('0','1'),'intent':('','must','want','maybe','observe'),
        'sort':('id','research',*COLUMNS),'dir':('asc','desc'),
        'state':('','active','deferred','done','discarded','archived'),
        'reminder':('','due','future','none'),'group':('','category','project')
    }.items():
        if out[key] not in choices:
            raise ValueError('invalid view option')
    if len(out['q'])>200 or '\x00' in out['q']:
        raise ValueError('invalid search')
    out['q'].encode('utf-8')
    for kind in ('category','project','tag'):
        value=out[kind]
        if not value or (kind!='tag' and value=='none'):
            continue
        lid=label_id(value)
        if db is not None and not db.execute('SELECT 1 FROM organization_labels WHERE id=? AND kind=?',(lid,kind)).fetchone():
            raise ValueError('unknown view label')
    if out['columns']:
        keys=out['columns'].split(',')
        if 'title' not in keys or len(set(keys))!=len(keys) or any(k not in COLUMNS for k in keys):
            raise ValueError('invalid columns')
        out['columns']=','.join(k for k in COLUMNS if k in keys)
    collapsed=out['collapsed'].split(',') if out['collapsed'] else []
    if len(collapsed)>201 or len(set(collapsed))!=len(collapsed) or (collapsed and not out['group']):
        raise ValueError('invalid collapsed groups')
    for value in collapsed:
        if value=='none':
            continue
        lid=label_id(value)
        if db is not None and not db.execute('SELECT 1 FROM organization_labels WHERE id=? AND kind=?',(lid,out['group'])).fetchone():
            raise ValueError('unknown collapsed group')
    out['collapsed']=','.join(sorted(collapsed,key=lambda v:(v=='none',0 if v=='none' else int(v))))
    return out


def encode_state(state,db=None):
    raw=json.dumps(checked_state(state,db),ensure_ascii=False,sort_keys=True,separators=(',',':'))
    if len(raw.encode('utf-8'))>MAX_STATE:
        raise ValueError('view size limit')
    return raw


def decode_state(raw,db=None):
    if not isinstance(raw,str) or len(raw.encode('utf-8'))>MAX_STATE:
        raise ValueError('invalid view state')
    state=json.loads(raw,object_pairs_hook=unique_object)
    if encode_state(state,db)!=raw:
        raise ValueError('noncanonical view state')
    return state


def save(db,name,state):
    name,key=normalized_name(name)
    with transaction(db):
        raw=encode_state(state,db)
        if db.execute('SELECT count(*) FROM saved_views').fetchone()[0]>=MAX_VIEWS:
            raise ValueError('view limit')
        return db.execute('INSERT INTO saved_views(name,name_key,view_state) VALUES(?,?,?)',(name,key,raw)).lastrowid


def update(db,vid,revision,name,state):
    if not valid_int(vid,1) or not valid_int(revision):
        raise ValueError('invalid selection')
    name,key=normalized_name(name)
    with transaction(db):
        raw=encode_state(state,db)
        if db.execute(f'UPDATE saved_views SET name=?,name_key=?,view_state=?,revision={NEXT_REVISION} WHERE id=? AND revision=?',(name,key,raw,vid,revision)).rowcount!=1:
            raise ValueError('stale view')


def remove(db,vid,revision):
    if not valid_int(vid,1) or not valid_int(revision):
        raise ValueError('invalid selection')
    with transaction(db):
        if db.execute('DELETE FROM saved_views WHERE id=? AND revision=?',(vid,revision)).rowcount!=1:
            raise ValueError('stale view')


def inspect_views(db):
    if db.execute('SELECT count(*) FROM saved_views').fetchone()[0]>MAX_VIEWS:
        raise ValueError('view limit')
    for name,key,raw in db.execute('SELECT name,name_key,view_state FROM saved_views'):
        if normalized_name(name)!=(name,key):
            raise ValueError('invalid view name')
        decode_state(raw,db)
