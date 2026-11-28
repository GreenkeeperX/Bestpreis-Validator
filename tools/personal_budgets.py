"""Explicit EUR planning limits. Independent dimensions; no spending transactions."""
from datetime import date
from import_journal import transaction
from saved_views import label_id
from purchase_planning import MAX_UNIT_CENTS, _scope

TABLES={'personal_budgets'}
KINDS=('month','category','project')
MAX_BUDGETS=600
PAGE=50


def validate(kind,key,amount,db=None):
    if kind not in KINDS or not isinstance(key,str):
        raise ValueError('invalid budget scope')
    if kind=='month':
        if len(key)!=7 or date.fromisoformat(key+'-01').isoformat()[:7]!=key:
            raise ValueError('invalid month')
    else:
        lid=label_id(key)
        if db is not None and not db.execute('SELECT 1 FROM organization_labels WHERE id=? AND kind=?',(lid,kind)).fetchone():
            raise ValueError('unknown budget label')
    if type(amount) is not int or not 0<=amount<=MAX_UNIT_CENTS:
        raise ValueError('invalid budget amount')


def init_budgets(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE personal_budgets(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL CHECK(kind IN ('month','category','project')),
        scope_key TEXT NOT NULL CHECK(length(scope_key) BETWEEN 1 AND 19),
        budget_cents INTEGER NOT NULL CHECK(budget_cents BETWEEN 0 AND 99999999999),
        revision INTEGER NOT NULL DEFAULT 0 CHECK(revision>=0),
        UNIQUE(kind,scope_key))""")


def create(db,kind,key,amount):
    with transaction(db):
        validate(kind,key,amount,db)
        if db.execute('SELECT count(*) FROM personal_budgets').fetchone()[0]>=MAX_BUDGETS:
            raise ValueError('budget limit')
        return db.execute('INSERT INTO personal_budgets(kind,scope_key,budget_cents) VALUES(?,?,?)',(kind,key,amount)).lastrowid


def update(db,bid,revision,amount):
    with transaction(db):
        row=db.execute('SELECT * FROM personal_budgets WHERE id=? AND revision=?',(bid,revision)).fetchone()
        if row is None:
            raise ValueError('stale budget')
        validate(row['kind'],row['scope_key'],amount,db)
        if amount!=row['budget_cents']:
            db.execute('UPDATE personal_budgets SET budget_cents=?,revision=revision+1 WHERE id=?',(amount,bid))


def remove(db,bid,revision):
    with transaction(db):
        if db.execute('DELETE FROM personal_budgets WHERE id=? AND revision=?',(bid,revision)).rowcount!=1:
            raise ValueError('stale budget')


def inspect_budgets(db):
    if db.execute('SELECT count(*) FROM personal_budgets').fetchone()[0]>MAX_BUDGETS:
        raise ValueError('budget limit')
    for kind,key,amount in db.execute('SELECT kind,scope_key,budget_cents FROM personal_budgets'):
        validate(kind,key,amount,db)


def comparison(db,kind,*,include_deferred=False,offset=0):
    """Page of explicit budgets; all active plans streamed once for this page.
    Flexible month exposures are possibilities, never booked to each month.
    """
    if kind not in KINDS or type(offset) is not int or offset<0:
        raise ValueError('invalid budget query')
    rows=db.execute("""SELECT b.*,COALESCE(o.name,b.scope_key) AS label
        FROM personal_budgets b LEFT JOIN organization_labels o
        ON b.kind=o.kind AND b.scope_key=CAST(o.id AS TEXT)
        WHERE b.kind=? ORDER BY COALESCE(o.name_key,b.scope_key),b.id LIMIT 51 OFFSET ?""",(kind,offset)).fetchall()
    result=[]
    for row in rows[:PAGE]:
        result.append(dict(row)|{'count':0,'known':0,'unknown':0,'known_cents':0,
                                 'flexible_count':0,'flexible_unknown':0,'flexible_cents':0})
    by_key={row['scope_key']:row for row in result}
    undated={'count':0,'unknown':0,'known_cents':0}
    where,args=_scope(include_deferred,None,None)
    join='' if kind=='month' else f" LEFT JOIN wish_labels x ON x.wish_id=w.id AND x.kind='{kind}'"
    key='NULL' if kind=='month' else 'x.label_id'
    for start,end,lid,cost in db.execute(f"""SELECT p.planned_start,p.planned_end,{key},
        p.quantity*p.unit_estimate_cents FROM purchase_plans p JOIN wishes w ON w.id=p.wish_id
        LEFT JOIN wish_lifecycle l ON l.wish_id=w.id{join} WHERE {where}""",args):
        if kind=='month':
            if start is None:
                undated['count']+=1
                undated['unknown']+=cost is None
                undated['known_cents']+=cost or 0
                continue
            first,last=start[:7],(end or start)[:7]
            if first!=last:
                for month,row in by_key.items():
                    if first<=month<=last:
                        row['flexible_count']+=1
                        row['flexible_unknown']+=cost is None
                        row['flexible_cents']+=cost or 0
                continue
            row=by_key.get(first)
        else:
            row=by_key.get(str(lid))
        if row is not None:
            row['count']+=1
            row['known']+=cost is not None
            row['unknown']+=cost is None
            row['known_cents']+=cost or 0
    for row in result:
        row['remaining_known']=row['budget_cents']-row['known_cents']
        row['status']='exceeded' if row['remaining_known']<0 else 'incomplete' if row['unknown'] or row['flexible_count'] or (kind=='month' and undated['count']) else 'within_known'
        if not row['known'] and row['unknown']:
            row['known_cents']=None
        if row['flexible_count'] and row['flexible_count']==row['flexible_unknown']:
            row['flexible_cents']=None
    return {'budgets':result,'more':len(rows)>PAGE,'undated':undated}
