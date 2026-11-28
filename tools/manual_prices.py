"""Manual price tracking. No fetching; comparisons scoped to one explicit variant."""
import sqlite3
import time
from offer_validation import normalize_gtin

MAX_CENTS = 99_999_999_999
MAX_AGE = 86400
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


def text_value(s, limit=200):
    if not isinstance(s,str) or not s.strip() or len(s.strip())>limit or '\x00' in s:
        raise ValueError('missing or invalid text')
    return s.strip()


def add_alternative(db,wish_id,manufacturer,model,description,gtin=None):
    fields=[text_value(x) for x in (manufacturer,model,description)]
    normalized=normalize_gtin(gtin) if gtin else None
    if gtin and normalized is None:
        raise ValueError('invalid GTIN')
    # No fuzzy matching or silently linking conflicting identifiers.
    with db:
        p=db.execute('INSERT INTO products(manufacturer,model) VALUES (?,?)',fields[:2]).lastrowid
        v=db.execute('INSERT INTO variants(product_id,description,gtin) VALUES (?,?,?)',(p,fields[2],normalized)).lastrowid
        db.execute('INSERT INTO alternatives(wish_id,variant_id) VALUES (?,?)',(wish_id,v))
    return v


def require_variant(db,wish_id,variant_id):
    if db.execute('SELECT 1 FROM alternatives WHERE wish_id=? AND variant_id=?',(wish_id,variant_id)).fetchone() is None:
        raise ValueError('variant not linked to wish')


def add_offer(db,wish_id,variant_id,merchant,url,condition):
    require_variant(db,wish_id,variant_id)
    merchant=text_value(merchant)
    if condition not in CONDITIONS or not isinstance(url,str) or not url or len(url)>2048:
        raise ValueError('invalid offer')
    # URL syntax is checked by the web boundary; never fetched here.
    with db:
        db.execute('INSERT INTO merchants(name) VALUES (?) ON CONFLICT(name) DO NOTHING',(merchant,))
        mid=db.execute('SELECT id FROM merchants WHERE name=?',(merchant,)).fetchone()[0]
        return db.execute('INSERT INTO manual_offers(variant_id,merchant_id,url,condition) VALUES (?,?,?,?)',
                          (variant_id,mid,url,condition)).lastrowid


def record(db,wish_id,offer_id,price,shipping,availability,conditional,now=None):
    for amount in (price,shipping):
        if amount is not None and (type(amount) is not int or not 0<=amount<=MAX_CENTS):
            raise ValueError('invalid amount')
    if availability not in AVAILABILITY or (conditional is not None and type(conditional) is not bool):
        raise ValueError('invalid status')
    now=int(time.time()) if now is None else now
    if type(now) is not int or now<0:
        raise ValueError('invalid timestamp')
    with db:
        row=db.execute('SELECT variant_id FROM manual_offers WHERE id=?',(offer_id,)).fetchone()
        if row is None:
            raise ValueError('unknown offer')
        require_variant(db,wish_id,row[0])
        return db.execute("""INSERT INTO price_observations(offer_id,observed_at,price_cents,shipping_cents,availability,conditional)
            VALUES (?,?,?,?,?,?)""",(offer_id,now,price,shipping,availability,conditional)).lastrowid


def total(row):
    if (row['condition']!='new' or row['availability']!='in_stock' or row['conditional']!=0
        or row['price_cents'] is None or row['shipping_cents'] is None):
        return None
    return row['price_cents']+row['shipping_cents']


def overview(db,wish_id,variant_id,now=None):
    require_variant(db,wish_id,variant_id)
    now=int(time.time()) if now is None else now
    rows=[dict(r) for r in db.execute("""SELECT o.id AS offer_id,o.condition,o.url,m.name AS merchant,
        p.id AS observation_id,p.observed_at,p.price_cents,p.shipping_cents,p.availability,p.conditional
        FROM manual_offers o JOIN merchants m ON m.id=o.merchant_id
        LEFT JOIN price_observations p ON p.id=(SELECT id FROM price_observations
            WHERE offer_id=o.id ORDER BY observed_at DESC,id DESC LIMIT 1)
        WHERE o.variant_id=? ORDER BY o.id""",(variant_id,))]
    eligible=[]
    for r in rows:
        r['total']=total(r)
        r['fresh']=r['observed_at'] is not None and 0<=now-r['observed_at']<=MAX_AGE
        if r['total'] is not None and r['fresh']:
            eligible.append(r['total'])
    # Historical lows only include comparable observations, not unknown shipping or other conditions.
    low=db.execute("""SELECT MIN(p.price_cents+p.shipping_cents) FROM price_observations p
        JOIN manual_offers o ON o.id=p.offer_id WHERE o.variant_id=? AND o.condition='new'
        AND p.availability='in_stock' AND p.conditional=0 AND p.observed_at<=?""",(variant_id,now)).fetchone()[0]
    return {'offers':rows,'best':min(eligible,default=None),'low':low}


def history(db,wish_id,offer_id):
    row=db.execute('SELECT variant_id FROM manual_offers WHERE id=?',(offer_id,)).fetchone()
    if row is None:
        raise ValueError('unknown offer')
    require_variant(db,wish_id,row[0])
    return [dict(r) for r in db.execute("""SELECT * FROM price_observations WHERE offer_id=?
        ORDER BY observed_at DESC,id DESC LIMIT 30""",(offer_id,))]


def reached_targets(db, now=None, offset=0, limit=50, intent=None):
    """One current best comparable offer per wish/variant; not a purchase recommendation."""
    now=int(time.time()) if now is None else now
    if type(offset) is not int or offset<0 or type(limit) is not int or not 1<=limit<=100:
        raise ValueError('invalid pagination')
    if intent not in (None,'must','want','maybe','observe'):
        raise ValueError('invalid intent')
    return [dict(r) for r in db.execute("""WITH eligible AS (
        SELECT w.id AS wish_id,w.title,w.intent,w.research,w.target_cents,
        v.id AS variant_id,v.description,p.manufacturer,p.model,
        o.id AS offer_id,m.name AS merchant,b.observed_at,b.price_cents+b.shipping_cents AS total,
        ROW_NUMBER() OVER(PARTITION BY w.id,v.id ORDER BY b.price_cents+b.shipping_cents,
            b.observed_at DESC,o.id) AS rank
        FROM wishes w LEFT JOIN wish_lifecycle l ON l.wish_id=w.id JOIN alternatives a ON a.wish_id=w.id
        JOIN variants v ON v.id=a.variant_id JOIN products p ON p.id=v.product_id
        JOIN manual_offers o ON o.variant_id=v.id JOIN merchants m ON m.id=o.merchant_id
        JOIN price_observations b ON b.id=(SELECT id FROM price_observations
            WHERE offer_id=o.id ORDER BY observed_at DESC,id DESC LIMIT 1)
        WHERE w.archived=0 AND COALESCE(l.state,'active')='active' AND w.target_cents IS NOT NULL AND (? IS NULL OR w.intent=?)
          AND o.condition='new' AND b.availability='in_stock' AND b.conditional=0
          AND b.price_cents IS NOT NULL AND b.shipping_cents IS NOT NULL
          AND b.observed_at BETWEEN ? AND ? AND b.price_cents+b.shipping_cents<=w.target_cents
        ) SELECT * FROM eligible WHERE rank=1 ORDER BY
        CASE intent WHEN 'must' THEN 0 WHEN 'want' THEN 1 WHEN 'maybe' THEN 2 ELSE 3 END,
        wish_id,variant_id LIMIT ? OFFSET ?""",(intent,intent,now-MAX_AGE,now,limit,offset))]
