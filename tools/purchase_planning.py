"""Personal purchase estimates, independent of target price and review dates."""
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
    if type(wid) is not int or wid<=0 or type(revision) is not int or revision<0:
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
        db.execute('UPDATE wishes SET revision=revision+1 WHERE id=?',(wid,))


def inspect_plans(db):
    for row in db.execute('SELECT planned_start,planned_end,quantity,urgency,unit_estimate_cents FROM purchase_plans'):
        validate(*row)


def planned_rows(db,*,include_deferred=False,offset=0,sort='date',direction='asc',period_start=None,period_end=None):
    for bound in (period_start,period_end):
        if bound is not None and parse_date(bound) is None:
            raise ValueError('empty filter date')
    if period_start is not None and period_end is not None and period_start>period_end:
        raise ValueError('invalid filter period')
    if type(offset) is not int or offset<0 or direction not in ('asc','desc'):
        raise ValueError('invalid planning query')
    sorts={'date':'p.planned_start','title':'w.title COLLATE NOCASE','quantity':'p.quantity','urgency':'p.urgency',
           'estimate':'p.quantity*p.unit_estimate_cents'}
    if sort not in sorts:
        raise ValueError('invalid planning sort')
    scope="('active','deferred')" if include_deferred else "('active')"
    conditions=["w.archived=0",f"COALESCE(l.state,'active') IN {scope}"]
    args=[]
    if period_start:
        conditions.append('COALESCE(p.planned_end,p.planned_start)>=?')
        args.append(period_start)
    if period_end:
        conditions.append('p.planned_start<=?')
        args.append(period_end)
    expr=sorts[sort]
    return db.execute(f"""SELECT w.id,w.title,COALESCE(l.state,'active') AS lifecycle,p.*,
        p.quantity*p.unit_estimate_cents AS total_cents FROM purchase_plans p
        JOIN wishes w ON w.id=p.wish_id LEFT JOIN wish_lifecycle l ON l.wish_id=w.id
        WHERE {' AND '.join(conditions)} ORDER BY ({expr} IS NULL),{expr} {direction},w.id DESC LIMIT 51 OFFSET ?""",(*args,offset)).fetchall()
