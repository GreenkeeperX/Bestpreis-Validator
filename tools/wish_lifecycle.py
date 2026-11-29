"""Versioned additive wish lifecycle, review history and sorted overview."""
from revision_guard import NEXT_REVISION
from field_validation import MAX_TIMESTAMP, valid_int
from manual_prices import included, offer_state, variant_included
import sqlite3
import time
from datetime import datetime
from review_reminders import get_review_days

STATES={'active':'Aktiv','deferred':'Zurückgestellt','done':'Erledigt','discarded':'Verworfen'}
PRIORITIES={1:'Niedrig',2:'Mittel',3:'Hoch'}
ACTIONS={'keep':'Behalten / geprüft','defer':'Zurückstellen','discard':'Verwerfen','done':'Erledigt','archive':'Archivieren','restore':'Reaktivieren'}
SORTS={'title':'w.title COLLATE NOCASE','intent':"CASE w.intent WHEN 'must' THEN 1 WHEN 'want' THEN 2 WHEN 'maybe' THEN 3 ELSE 4 END",
       'research':"CASE w.research WHEN 'idea' THEN 1 WHEN 'research' THEN 2 WHEN 'shortlist' THEN 3 ELSE 4 END",
       'state':"CASE WHEN w.archived=1 THEN 5 ELSE CASE COALESCE(l.state,'active') WHEN 'active' THEN 1 WHEN 'deferred' THEN 2 WHEN 'done' THEN 3 ELSE 4 END END",'priority':'l.priority','target':'w.target_cents',
       'reviewed':'l.reviewed_at','id':'w.id','price':'current_price'}


def init_lifecycle(db, *, managed=False):
    """Initialize component within a caller transaction, or atomically on its own."""
    if managed:
        if not db.in_transaction:
            raise ValueError('migration transaction required')
        return _init_lifecycle(db)
    try:
        db.execute('BEGIN IMMEDIATE')
        _init_lifecycle(db)
        db.commit()
    except BaseException:
        db.rollback()
        raise


def _init_lifecycle(db):
    db.execute('CREATE TABLE IF NOT EXISTS lifecycle_component(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL)')
    db.execute('INSERT INTO lifecycle_component VALUES(1,1) ON CONFLICT(id) DO NOTHING')
    if db.execute('SELECT version FROM lifecycle_component WHERE id=1').fetchone()[0]!=1:
        raise ValueError('unsupported lifecycle component schema')
    db.execute("""CREATE TABLE IF NOT EXISTS wish_lifecycle(
        wish_id INTEGER PRIMARY KEY REFERENCES wishes(id),
        state TEXT NOT NULL CHECK(state IN ('active','deferred','done','discarded')),
        priority INTEGER CHECK(priority IN (1,2,3)), reviewed_at INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS wish_decisions(
        id INTEGER PRIMARY KEY,wish_id INTEGER NOT NULL REFERENCES wishes(id),
        action TEXT NOT NULL,old_state TEXT NOT NULL,new_state TEXT NOT NULL,
        old_archived INTEGER NOT NULL,new_archived INTEGER NOT NULL,decided_at INTEGER NOT NULL)""")
    db.execute('CREATE INDEX IF NOT EXISTS wish_decisions_wish ON wish_decisions(wish_id,id DESC)')


def decide(db, selections, action, now=None):
    """Atomic explicit selection. One stale revision rolls back the entire batch."""
    if action not in ACTIONS or not 1<=len(selections)<=50:
        raise ValueError('invalid action or selection')
    if any(not valid_int(w,1) or not valid_int(r) for w,r in selections):
        raise ValueError('invalid selection')
    if len({w for w,r in selections})!=len(selections):
        raise ValueError('duplicate selection')
    now=int(time.time()) if now is None else now
    if not valid_int(now,0,MAX_TIMESTAMP):
        raise ValueError('invalid decision timestamp')
    try:
        db.execute('BEGIN IMMEDIATE')
        for wid,rev in selections:
            row=db.execute("""SELECT w.archived,w.revision,COALESCE(l.state,'active') AS state
                FROM wishes w LEFT JOIN wish_lifecycle l ON l.wish_id=w.id WHERE w.id=?""",(wid,)).fetchone()
            if row is None or row['revision']!=rev:
                raise ValueError('wish missing or revision conflict')
            state,archived=row['state'],row['archived']
            new_state,new_archived=state,archived
            if action=='restore':
                new_state,new_archived='active',0
            elif action=='archive':
                new_archived=1
            elif action in ('defer','discard','done'):
                new_state={'defer':'deferred','discard':'discarded','done':'done'}[action]
            elif action=='keep' and (state!='active' or archived):
                raise ValueError('reactivate explicitly')
            db.execute(f'UPDATE wishes SET archived=?,revision={NEXT_REVISION} WHERE id=?',(new_archived,wid))
            db.execute("""INSERT INTO wish_lifecycle(wish_id,state,reviewed_at) VALUES(?,?,?)
                ON CONFLICT(wish_id) DO UPDATE SET state=excluded.state,reviewed_at=excluded.reviewed_at""",
                (wid,new_state,now))
            db.execute("""INSERT INTO wish_decisions(wish_id,action,old_state,new_state,old_archived,new_archived,decided_at)
                VALUES(?,?,?,?,?,?,?)""",(wid,action,state,new_state,archived,new_archived,now))
        db.commit()
    except BaseException:
        db.rollback()
        raise


def set_priority(db,wid,rev,priority):
    if not valid_int(wid,1) or not valid_int(rev):
        raise ValueError('invalid selection')
    if priority is not None and (type(priority) is not int or priority not in PRIORITIES):
        raise ValueError('invalid priority')
    with db:
        cur=db.execute(f'UPDATE wishes SET revision={NEXT_REVISION} WHERE id=? AND revision=?',(wid,rev))
        if cur.rowcount!=1:
            raise ValueError('wish missing or revision conflict')
        db.execute("""INSERT INTO wish_lifecycle(wish_id,state,priority) VALUES(?,'active',?)
            ON CONFLICT(wish_id) DO UPDATE SET priority=excluded.priority""",(wid,priority))


def list_wishes(db, *, archived=False, review=False, search='', intent='', sort='id', direction='desc', offset=0, now=None, state='', organization=False, category='', project='', tag='', reminders=False, reminder_filter='', group_by=''):
    sorts=SORTS|({'category':"(SELECT o.name_key FROM wish_labels x JOIN organization_labels o ON o.id=x.label_id WHERE x.wish_id=w.id AND x.kind='category')",'project':"(SELECT o.name_key FROM wish_labels x JOIN organization_labels o ON o.id=x.label_id WHERE x.wish_id=w.id AND x.kind='project')"} if organization else {})
    if group_by not in ('','category','project') or (group_by and not organization):
        raise ValueError('invalid grouping')
    if reminders:
        sorts['reminder']='r.due_date'
    if reminder_filter not in ('','due','future','none') or (reminder_filter and not reminders):
        raise ValueError('invalid reminder filter')
    if sort not in sorts or direction not in ('asc','desc') or intent not in ('','must','want','maybe','observe') or state not in ('',*STATES,'archived'):
        raise ValueError('invalid filter or sort')
    if type(offset) is not int or offset<0:
        raise ValueError('invalid offset')
    now=int(time.time()) if now is None else now
    where=["(w.archived=1 OR COALESCE(l.state,'active')!='active')" if archived else "(w.archived=0 AND COALESCE(l.state,'active')='active')",
           "instr(casefold(w.title),casefold(?))>0"]
    db.create_function('casefold',1,lambda s:s.casefold() if s is not None else None)
    args=[search]
    if intent:
        where.append('w.intent=?')
        args.append(intent)
    if state:
        if state=='archived':
            where.append('w.archived=1')
        else:
            where.append("COALESCE(l.state,'active')=?")
            args.append(state)
    if reminders:
        today=datetime.fromtimestamp(now).date().isoformat()
        due="(w.archived=0 AND COALESCE(l.state,'active') IN ('active','deferred') AND r.due_date<=?)"
        if review and not archived:
            where[0]="w.archived=0"
            where.append("((COALESCE(l.state,'active')='active' AND (l.reviewed_at IS NULL OR l.reviewed_at<?)) OR "+due+")")
            args.extend((now-get_review_days(db)*86400,today))
        elif review:
            where.append('(l.reviewed_at IS NULL OR l.reviewed_at<?)')
            args.append(now-get_review_days(db)*86400)
        if reminder_filter=='due':
            where.append(due)
            args.append(today)
        elif reminder_filter=='future':
            where.append('r.due_date>?')
            args.append(today)
        elif reminder_filter=='none':
            where.append('r.due_date IS NULL')
    elif review:
        where.append('(l.reviewed_at IS NULL OR l.reviewed_at<?)')
        args.append(now-180*86400)
    extra=''
    if organization:
        for kind,value in [('category',category),('project',project),('tag',tag)]:
            if value=='none' and kind!='tag':
                where.append('NOT EXISTS(SELECT 1 FROM wish_labels x WHERE x.wish_id=w.id AND x.kind=?)')
                args.append(kind)
            elif value:
                lid=int(value)
                if lid<=0 or db.execute('SELECT 1 FROM organization_labels WHERE id=? AND kind=?',(lid,kind)).fetchone() is None:
                    raise ValueError('unknown organization filter')
                where.append('EXISTS(SELECT 1 FROM wish_labels x WHERE x.wish_id=w.id AND x.label_id=?)')
                args.append(lid)
        extra=",(SELECT o.name FROM wish_labels x JOIN organization_labels o ON o.id=x.label_id WHERE x.wish_id=w.id AND x.kind='category') AS category_name,(SELECT o.name FROM wish_labels x JOIN organization_labels o ON o.id=x.label_id WHERE x.wish_id=w.id AND x.kind='project') AS project_name"
    if reminders:
        extra+=',r.due_date AS reminder_date'
    group_fields=''
    group_order=''
    if group_by:
        group_key=sorts[group_by]
        group_id=f"(SELECT x.label_id FROM wish_labels x WHERE x.wish_id=w.id AND x.kind='{group_by}')"
        extra+=f',c.group_count AS group_count,{group_id} AS group_id'
        group_fields=f',{group_key} AS group_value,COUNT(*) OVER (PARTITION BY {group_key}) AS group_count'
        group_order='(group_value IS NULL),group_value ASC,'
    join=' LEFT JOIN wish_reminders r ON r.wish_id=w.id' if reminders else ''
    expr=sorts[sort]
    if sort=='title':
        expr='casefold(w.title)'
    price=f"""(SELECT MIN(b.price_cents+b.shipping_cents) FROM alternatives a
         JOIN manual_offers o ON o.variant_id=a.variant_id
         JOIN price_observations b ON b.id=(SELECT q.id FROM price_observations q WHERE q.offer_id=o.id AND {included('q')} ORDER BY q.observed_at DESC,q.id DESC LIMIT 1)
         WHERE a.wish_id=w.id AND {variant_included('a')} AND {offer_state('o')}='active' AND o.condition='new' AND b.availability='in_stock' AND b.conditional=0
         AND b.price_cents IS NOT NULL AND b.shipping_cents IS NOT NULL AND b.observed_at BETWEEN ? AND ?)"""
    source=f"FROM wishes w LEFT JOIN wish_lifecycle l ON l.wish_id=w.id{join}"
    filtered=f"{source} WHERE {' AND '.join(where)}"
    # Materialize at most 51 page IDs before computing display-only prices.
    # Price sorting is different: compute the complete filtered price key once.
    # SQLite >=3.35 supports MATERIALIZED (Python 3.12/3.13 CI).
    order=f"{group_order}"+('' if sort=='id' else '(sort_value IS NULL),')+f"sort_value {direction},page_id DESC"
    if sort=='price':
        cte=f"""candidates AS MATERIALIZED (
            SELECT w.id AS page_id,{price} AS sort_value{group_fields} {filtered}
        ), selected AS MATERIALIZED (
            SELECT * FROM candidates ORDER BY {order} LIMIT 51 OFFSET ?
        )"""
        display_price='c.sort_value'
        params=(now-86400,now,*args,offset)
    else:
        cte=f"""selected AS MATERIALIZED (
            SELECT w.id AS page_id,{expr} AS sort_value{group_fields} {filtered}
            ORDER BY {order} LIMIT 51 OFFSET ?
        )"""
        display_price=price
        params=(*args,offset,now-86400,now)
    return db.execute(f"""WITH {cte}
        SELECT w.*,COALESCE(l.state,'active') AS lifecycle,l.priority,l.reviewed_at,
        {display_price} AS current_price{extra}
        FROM selected c JOIN wishes w ON w.id=c.page_id
        LEFT JOIN wish_lifecycle l ON l.wish_id=w.id{join}
        ORDER BY {order}""",params).fetchall()
