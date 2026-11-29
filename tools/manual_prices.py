"""Manual price tracking. No fetching; comparisons scoped to one explicit variant."""
import sqlite3
import time
from offer_validation import normalize_gtin
from revision_guard import MAX_REVISION, NEXT_REVISION
from import_journal import transaction
from source_links import checked_url
from field_validation import BASE_TEXT_LIMITS, stripped_text, valid_int

MAX_CENTS = 99_999_999_999
MAX_AGE = 86400
PRICE_AUDIT_TABLES={'observation_changes'}
OFFER_AUDIT_TABLES={'offer_changes'}
VARIANT_AUDIT_TABLES={'variant_changes'}


def variant_included(alias):
    return f"COALESCE((SELECT c.excluded FROM variant_changes c WHERE c.wish_id={alias}.wish_id AND c.variant_id={alias}.variant_id ORDER BY c.revision_after DESC LIMIT 1),0)=0"


def init_variant_changes(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE variant_changes(
        wish_id INTEGER NOT NULL, variant_id INTEGER NOT NULL,
        revision_after INTEGER NOT NULL CHECK(typeof(revision_after)='integer' AND revision_after>0),
        excluded INTEGER NOT NULL CHECK(typeof(excluded)='integer' AND excluded IN (0,1)),
        replacement_variant_id INTEGER,
        changed_at INTEGER NOT NULL CHECK(typeof(changed_at)='integer' AND changed_at BETWEEN 0 AND 253402300799),
        reason TEXT NOT NULL CHECK(length(trim(reason)) BETWEEN 1 AND 500),
        CHECK(replacement_variant_id IS NULL OR (excluded=1 AND replacement_variant_id>variant_id)),
        PRIMARY KEY(wish_id,variant_id,revision_after),
        FOREIGN KEY(wish_id,variant_id) REFERENCES alternatives(wish_id,variant_id),
        FOREIGN KEY(wish_id,replacement_variant_id) REFERENCES alternatives(wish_id,variant_id))""")


def variant_revision(db,wid,vid):
    require_variant(db,wid,vid)
    row=db.execute('SELECT revision_after,excluded FROM variant_changes WHERE wish_id=? AND variant_id=? ORDER BY revision_after DESC LIMIT 1',(wid,vid)).fetchone()
    return tuple(row) if row else (0,0)


def require_active_variant(db,wid,vid,expected=None):
    if expected is not None and not valid_int(expected):
        raise ValueError('invalid selection')
    require_variant(db,wid,vid)
    # Pre-web migration fixtures do not yet have this component.
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='variant_changes'").fetchone():
        rev,excluded=variant_revision(db,wid,vid)
        if excluded or (expected is not None and expected!=rev):
            raise ValueError('inactive or stale variant association')


def _variant_change(db,wid,vid,revision,excluded,reason,replacement=None):
    current,status=variant_revision(db,wid,vid)
    if current!=revision or status==int(excluded):
        raise ValueError('stale or unchanged variant association')
    db.execute('INSERT INTO variant_changes VALUES (?,?,?,?,?,?,?)',(wid,vid,revision+1,int(excluded),replacement,int(time.time()),reason))
    db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=?',(wid,))


def change_variant(db,wid,vid,revision,excluded,reason):
    if any(not valid_int(v,1) for v in (wid,vid)) or type(revision) is not int or not 0<=revision<MAX_REVISION or type(excluded) is not bool:
        raise ValueError('invalid variant correction')
    reason=validate_reason(reason)
    with transaction(db):
        _variant_change(db,wid,vid,revision,excluded,reason)


def replace_variant(db,wid,vid,revision,manufacturer,model,description,gtin,reason):
    if any(not valid_int(v,1) for v in (wid,vid)) or type(revision) is not int or not 0<=revision<MAX_REVISION:
        raise ValueError('invalid variant correction')
    reason=validate_reason(reason)
    fields,normalized=alternative_fields(manufacturer,model,description,gtin)
    with transaction(db):
        current,status=variant_revision(db,wid,vid)
        if current!=revision or status:
            raise ValueError('inactive or stale variant association')
        old=db.execute('SELECT p.manufacturer,p.model,v.description,v.gtin FROM variants v JOIN products p ON p.id=v.product_id WHERE v.id=?',(vid,)).fetchone()
        if tuple(old)==(*fields,normalized):
            raise ValueError('unchanged variant')
        new=_insert_alternative(db,wid,fields,normalized)
        _variant_change(db,wid,vid,revision,True,reason,new)
        return new


def variant_changes(db,wid,vid,offset=0):
    require_variant(db,wid,vid)
    row=db.execute('SELECT v.*,p.manufacturer,p.model FROM variants v JOIN products p ON p.id=v.product_id WHERE v.id=?',(vid,)).fetchone()
    return row,db.execute('SELECT * FROM variant_changes WHERE wish_id=? AND variant_id=? ORDER BY revision_after DESC LIMIT 51 OFFSET ?',(wid,vid,offset)).fetchall()


def inspect_variant_changes(db):
    previous=None
    expected=0
    for wid,vid,rev,excluded,replacement,stamp,reason in db.execute('SELECT * FROM variant_changes ORDER BY wish_id,variant_id,revision_after'):
        key=(wid,vid)
        if key!=previous:
            expected=0
            previous=key
        expected+=1
        if (any(type(v) is not int or v<=0 for v in (wid,vid,rev)) or rev!=expected or type(excluded) is not int or excluded!=expected%2
            or type(stamp) is not int or not 0<=stamp<=253402300799 or validate_reason(reason)!=reason
            or (replacement is not None and (type(replacement) is not int or replacement<=vid or not excluded))):
            raise ValueError('invalid variant correction history')

OFFER_STATES={'active':'Aktiv','paused':'Pausiert','invalid':'Fehlerhaft ersetzt'}


def offer_state(alias):
    return f"COALESCE((SELECT c.state FROM offer_changes c WHERE c.offer_id={alias}.id ORDER BY c.revision_after DESC LIMIT 1),'active')"


def init_offer_changes(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE offer_changes(
        offer_id INTEGER NOT NULL REFERENCES manual_offers(id),
        revision_after INTEGER NOT NULL CHECK(typeof(revision_after)='integer' AND revision_after>0),
        state TEXT NOT NULL CHECK(state IN ('active','paused','invalid')),
        replacement_id INTEGER REFERENCES manual_offers(id),
        changed_at INTEGER NOT NULL CHECK(typeof(changed_at)='integer' AND changed_at BETWEEN 0 AND 253402300799),
        reason TEXT NOT NULL CHECK(length(trim(reason)) BETWEEN 1 AND 500),
        CHECK((state='invalid')=(replacement_id IS NOT NULL)),
        CHECK(replacement_id IS NULL OR replacement_id!=offer_id),
        PRIMARY KEY(offer_id,revision_after))""")


def offer_revision(db,oid):
    row=db.execute('SELECT revision_after,state FROM offer_changes WHERE offer_id=? ORDER BY revision_after DESC LIMIT 1',(oid,)).fetchone()
    return tuple(row) if row else (0,'active')


def _offer_for_change(db,wid,oid,revision,expected_variant_revision):
    if any(not valid_int(v,1) for v in (wid,oid)) or type(revision) is not int or not 0<=revision<MAX_REVISION:
        raise ValueError('invalid offer revision')
    row=db.execute('SELECT * FROM manual_offers WHERE id=?',(oid,)).fetchone()
    if row is None:
        raise ValueError('unknown offer')
    require_active_variant(db,wid,row['variant_id'],expected_variant_revision)
    current,state=offer_revision(db,oid)
    if revision!=current:
        raise ValueError('stale offer')
    return row,state


def _offer_event(db,oid,revision,state,replacement,reason,variant):
    db.execute('INSERT INTO offer_changes VALUES (?,?,?,?,?,?)',(oid,revision+1,state,replacement,int(time.time()),reason))
    db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id IN (SELECT wish_id FROM alternatives WHERE variant_id=?)',(variant,))


def change_offer_state(db,wid,oid,revision,state,reason,*,expected_variant_revision=None):
    if state not in ('active','paused'):
        raise ValueError('invalid offer state')
    reason=validate_reason(reason)
    with transaction(db):
        row,old=_offer_for_change(db,wid,oid,revision,expected_variant_revision)
        if old==state or (old=='invalid' and state=='paused'):
            raise ValueError('invalid or unchanged transition')
        _offer_event(db,oid,revision,state,None,reason,row['variant_id'])


def replace_offer(db,wid,oid,revision,merchant,url,condition,reason,*,expected_variant_revision=None):
    """Correct an identity by creating a new offer, never reassign observations."""
    reason=validate_reason(reason)
    merchant,url,condition=offer_fields(merchant,url,condition)
    with transaction(db):
        row,old=_offer_for_change(db,wid,oid,revision,expected_variant_revision)
        if old=='invalid':
            raise ValueError('offer already replaced')
        new_id=_insert_offer(db,row['variant_id'],merchant,url,condition)
        _offer_event(db,oid,revision,'invalid',new_id,reason,row['variant_id'])
        return new_id


def inspect_offer_changes(db):
    previous_id=None
    revision=0
    state='active'
    for oid,rev,new,replacement,stamp,reason,variant,new_variant in db.execute("""SELECT c.offer_id,c.revision_after,c.state,c.replacement_id,c.changed_at,c.reason,o.variant_id,r.variant_id
        FROM offer_changes c JOIN manual_offers o ON o.id=c.offer_id
        LEFT JOIN manual_offers r ON r.id=c.replacement_id ORDER BY c.offer_id,c.revision_after"""):
        if oid!=previous_id:
            revision=0
            state='active'
            previous_id=oid
        if (any(type(v) is not int for v in (oid,rev,stamp)) or oid<=0 or rev!=revision+1 or new not in OFFER_STATES or new==state
            or (state=='invalid' and new!='active') or not 0<=stamp<=253402300799 or validate_reason(reason)!=reason
            or (new=='invalid' and (type(replacement) is not int or replacement==oid or new_variant!=variant))
            or (new!='invalid' and replacement is not None)):
            raise ValueError('invalid offer correction history')
        revision,state=rev,new


def offer_changes(db,wid,oid,offset=0):
    row=db.execute('SELECT * FROM manual_offers WHERE id=?',(oid,)).fetchone()
    if row is None:
        raise ValueError('unknown offer')
    require_variant(db,wid,row['variant_id'])
    return row,db.execute('SELECT * FROM offer_changes WHERE offer_id=? ORDER BY revision_after DESC LIMIT 51 OFFSET ?',(oid,offset)).fetchall()

# SQL fragments use only application-owned aliases, never user input.
def included(alias):
    return f"COALESCE((SELECT c.excluded FROM observation_changes c WHERE c.observation_id={alias}.id ORDER BY c.revision_after DESC LIMIT 1),0)=0"


def init_observation_changes(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE observation_changes(
        observation_id INTEGER NOT NULL REFERENCES price_observations(id),
        revision_after INTEGER NOT NULL CHECK(typeof(revision_after)='integer' AND revision_after>0),
        excluded INTEGER NOT NULL CHECK(typeof(excluded)='integer' AND excluded IN (0,1)),
        changed_at INTEGER NOT NULL CHECK(typeof(changed_at)='integer' AND changed_at BETWEEN 0 AND 253402300799),
        reason TEXT NOT NULL CHECK(length(trim(reason)) BETWEEN 1 AND 500),
        PRIMARY KEY(observation_id,revision_after))""")


def validate_reason(reason):
    if not isinstance(reason,str) or not 1<=len(reason.strip())<=500 or any(ord(c)<32 for c in reason):
        raise ValueError('invalid correction reason')
    reason.encode('utf-8')
    return reason.strip()


def change_observation(db,wid,oid,revision,excluded,reason,*,expected_variant_revision=None):
    if any(not valid_int(v,1) for v in (wid,oid)) or type(revision) is not int or not 0<=revision<MAX_REVISION or type(excluded) is not bool:
        raise ValueError('invalid observation correction')
    reason=validate_reason(reason)
    with transaction(db):
        row=db.execute("""SELECT p.id,o.variant_id FROM price_observations p
            JOIN manual_offers o ON o.id=p.offer_id WHERE p.id=?""",(oid,)).fetchone()
        if row is None:
            raise ValueError('unknown observation')
        require_active_variant(db,wid,row[1],expected_variant_revision)
        last=db.execute("""SELECT revision_after,excluded FROM observation_changes WHERE observation_id=?
            ORDER BY revision_after DESC LIMIT 1""",(oid,)).fetchone()
        current_rev,current=tuple(last) if last else (0,0)
        if current_rev!=revision or current==int(excluded):
            raise ValueError('stale observation or unchanged state')
        db.execute('INSERT INTO observation_changes VALUES (?,?,?,?,?)',(oid,revision+1,int(excluded),int(time.time()),reason))
        # All wishes sharing this variant depend on the corrected price.
        db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id IN (SELECT wish_id FROM alternatives WHERE variant_id=?)',(row[1],))


def inspect_observation_changes(db):
    previous_id=None
    expected=0
    for oid,rev,excluded,stamp,reason in db.execute('SELECT observation_id,revision_after,excluded,changed_at,reason FROM observation_changes ORDER BY observation_id,revision_after'):
        if oid!=previous_id:
            expected=1
            previous_id=oid
        else:
            expected+=1
        if any(type(v) is not int for v in (oid,rev,excluded,stamp)) or oid<=0 or rev!=expected or excluded!=expected%2 or not 0<=stamp<=253402300799 or validate_reason(reason)!=reason:
            raise ValueError('invalid observation correction history')

CONDITIONS = {'new':'Neu','used':'Gebraucht','refurbished':'Generalüberholt','unknown':'Unbekannt'}
AVAILABILITY = {'in_stock':'Verfügbar','out_of_stock':'Nicht verfügbar','unknown':'Unbekannt'}

def init_prices(db, *, managed=False):
    """Initialize component within a caller transaction, or atomically on its own."""
    if managed:
        if not db.in_transaction:
            raise ValueError('migration transaction required')
        return _init_prices(db)
    try:
        db.execute('BEGIN IMMEDIATE')
        _init_prices(db)
        db.commit()
    except BaseException:
        db.rollback()
        raise


def _init_prices(db):
    db.execute("""CREATE TABLE IF NOT EXISTS price_component (
        id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL)""")
    db.execute("INSERT INTO price_component VALUES(1,1) ON CONFLICT(id) DO NOTHING")
    if db.execute("SELECT version FROM price_component WHERE id=1").fetchone()[0]!=1:
        raise ValueError('unsupported price component schema')
    db.execute("""CREATE TABLE IF NOT EXISTS merchants (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE)""")
    db.execute("""CREATE TABLE IF NOT EXISTS manual_offers (
        id INTEGER PRIMARY KEY, variant_id INTEGER NOT NULL REFERENCES variants(id),
        merchant_id INTEGER NOT NULL REFERENCES merchants(id), url TEXT NOT NULL,
        condition TEXT NOT NULL CHECK(condition IN ('new','used','refurbished','unknown')),
        UNIQUE(variant_id,merchant_id,url,condition))""")
    db.execute("""CREATE TABLE IF NOT EXISTS price_observations (
        id INTEGER PRIMARY KEY, offer_id INTEGER NOT NULL REFERENCES manual_offers(id),
        observed_at INTEGER NOT NULL, price_cents INTEGER CHECK(price_cents IS NULL OR price_cents>=0),
        shipping_cents INTEGER CHECK(shipping_cents IS NULL OR shipping_cents>=0),
        availability TEXT NOT NULL CHECK(availability IN ('in_stock','out_of_stock','unknown')),
        conditional INTEGER CHECK(conditional IS NULL OR conditional IN (0,1)),
        source TEXT NOT NULL DEFAULT 'manual' CHECK(source='manual'))""")
    db.execute("CREATE INDEX IF NOT EXISTS observation_offer_time ON price_observations(offer_id,observed_at DESC,id DESC)")


def text_value(s, limit=BASE_TEXT_LIMITS['name']):
    return stripped_text(s,limit)


def alternative_fields(manufacturer,model,description,gtin):
    fields=[text_value(value,BASE_TEXT_LIMITS[field]) for field,value in
            zip(('manufacturer','model','description'),(manufacturer,model,description))]
    normalized=normalize_gtin(gtin) if gtin is not None and gtin!='' else None
    if gtin is not None and gtin!='' and normalized is None:
        raise ValueError('invalid GTIN')
    return fields,normalized


def _insert_alternative(db,wish_id,fields,normalized):
    p=db.execute('INSERT INTO products(manufacturer,model) VALUES (?,?)',fields[:2]).lastrowid
    v=db.execute('INSERT INTO variants(product_id,description,gtin) VALUES (?,?,?)',(p,fields[2],normalized)).lastrowid
    db.execute('INSERT INTO alternatives(wish_id,variant_id) VALUES (?,?)',(wish_id,v))
    return v


def add_alternative(db,wish_id,manufacturer,model,description,gtin=None):
    if not valid_int(wish_id,1):
        raise ValueError('invalid selection')
    fields,normalized=alternative_fields(manufacturer,model,description,gtin)
    # No fuzzy matching or silently linking conflicting identifiers.
    with db:
        return _insert_alternative(db,wish_id,fields,normalized)


def require_variant(db,wish_id,variant_id):
    if not valid_int(wish_id,1) or not valid_int(variant_id,1):
        raise ValueError('invalid selection')
    if db.execute('SELECT 1 FROM alternatives WHERE wish_id=? AND variant_id=?',(wish_id,variant_id)).fetchone() is None:
        raise ValueError('variant not linked to wish')


def offer_fields(merchant,url,condition):
    merchant=text_value(merchant)
    if condition not in CONDITIONS or not isinstance(url,str) or checked_url(url)!=url:
        raise ValueError('invalid offer')
    return merchant,url,condition


def _insert_offer(db,variant_id,merchant,url,condition):
    db.execute('INSERT INTO merchants(name) VALUES (?) ON CONFLICT(name) DO NOTHING',(merchant,))
    mid=db.execute('SELECT id FROM merchants WHERE name=?',(merchant,)).fetchone()[0]
    return db.execute('INSERT INTO manual_offers(variant_id,merchant_id,url,condition) VALUES (?,?,?,?)',
                      (variant_id,mid,url,condition)).lastrowid


def add_offer(db,wish_id,variant_id,merchant,url,condition,*,expected_variant_revision=None):
    merchant,url,condition=offer_fields(merchant,url,condition)
    with transaction(db):
        require_active_variant(db,wish_id,variant_id,expected_variant_revision)
        return _insert_offer(db,variant_id,merchant,url,condition)


def record(db,wish_id,offer_id,price,shipping,availability,conditional,now=None,*,expected_revision=None,expected_variant_revision=None):
    if not valid_int(wish_id,1) or not valid_int(offer_id,1) or (expected_revision is not None and not valid_int(expected_revision)):
        raise ValueError('invalid selection')
    for amount in (price,shipping):
        if amount is not None and (type(amount) is not int or not 0<=amount<=MAX_CENTS):
            raise ValueError('invalid amount')
    if availability not in AVAILABILITY or (conditional is not None and type(conditional) is not bool):
        raise ValueError('invalid status')
    now=int(time.time()) if now is None else now
    if type(now) is not int or not 0<=now<=253402300799:
        raise ValueError('invalid timestamp')
    with transaction(db):
        row=db.execute('SELECT variant_id FROM manual_offers WHERE id=?',(offer_id,)).fetchone()
        if row is None:
            raise ValueError('unknown offer')
        require_active_variant(db,wish_id,row[0],expected_variant_revision)
        # Legacy pre-web fixtures may record before this component exists.
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='offer_changes'").fetchone():
            revision,state=offer_revision(db,offer_id)
            if state!='active' or (expected_revision is not None and expected_revision!=revision):
                raise ValueError('inactive or stale offer')
        return db.execute("""INSERT INTO price_observations(offer_id,observed_at,price_cents,shipping_cents,availability,conditional)
            VALUES (?,?,?,?,?,?)""",(offer_id,now,price,shipping,availability,conditional)).lastrowid


def total(row):
    if (row['condition']!='new' or row['availability']!='in_stock' or row['conditional']!=0
        or row['price_cents'] is None or row['shipping_cents'] is None):
        return None
    return row['price_cents']+row['shipping_cents']


def overview(db,wish_id,variant_id,now=None,*,offer_offset=0,offer_limit=None):
    # Preserve the unpaginated API for callers; bounded UI pages use a separate
    # full-scope aggregate, never the visible offers to determine a best price.
    if not valid_int(offer_offset,0,1000000) or (offer_limit is None and offer_offset) or (offer_limit is not None and not valid_int(offer_limit,1,50)):
        raise ValueError('invalid offer pagination')
    revision,excluded=variant_revision(db,wish_id,variant_id)
    now=int(time.time()) if now is None else now
    latest=f"""FROM manual_offers o JOIN merchants m ON m.id=o.merchant_id
        LEFT JOIN price_observations p ON p.id=(SELECT q.id FROM price_observations q
            WHERE q.offer_id=o.id AND {included('q')} ORDER BY q.observed_at DESC,q.id DESC LIMIT 1)
        WHERE o.variant_id=?"""
    suffix=' ORDER BY o.id' if offer_limit is None else ' ORDER BY o.id LIMIT ? OFFSET ?'
    params=(variant_id,) if offer_limit is None else (variant_id,offer_limit+1,offer_offset)
    rows=[dict(r) for r in db.execute(f"""SELECT o.id AS offer_id,o.condition,o.url,m.name AS merchant,
        p.id AS observation_id,p.observed_at,p.price_cents,p.shipping_cents,p.availability,p.conditional,
        {offer_state('o')} AS offer_state,
        COALESCE((SELECT MAX(revision_after) FROM offer_changes WHERE offer_id=o.id),0) AS offer_revision
        {latest}{suffix}""",params)]
    has_more=offer_limit is not None and len(rows)>offer_limit
    if offer_limit is not None:
        rows=rows[:offer_limit]
    eligible=[]
    for r in rows:
        r['total']=total(r)
        r['fresh']=r['observed_at'] is not None and 0<=now-r['observed_at']<=MAX_AGE
        if r['offer_state']=='active' and r['total'] is not None and r['fresh']:
            eligible.append(r['total'])
    best=min(eligible,default=None)
    if offer_limit is not None:
        best=db.execute(f"""SELECT MIN(p.price_cents+p.shipping_cents) {latest}
            AND {offer_state('o')}='active' AND o.condition='new'
            AND p.availability='in_stock' AND p.conditional=0
            AND p.price_cents IS NOT NULL AND p.shipping_cents IS NOT NULL
            AND p.observed_at BETWEEN ? AND ?""",(variant_id,now-MAX_AGE,now)).fetchone()[0]
    # Historical lows only include comparable observations, not unknown shipping or other conditions.
    low=db.execute(f"""SELECT MIN(p.price_cents+p.shipping_cents) FROM price_observations p
        JOIN manual_offers o ON o.id=p.offer_id WHERE o.variant_id=? AND o.condition='new'
        AND p.availability='in_stock' AND p.conditional=0 AND p.observed_at<=? AND {included('p')} AND {offer_state('o')}!='invalid'""",(variant_id,now)).fetchone()[0]
    result={'offers':rows,'best':None if excluded else best,'low':None if excluded else low,'variant_revision':revision,'variant_excluded':bool(excluded)}
    if offer_limit is not None:
        result['has_more']=has_more
    return result


def history(db,wish_id,offer_id,offset=0,limit=30):
    if type(offset) is not int or offset<0 or type(limit) is not int or not 1<=limit<=51:
        raise ValueError('invalid history pagination')
    row=db.execute('SELECT variant_id FROM manual_offers WHERE id=?',(offer_id,)).fetchone()
    if row is None:
        raise ValueError('unknown offer')
    require_variant(db,wish_id,row[0])
    return [dict(r) for r in db.execute("""SELECT p.*,
        COALESCE(c.revision_after,0) AS correction_revision,COALESCE(c.excluded,0) AS excluded,c.reason
        FROM price_observations p LEFT JOIN observation_changes c ON c.observation_id=p.id
        AND c.revision_after=(SELECT MAX(revision_after) FROM observation_changes WHERE observation_id=p.id)
        WHERE p.offer_id=? ORDER BY p.observed_at DESC,p.id DESC LIMIT ? OFFSET ?""",(offer_id,limit,offset))]


def observation_changes(db,wid,oid,offset=0):
    row=db.execute("""SELECT p.*,o.variant_id FROM price_observations p
        JOIN manual_offers o ON o.id=p.offer_id WHERE p.id=?""",(oid,)).fetchone()
    if row is None:
        raise ValueError('unknown observation')
    require_variant(db,wid,row['variant_id'])
    return row,db.execute("""SELECT * FROM observation_changes WHERE observation_id=?
        ORDER BY revision_after DESC LIMIT 51 OFFSET ?""",(oid,offset)).fetchall()


def reached_targets(db, now=None, offset=0, limit=50, intent=None):
    """One current best comparable offer per wish/variant; not a purchase recommendation."""
    now=int(time.time()) if now is None else now
    if type(offset) is not int or offset<0 or type(limit) is not int or not 1<=limit<=100:
        raise ValueError('invalid pagination')
    if intent not in (None,'must','want','maybe','observe'):
        raise ValueError('invalid intent')
    return [dict(r) for r in db.execute(f"""WITH eligible AS (
        SELECT w.id AS wish_id,w.title,w.intent,w.research,w.target_cents,
        v.id AS variant_id,v.description,p.manufacturer,p.model,
        o.id AS offer_id,m.name AS merchant,b.observed_at,b.price_cents+b.shipping_cents AS total,
        ROW_NUMBER() OVER(PARTITION BY w.id,v.id ORDER BY b.price_cents+b.shipping_cents,
            b.observed_at DESC,o.id) AS rank
        FROM wishes w LEFT JOIN wish_lifecycle l ON l.wish_id=w.id JOIN alternatives a ON a.wish_id=w.id
        JOIN variants v ON v.id=a.variant_id JOIN products p ON p.id=v.product_id
        JOIN manual_offers o ON o.variant_id=v.id JOIN merchants m ON m.id=o.merchant_id
        JOIN price_observations b ON b.id=(SELECT q.id FROM price_observations q
            WHERE q.offer_id=o.id AND {included('q')} ORDER BY q.observed_at DESC,q.id DESC LIMIT 1)
        WHERE w.archived=0 AND COALESCE(l.state,'active')='active' AND w.target_cents IS NOT NULL AND (? IS NULL OR w.intent=?)
          AND {variant_included('a')} AND {offer_state('o')}='active' AND o.condition='new' AND b.availability='in_stock' AND b.conditional=0
          AND b.price_cents IS NOT NULL AND b.shipping_cents IS NOT NULL
          AND b.observed_at BETWEEN ? AND ? AND b.price_cents+b.shipping_cents<=w.target_cents
        ) SELECT * FROM eligible WHERE rank=1 ORDER BY
        CASE intent WHEN 'must' THEN 0 WHEN 'want' THEN 1 WHEN 'maybe' THEN 2 ELSE 3 END,
        wish_id,variant_id LIMIT ? OFFSET ?""",(intent,intent,now-MAX_AGE,now,limit,offset))]
