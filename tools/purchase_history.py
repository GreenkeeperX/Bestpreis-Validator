"""Explicit purchases, historical estimate snapshots and reversible corrections."""
from revision_guard import NEXT_REVISION
from datetime import date
import time
from import_journal import transaction
from review_reminders import parse_date
from purchase_planning import MAX_QUANTITY, MAX_UNIT_CENTS

TABLES={'purchase_history'}
AUDIT_TABLES={'purchase_changes'}


def validate(purchased_on,quantity,paid,merchant,discount,cashback,planned_unit,voided):
    if parse_date(purchased_on) is None:
        raise ValueError('purchase date required')
    if type(quantity) is not int or not 1<=quantity<=MAX_QUANTITY:
        raise ValueError('invalid quantity')
    for amount in (paid,discount,cashback,planned_unit):
        if amount is not None and (type(amount) is not int or not 0<=amount<=MAX_UNIT_CENTS):
            raise ValueError('invalid amount')
    if paid is None or cashback is None or cashback>paid:
        raise ValueError('invalid paid amount or cashback')
    if not isinstance(merchant,str) or len(merchant)>200 or any(ord(c)<32 for c in merchant):
        raise ValueError('invalid merchant')
    merchant.encode('utf-8')
    if type(voided) is not int or voided not in (0,1):
        raise ValueError('invalid void status')


def init_history(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE purchase_history(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        wish_id INTEGER NOT NULL REFERENCES wishes(id),
        purchased_on TEXT NOT NULL CHECK(length(purchased_on)=10),
        quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 10000),
        paid_cents INTEGER NOT NULL CHECK(paid_cents BETWEEN 0 AND 99999999999),
        merchant_text TEXT NOT NULL CHECK(length(merchant_text)<=200),
        discount_cents INTEGER CHECK(discount_cents BETWEEN 0 AND 99999999999),
        cashback_cents INTEGER NOT NULL CHECK(cashback_cents BETWEEN 0 AND paid_cents),
        planned_unit_cents INTEGER CHECK(planned_unit_cents BETWEEN 0 AND 99999999999),
        voided INTEGER NOT NULL DEFAULT 0 CHECK(voided IN (0,1)),
        revision INTEGER NOT NULL DEFAULT 0 CHECK(revision>=0))""")
    db.execute('CREATE INDEX purchase_history_wish ON purchase_history(wish_id,purchased_on,id)')
    db.execute('CREATE INDEX purchase_history_date ON purchase_history(purchased_on,id)')


def init_purchase_changes(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE purchase_changes(
        purchase_id INTEGER NOT NULL REFERENCES purchase_history(id),
        revision_after INTEGER NOT NULL CHECK(typeof(revision_after)='integer' AND revision_after>0),
        old_cashback INTEGER NOT NULL CHECK(typeof(old_cashback)='integer' AND old_cashback BETWEEN 0 AND 99999999999),
        new_cashback INTEGER NOT NULL CHECK(typeof(new_cashback)='integer' AND new_cashback BETWEEN 0 AND 99999999999),
        old_voided INTEGER NOT NULL CHECK(old_voided IN (0,1)),
        new_voided INTEGER NOT NULL CHECK(new_voided IN (0,1)),
        changed_at INTEGER NOT NULL CHECK(typeof(changed_at)='integer' AND changed_at BETWEEN 0 AND 253402300799),
        CHECK(old_cashback!=new_cashback OR old_voided!=new_voided),
        PRIMARY KEY(purchase_id,revision_after))""")


def record(db,wid,revision,purchased_on,quantity,paid,merchant='',discount=None,cashback=0):
    if type(wid) is not int or wid<=0 or type(revision) is not int or revision<0:
        raise ValueError('invalid wish selection')
    validate(purchased_on,quantity,paid,merchant,discount,cashback,None,0)
    if purchased_on>date.today().isoformat():
        raise ValueError('future purchase')
    with transaction(db):
        row=db.execute('SELECT revision FROM wishes WHERE id=?',(wid,)).fetchone()
        if row is None or row[0]!=revision:
            raise ValueError('stale wish')
        plan=db.execute('SELECT unit_estimate_cents FROM purchase_plans WHERE wish_id=?',(wid,)).fetchone()
        estimate=plan[0] if plan else None
        pid=db.execute("""INSERT INTO purchase_history(wish_id,purchased_on,quantity,paid_cents,merchant_text,discount_cents,cashback_cents,planned_unit_cents)
            VALUES(?,?,?,?,?,?,?,?)""",(wid,purchased_on,quantity,paid,merchant.strip(),discount,cashback,estimate)).lastrowid
        db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(wid,))
        return pid


def correct(db,pid,revision,cashback=None,voided=None):
    if type(pid) is not int or pid<=0 or type(revision) is not int or revision<0:
        raise ValueError('invalid purchase selection')
    with transaction(db):
        row=db.execute('SELECT * FROM purchase_history WHERE id=? AND revision=?',(pid,revision)).fetchone()
        if row is None:
            raise ValueError('stale purchase')
        amount=row['cashback_cents'] if cashback is None else cashback
        status=row['voided'] if voided is None else voided
        validate(row['purchased_on'],row['quantity'],row['paid_cents'],row['merchant_text'],
                 row['discount_cents'],amount,row['planned_unit_cents'],status)
        if (amount,status)!=(row['cashback_cents'],row['voided']):
            db.execute(f'UPDATE purchase_history SET cashback_cents=?,voided=?,revision={NEXT_REVISION} WHERE id=?',(amount,status,pid))
            db.execute("""INSERT INTO purchase_changes(purchase_id,revision_after,old_cashback,new_cashback,old_voided,new_voided,changed_at)
                VALUES (?,?,?,?,?,?,?)""",(pid,revision+1,row['cashback_cents'],amount,row['voided'],status,int(time.time())))
            # Invalidate dependent wish decisions and previews in the same transaction.
            db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(row['wish_id'],))
        return row['wish_id']


def inspect_history(db):
    for row in db.execute('SELECT purchased_on,quantity,paid_cents,merchant_text,discount_cents,cashback_cents,planned_unit_cents,voided FROM purchase_history'):
        validate(*row)


def inspect_purchase_changes(db):
    # A migrated purchase may have an unlogged prefix. Never invent its history.
    # The recorded suffix must be consecutive, internally consistent, and end
    # at the current purchase revision and values.
    previous=None
    for row in db.execute("""SELECT c.purchase_id,c.revision_after,c.old_cashback,c.new_cashback,
        c.old_voided,c.new_voided,c.changed_at,h.revision,h.cashback_cents,h.voided,h.paid_cents
        FROM purchase_changes c JOIN purchase_history h ON h.id=c.purchase_id
        ORDER BY c.purchase_id,c.revision_after"""):
        pid,rev,old,new,old_void,new_void,at,current_rev,current_cash,current_void,paid=row
        if any(type(v) is not int for v in row) or not (1<=rev<=current_rev and 0<=old<=paid and 0<=new<=paid and old_void in (0,1) and new_void in (0,1) and 0<=at<=253402300799) or (old,old_void)==(new,new_void):
            raise ValueError('invalid purchase correction')
        if previous is not None and previous[0]==pid:
            if (rev,old,old_void)!=(previous[1]+1,previous[3],previous[5]):
                raise ValueError('discontinuous purchase correction history')
        elif previous is not None:
            _inspect_last_change(previous)
        previous=row
    if previous is not None:
        _inspect_last_change(previous)


def _inspect_last_change(row):
    if (row[1],row[3],row[5])!=(row[7],row[8],row[9]):
        raise ValueError('purchase correction history differs from current purchase')


def changes(db,pid,offset=0):
    if type(pid) is not int or pid<=0 or type(offset) is not int or offset<0:
        raise ValueError('invalid correction history query')
    booking=db.execute("""SELECT h.*,w.title FROM purchase_history h JOIN wishes w ON w.id=h.wish_id
        WHERE h.id=?""",(pid,)).fetchone()
    if booking is None:
        raise ValueError('unknown purchase')
    events=db.execute("""SELECT * FROM purchase_changes WHERE purchase_id=?
        ORDER BY revision_after DESC LIMIT 51 OFFSET ?""",(pid,offset)).fetchall()
    first=db.execute('SELECT MIN(revision_after) FROM purchase_changes WHERE purchase_id=?',(pid,)).fetchone()[0]
    unlogged=booking['revision'] if first is None else first-1
    return booking,events,unlogged


def rows(db,*,wid=None,include_voided=False,offset=0,sort='date',direction='desc'):
    sorts={'date':'h.purchased_on','title':'w.title COLLATE NOCASE','paid':'h.paid_cents','net':'h.paid_cents-h.cashback_cents','quantity':'h.quantity'}
    if sort not in sorts or direction not in ('asc','desc') or type(offset) is not int or offset<0:
        raise ValueError('invalid history query')
    where=['1=1' if include_voided else 'h.voided=0']
    args=[]
    if wid is not None:
        if type(wid) is not int or wid<=0:
            raise ValueError('invalid wish')
        where.append('h.wish_id=?')
        args.append(wid)
    expr=sorts[sort]
    return db.execute(f"""SELECT h.*,w.title,h.paid_cents-h.cashback_cents AS net_cents,
        h.quantity*h.planned_unit_cents AS estimate_cents,
        h.paid_cents-h.cashback_cents-h.quantity*h.planned_unit_cents AS delta_cents
        FROM purchase_history h JOIN wishes w ON w.id=h.wish_id
        WHERE {' AND '.join(where)} ORDER BY {expr} {direction},h.id DESC LIMIT 51 OFFSET ?""",(*args,offset)).fetchall()


def totals(db):
    count=paid=cashback=known=delta=0
    for quantity,amount,refund,estimate in db.execute('SELECT quantity,paid_cents,cashback_cents,planned_unit_cents FROM purchase_history WHERE voided=0'):
        count+=1
        paid+=amount
        cashback+=refund
        if estimate is not None:
            known+=1
            delta+=amount-refund-quantity*estimate
    return dict(count=count,paid=paid,cashback=cashback,net=paid-cashback,comparable=known,delta=delta if known else None)
