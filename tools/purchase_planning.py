"""Personal purchase estimates, independent of target price and review dates."""
from field_validation import valid_int
from revision_guard import NEXT_REVISION
from itertools import groupby
from review_reminders import parse_date
from import_journal import transaction

TABLES={'purchase_plans'}
MAX_QUANTITY=10000
MAX_UNIT_CENTS=99_999_999_999
URGENCY={1:'Flexibel',2:'Zeitnah',3:'Dringend'}


def validate(start,end,quantity,urgency,unit):
    for value in (start,end):
        if value is not None and parse_date(value) is None:
            raise ValueError('empty planning date')
    if end is not None and (start is None or end<start):
        raise ValueError('invalid purchase period')
    for value,low,high in ((quantity,1,MAX_QUANTITY),(urgency,1,3),(unit,0,MAX_UNIT_CENTS)):
        if value is not None and (type(value) is not int or not low<=value<=high):
            raise ValueError('invalid planning value')
    return (start,end,quantity,urgency,unit)


def init_planning(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE purchase_plans(
        wish_id INTEGER PRIMARY KEY REFERENCES wishes(id),
        planned_start TEXT CHECK(planned_start IS NULL OR length(planned_start)=10),
        planned_end TEXT CHECK(planned_end IS NULL OR (length(planned_end)=10 AND planned_start IS NOT NULL AND planned_end>=planned_start)),
        quantity INTEGER CHECK(quantity BETWEEN 1 AND 10000),
        urgency INTEGER CHECK(urgency BETWEEN 1 AND 3),
        unit_estimate_cents INTEGER CHECK(unit_estimate_cents BETWEEN 0 AND 99999999999),
        CHECK(planned_start IS NOT NULL OR quantity IS NOT NULL OR urgency IS NOT NULL OR unit_estimate_cents IS NOT NULL))""")
    db.execute('CREATE INDEX purchase_plans_start ON purchase_plans(planned_start,wish_id)')


def set_plan(db,wid,revision,start=None,end=None,quantity=None,urgency=None,unit=None):
    wanted=validate(start,end,quantity,urgency,unit)
    if not valid_int(wid,1) or not valid_int(revision):
        raise ValueError('invalid wish selection')
    with transaction(db):
        row=db.execute('SELECT revision FROM wishes WHERE id=?',(wid,)).fetchone()
        if row is None or row[0]!=revision:
            raise ValueError('stale wish')
        old=db.execute('SELECT planned_start,planned_end,quantity,urgency,unit_estimate_cents FROM purchase_plans WHERE wish_id=?',(wid,)).fetchone()
        if wanted==(tuple(old) if old else (None,)*5):
            return
        if all(x is None for x in wanted):
            db.execute('DELETE FROM purchase_plans WHERE wish_id=?',(wid,))
        else:
            db.execute("""INSERT INTO purchase_plans VALUES(?,?,?,?,?,?)
                ON CONFLICT(wish_id) DO UPDATE SET planned_start=excluded.planned_start,planned_end=excluded.planned_end,
                quantity=excluded.quantity,urgency=excluded.urgency,unit_estimate_cents=excluded.unit_estimate_cents""",(wid,*wanted))
        db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(wid,))


def inspect_plans(db):
    for row in db.execute('SELECT planned_start,planned_end,quantity,urgency,unit_estimate_cents FROM purchase_plans'):
        validate(*row)


def _scope(include_deferred,period_start,period_end,intent=''):
    for bound in (period_start,period_end):
        if bound is not None and parse_date(bound) is None:
            raise ValueError('empty filter date')
    if period_start is not None and period_end is not None and period_start>period_end:
        raise ValueError('invalid filter period')
    if intent not in ('','must','want','maybe','observe'):
        raise ValueError('invalid intent')
    scope="('active','deferred')" if include_deferred else "('active')"
    conditions=["w.archived=0",f"COALESCE(l.state,'active') IN {scope}"]
    args=[]
    if period_start:
        conditions.append('COALESCE(p.planned_end,p.planned_start)>=?')
        args.append(period_start)
    if period_end:
        conditions.append('p.planned_start<=?')
        args.append(period_end)
    if intent:
        conditions.append('w.intent=?')
        args.append(intent)
    return ' AND '.join(conditions),args


# A plan quantity means the total desired amount over the lifetime of this
# wish, not an additional order. Only non-void purchase records reduce it.
BOUGHT_SQL="COALESCE((SELECT SUM(h.quantity) FROM purchase_history h WHERE h.wish_id=w.id AND h.voided=0),0)"
REMAINING_SQL=f"MAX(0,p.quantity-{BOUGHT_SQL})"
REST_COST_SQL=f"({REMAINING_SQL})*p.unit_estimate_cents"


def remaining_scope(where):
    """One remaining quantity per scoped wish, reused by totals and budgets."""
    return f"""remaining AS MATERIALIZED (
        SELECT p.*,{REMAINING_SQL} AS remaining_quantity
        FROM purchase_plans p JOIN wishes w ON w.id=p.wish_id
        LEFT JOIN wish_lifecycle l ON l.wish_id=w.id WHERE {where})"""


def planned_rows(db,*,include_deferred=False,offset=0,sort='date',direction='asc',period_start=None,period_end=None,intent=''):
    if type(offset) is not int or offset<0 or direction not in ('asc','desc'):
        raise ValueError('invalid planning query')
    simple={'date':'p.planned_start','title':'w.title COLLATE NOCASE','quantity':'p.quantity','urgency':'p.urgency'}
    calculated={'estimate':'CASE WHEN remaining_quantity=0 THEN 0 ELSE remaining_quantity*unit_estimate_cents END',
                'remaining':'remaining_quantity','bought':'bought_quantity'}
    if sort not in simple and sort not in calculated:
        raise ValueError('invalid planning sort')
    where,args=_scope(include_deferred,period_start,period_end,intent)
    source=f"""FROM purchase_plans p JOIN wishes w ON w.id=p.wish_id
        LEFT JOIN wish_lifecycle l ON l.wish_id=w.id WHERE {where}"""
    # Use the same ordering at selection and presentation; preserve NOCASE.
    collation=' COLLATE NOCASE' if sort=='title' else ''
    order=f'(sort_value IS NULL),sort_value{collation} {direction},page_id DESC'
    if sort in simple:
        cte=f"""selected AS MATERIALIZED (
            SELECT w.id AS page_id,{simple[sort]} AS sort_value {source}
            ORDER BY {order} LIMIT 51 OFFSET ?
        ), bought AS MATERIALIZED (
            SELECT s.*,{BOUGHT_SQL} AS bought_quantity
            FROM selected s JOIN wishes w ON w.id=s.page_id
        ), page AS (
            SELECT b.*,MAX(0,p.quantity-b.bought_quantity) AS remaining_quantity
            FROM bought b JOIN purchase_plans p ON p.wish_id=b.page_id
        )"""
    else:
        cte=f"""bought AS MATERIALIZED (
            SELECT w.id AS page_id,p.quantity,p.unit_estimate_cents,{BOUGHT_SQL} AS bought_quantity {source}
        ), rest AS MATERIALIZED (
            SELECT *,MAX(0,quantity-bought_quantity) AS remaining_quantity FROM bought
        ), page AS MATERIALIZED (
            SELECT *,{calculated[sort]} AS sort_value FROM rest
            ORDER BY {order} LIMIT 51 OFFSET ?
        )"""
    return db.execute(f"""WITH {cte}
        SELECT w.id,w.title,COALESCE(l.state,'active') AS lifecycle,p.*,
        p.quantity*p.unit_estimate_cents AS total_cents,c.bought_quantity,c.remaining_quantity,
        CASE WHEN c.remaining_quantity=0 THEN 0 ELSE c.remaining_quantity*p.unit_estimate_cents END AS remaining_cents
        FROM page c JOIN wishes w ON w.id=c.page_id JOIN purchase_plans p ON p.wish_id=c.page_id
        LEFT JOIN wish_lifecycle l ON l.wish_id=w.id ORDER BY {order}""",(*args,offset)).fetchall()


def cost_summary(db,*,group='month',include_deferred=False,period_start=None,period_end=None,intent='',offset=0):
    """One row per wish; streaming exact integer totals, never prorate uncertain dates.

    Return at most 50 groups plus exact counts and known subtotal for the full scope.
    The three grouping dimensions are independent views, not additive to each other.
    """
    if group not in ('month','category','project') or type(offset) is not int or offset<0:
        raise ValueError('invalid summary query')
    where,args=_scope(include_deferred,period_start,period_end,intent)
    if group=='month':
        key="""CASE WHEN p.planned_start IS NULL THEN 'none'
            WHEN substr(p.planned_start,1,7)!=substr(COALESCE(p.planned_end,p.planned_start),1,7)
            THEN 'flexible' ELSE substr(p.planned_start,1,7) END"""
        name=key
        join=''
        order="CASE bucket WHEN 'flexible' THEN 1 WHEN 'none' THEN 2 ELSE 0 END,bucket"
    else:
        key="COALESCE(CAST(o.id AS TEXT),'none')"
        name="COALESCE(o.name,'Ohne Zuordnung')"
        join=f" LEFT JOIN wish_labels x ON x.wish_id=p.wish_id AND x.kind='{group}' LEFT JOIN organization_labels o ON o.id=x.label_id"
        order="(o.id IS NULL),o.name_key,o.id"
    rows=db.execute(f"""WITH {remaining_scope(where)}
        SELECT {key} AS bucket,{name} AS label,p.remaining_quantity*p.unit_estimate_cents AS cost
        FROM remaining p{join} WHERE (p.quantity IS NULL OR p.remaining_quantity>0)
        ORDER BY {order},p.wish_id""",args)
    result={'groups':[],'group_count':0,'count':0,'known':0,'unknown':0,'known_cents':None}
    subtotal=0
    for (bucket,label),items in groupby(rows,key=lambda r:(r[0],r[1])):
        count=known=amount=0
        for row in items:
            count+=1
            if row[2] is not None:
                known+=1
                amount+=row[2]
        if offset<=result['group_count']<offset+50:
            result['groups'].append({'key':bucket,'label':label,'count':count,'known':known,
                                     'unknown':count-known,'known_cents':amount if known else None})
        result['group_count']+=1
        result['count']+=count
        result['known']+=known
        result['unknown']+=count-known
        subtotal+=amount
    if result['known']:
        result['known_cents']=subtotal
    return result
