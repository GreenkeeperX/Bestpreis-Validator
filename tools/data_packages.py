"""Versioned data-only packages, restored into separate trusted-schema databases."""
import argparse
import json
import secrets
import sqlite3
import tempfile
import time
from contextlib import closing
from email.parser import BytesParser
from email import policy
from pathlib import Path

import managed_backups as backups
from backup_db import inspect
from web_schema import open_web_db, WEB_VERSION, COMPLETE, check_layout, table_names
from private_files import check_database
from source_registry import validate_finished_check
from import_journal import validate_stats, transaction
from source_links import checked_url
from offer_validation import normalize_gtin
from manual_prices import MAX_CENTS, PRICE_AUDIT_TABLES, validate_reason, OFFER_AUDIT_TABLES, OFFER_STATES, VARIANT_AUDIT_TABLES
from list_import import unique_object
from field_validation import BASE_TEXT_LIMITS, MAX_TIMESTAMP, checked_text, valid_int

MAX_BYTES=4*1024*1024
MAX_ROWS=70000
FORMAT='bestpreis-validator.data'
VERSION=12
PERSONAL={
    'wishes':('id','title','intent','research','notes','archived','target_cents','revision'),
    'products':('id','manufacturer','model'),
    'variants':('id','product_id','description','gtin'),
    'alternatives':('wish_id','variant_id'),
    'variant_changes':('wish_id','variant_id','revision_after','excluded','replacement_variant_id','changed_at','reason'),
    'merchants':('id','name'),
    'manual_offers':('id','variant_id','merchant_id','url','condition'),
    'offer_changes':('offer_id','revision_after','state','replacement_id','changed_at','reason'),
    'price_observations':('id','offer_id','observed_at','price_cents','shipping_cents','availability','conditional','source'),
    'observation_changes':('observation_id','revision_after','excluded','changed_at','reason'),
    'wish_lifecycle':('wish_id','state','priority','reviewed_at'),
    'wish_decisions':('id','wish_id','action','old_state','new_state','old_archived','new_archived','decided_at'),
    'imported_links':('url','wish_id','source','imported_at'),
    'source_evidence':('wish_id','url','source','imported_at'),
    'import_batches':('id','created_at','updated_at','status','source','total','duplicates','rejected','row_count','offset','target_id','target_revision','preview_key','preview_hashes'),
    'import_entries':('batch_id','position','url','title','source','status','wish_id','decided_at'),
    'source_changes':('id','wish_id','url','source','imported_at','action','changed_at','undo_of'),
    'organization_labels':('id','kind','name','name_key','revision'),
    'wish_labels':('wish_id','label_id','kind'),
    'organization_changes':('id','wish_id','label_id','action','changed_at'),
    'wish_reminders':('wish_id','due_date'),
    'reminder_changes':('id','wish_id','old_date','new_date','changed_at'),
    'reminder_preferences':('id','review_days'),
    'saved_views':('id','name','name_key','view_state','revision'),
    'purchase_plans':('wish_id','planned_start','planned_end','quantity','urgency','unit_estimate_cents'),
    'personal_budgets':('id','kind','scope_key','budget_cents','revision'),
    'purchase_history':('id','wish_id','purchased_on','quantity','paid_cents','merchant_text','discount_cents','cashback_cents','planned_unit_cents','voided','revision'),
    'purchase_changes':('purchase_id','revision_after','old_cashback','new_cashback','old_voided','new_voided','changed_at'),
    'purchase_replacements':('original_id','replacement_id','original_revision','changed_at','reason'),
}
SYNC={'source_checks':('source_id','status','started_at','finished_at','last_success','next_at','duration_ms','http_status')}
TABLES={'personal':PERSONAL,'sync':SYNC}
MARKERS={'web_schema','price_component','lifecycle_component','source_component'}
ORG_TABLES={'organization_labels','wish_labels','organization_changes'}
from review_reminders import TABLES as REMINDER_TABLES, parse_date, review_days
from saved_views import TABLES as VIEW_TABLES, decode_state, normalized_name
from purchase_planning import TABLES as PLANNING_TABLES, validate as validate_plan
from personal_budgets import TABLES as BUDGET_TABLES, validate as validate_budget
from purchase_history import TABLES as HISTORY_TABLES, AUDIT_TABLES as PURCHASE_AUDIT_TABLES, REPLACEMENT_TABLES as PURCHASE_REPLACEMENT_TABLES, validate as validate_purchase
SEQUENCES={'import_batches','source_changes','organization_labels','organization_changes','reminder_changes','saved_views','personal_budgets','purchase_history'}
TEXT_LIMIT={**BASE_TEXT_LIMITS,
            'gtin':14,'imported_at':40,'intent':30,'research':30,'state':30,'action':30,'old_state':30,'new_state':30,
            'status':30,'condition':30,'availability':30,'source_id':40,'kind':20,'name_key':240,'due_date':10,'old_date':10,'new_date':10,'view_state':8192,'planned_start':10,'planned_end':10,'scope_key':19,'purchased_on':10,'merchant_text':200,'reason':500}
TIMES={'created_at','updated_at','decided_at','reviewed_at','observed_at','changed_at','started_at','finished_at','last_success','next_at'}
NULLABLE={'replacement_variant_id','replacement_id','discount_cents','planned_unit_cents','planned_start','planned_end','quantity','urgency','unit_estimate_cents','old_date','new_date','target_cents','gtin','price_cents','shipping_cents','conditional','priority','reviewed_at','target_id','target_revision',
          'preview_key','preview_hashes','wish_id','decided_at','undo_of','finished_at','last_success','duration_ms','http_status'}


def schema_guard():
    if WEB_VERSION!=15 or set(PERSONAL)|set(SYNC)|MARKERS!=COMPLETE:
        raise ValueError('data package schema requires review')


def encode(data):
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    if len(raw)>MAX_BYTES:
        raise ValueError('package size limit')
    return raw


def package_rows(db,table,columns):
    # Shared projection: do not read transient preview secrets.
    projection=','.join('NULL' if table=='import_batches' and c in ('preview_key','preview_hashes') else c for c in columns)
    query='SELECT '+projection+' FROM '+table
    if table=='source_checks':
        query+=" WHERE status!='running'"
    return db.execute(query+' ORDER BY rowid')


def check_row(table,columns,row,index):
    try:
        validate_row(table,columns,row)
    except (ValueError,TypeError,RecursionError):
        raise ValueError(f'invalid package row: {table} #{index}') from None


def read_sequences(db):
    result={}
    for name,seq in db.execute('SELECT name,seq FROM sqlite_sequence'):
        if name not in SEQUENCES:
            continue
        if name in result or not valid_int(seq):
            raise ValueError('invalid package sequence: '+name)
        if seq<db.execute('SELECT COALESCE(MAX(id),0) FROM '+name).fetchone()[0]:
            raise ValueError('invalid package sequence floor: '+name)
        result[name]=seq
    return result


def export(db,kind):
    schema_guard()
    tables=TABLES[kind]
    data={'format':FORMAT,'version':VERSION,'web_schema':WEB_VERSION,'kind':kind,'created_at':int(time.time()),'tables':{},'sequences':{}}
    count=0
    # Bound rows and encoded size progressively before assembling final JSON.
    size=0
    db.execute('BEGIN')
    try:
        for table,columns in tables.items():
            rows=[]
            for index,row in enumerate(package_rows(db,table,columns),1):
                value=list(row)
                check_row(table,columns,value,index)
                count+=1
                size+=len(encode(value))+1
                if count>MAX_ROWS or size>MAX_BYTES:
                    raise ValueError('package capacity exceeded; use full backup')
                rows.append(value)
            data['tables'][table]=rows
        if kind=='personal':
            data['sequences']=read_sequences(db)
    finally:
        db.rollback()
    raw=encode(data)
    # Check the actual exported snapshot in a fresh schema, outside the live read lock.
    validated=decode(raw,kind)
    if kind=='personal':
        preview_personal(validated)
    return raw


def read_upload(content_type,body):
    if not content_type or len(content_type)>250 or '\r' in content_type or '\n' in content_type:
        raise ValueError('invalid upload')
    msg=BytesParser(policy=policy.default).parsebytes(b'Content-Type: '+content_type.encode('ascii')+b'\r\nMIME-Version: 1.0\r\n\r\n'+body)
    if msg.defects or msg.get_content_type()!='multipart/form-data' or not msg.is_multipart():
        raise ValueError('invalid upload')
    result={}
    for part in msg.iter_parts():
        key=part.get_param('name',header='content-disposition')
        if part.defects or part.is_multipart() or part.get_content_disposition()!='form-data' or part.get('Content-Transfer-Encoding') is not None or key not in ('csrf','kind','file') or key in result:
            raise ValueError('invalid upload part')
        payload=part.get_payload(decode=True)
        if payload is None:
            raise ValueError('invalid payload')
        if key=='file':
            if not part.get_filename() or not part.get_filename().lower().endswith('.json') or not 0<len(payload)<=MAX_BYTES:
                raise ValueError('invalid package file')
            result['raw']=payload
            # Keep a marker to detect a duplicate file part.
            result['file']=True
        else:
            if part.get_filename() is not None or len(payload)>1024:
                raise ValueError('invalid upload field')
            result[key]=payload.decode('utf-8')
    if set(result)!={'csrf','kind','raw','file'}:
        raise ValueError('missing upload fields')
    return result


def validate_row(table,columns,row):
    if not isinstance(row,list) or len(row)!=len(columns):
        raise ValueError('invalid row shape')
    r=dict(zip(columns,row))
    for col,value in r.items():
        if col in ('preview_key','preview_hashes'):
            if value is not None:
                raise ValueError('preview keys not allowed')
            continue
        if value is None:
            if col not in NULLABLE:
                raise ValueError('unexpected null')
            continue
        if col in TEXT_LIMIT:
            checked_text(value,TEXT_LIMIT[col],allow_blank=col in ('notes','merchant_text'))
            if col=='url' and checked_url(value)!=value:
                raise ValueError('invalid URL')
            if col=='gtin' and normalize_gtin(value)!=value:
                raise ValueError('invalid GTIN')
            if col=='imported_at':
                # SQLite DEFAULT CURRENT_TIMESTAMP is always UTC text.
                from datetime import datetime
                if len(value)!=19 or datetime.strptime(value,'%Y-%m-%d %H:%M:%S').strftime('%Y-%m-%d %H:%M:%S')!=value:
                    raise ValueError('invalid import timestamp')
        elif col in TIMES:
            if not valid_int(value,0,MAX_TIMESTAMP):
                raise ValueError('invalid timestamp')
        elif not valid_int(value,1 if col=='id' or col.endswith('_id') or col=='undo_of' else 0):
            raise ValueError('invalid integer')
    if table in ('wish_reminders','reminder_changes'):
        for col in ('due_date','old_date','new_date'):
            if col in r and r[col] is not None and parse_date(r[col]) is None:
                raise ValueError('invalid reminder date')
    if table=='reminder_preferences':
        review_days(r['review_days'])
    if table=='variant_changes' and (r['wish_id'] is None or r['revision_after']<1 or r['excluded'] not in (0,1) or (r['replacement_variant_id'] is not None and (not r['excluded'] or r['replacement_variant_id']<=r['variant_id'])) or validate_reason(r['reason'])!=r['reason']):
        raise ValueError('invalid variant correction')
    if table=='purchase_replacements' and (r['replacement_id'] is None or r['original_id']>=r['replacement_id'] or r['original_revision']<1 or validate_reason(r['reason'])!=r['reason']):
        raise ValueError('invalid purchase replacement')
    if table=='offer_changes' and (r['revision_after']<1 or r['state'] not in OFFER_STATES or (r['state']=='invalid')!=(r['replacement_id'] is not None) or validate_reason(r['reason'])!=r['reason']):
        raise ValueError('invalid offer correction')
    if table=='observation_changes' and (r['revision_after']<1 or r['excluded'] not in (0,1) or validate_reason(r['reason'])!=r['reason']):
        raise ValueError('invalid observation correction')
    if table=='purchase_history':
        validate_purchase(*(r[k] for k in ('purchased_on','quantity','paid_cents','merchant_text','discount_cents','cashback_cents','planned_unit_cents','voided')))
    if table=='personal_budgets':
        validate_budget(r['kind'],r['scope_key'],r['budget_cents'])
    if table=='purchase_plans':
        validate_plan(*(r[k] for k in ('planned_start','planned_end','quantity','urgency','unit_estimate_cents')))
    if table=='saved_views':
        if normalized_name(r['name'])!=(r['name'],r['name_key']):
            raise ValueError('invalid view name')
        decode_state(r['view_state'])
    if table=='organization_labels':
        from organization import normalized,KINDS
        if r['kind'] not in KINDS or normalized(r['name'])!=(r['name'],r['name_key']):
            raise ValueError('invalid organization label')
    if table=='price_observations' and any(r[c] is not None and r[c]>MAX_CENTS for c in ('price_cents','shipping_cents')):
        raise ValueError('invalid price')
    if table=='wish_decisions' and (r['action'] not in ('keep','defer','discard','done','archive','restore') or any(r[c] not in ('active','deferred','done','discarded') for c in ('old_state','new_state')) or any(r[c] not in (0,1) for c in ('old_archived','new_archived'))):
        raise ValueError('invalid decision')
    if table=='import_batches':
        validate_stats(*(r[k] for k in ('total','duplicates','rejected','row_count')))
    if table=='source_checks':
        validate_finished_check(*(r[k] for k in SYNC['source_checks']))


def decode(raw,kind):
    schema_guard()
    if kind not in TABLES or not isinstance(raw,bytes) or not 0<len(raw)<=MAX_BYTES:
        raise ValueError('invalid package')
    data=json.loads(raw.decode('utf-8'),object_pairs_hook=unique_object)
    if not isinstance(data,dict) or set(data)!={'format','version','web_schema','kind','created_at','tables','sequences'} or data['format']!=FORMAT or type(data['version']) is not int or type(data['web_schema']) is not int or (data['version'],data['web_schema']) not in ((1,4),(2,5),(3,6),(4,7),(5,8),(6,9),(7,10),(8,11),(9,12),(10,13),(11,14),(VERSION,WEB_VERSION)) or data['kind']!=kind or not valid_int(data['created_at'],0,253402300799):
        raise ValueError('unsupported manifest')
    tables=TABLES[kind]
    legacy=data['version']<VERSION
    missing=set()
    for introduced,tables_added in ((2,ORG_TABLES),(3,REMINDER_TABLES),(4,VIEW_TABLES),(5,PLANNING_TABLES),(6,BUDGET_TABLES),(7,HISTORY_TABLES),(8,PURCHASE_AUDIT_TABLES),(9,PRICE_AUDIT_TABLES),(10,OFFER_AUDIT_TABLES),(11,PURCHASE_REPLACEMENT_TABLES),(12,VARIANT_AUDIT_TABLES)):
        if data['version']<introduced:
            missing |= tables_added
    if kind=='personal':
        tables={k:v for k,v in tables.items() if k not in missing}
    if not isinstance(data['tables'],dict) or set(data['tables'])!=set(tables) or not isinstance(data['sequences'],dict) or set(data['sequences'])-((SEQUENCES-missing) if kind=='personal' else set()):
        raise ValueError('invalid table set')
    if any(not valid_int(v) for v in data['sequences'].values()):
        raise ValueError('invalid sequence')
    count=0
    for table,columns in tables.items():
        rows=data['tables'][table]
        if not isinstance(rows,list):
            raise ValueError('invalid rows')
        count+=len(rows)
        if count>MAX_ROWS:
            raise ValueError('row limit')
        for index,row in enumerate(rows,1):
            check_row(table,columns,row,index)
    if kind=='sync':
        rows=data['tables']['source_checks']
        if len({r[0] for r in rows})!=len(rows):
            raise ValueError('duplicate source')
    if legacy:
        if kind=='personal':
            data['tables'].update({k:[] for k in missing})
        data.update(version=VERSION,web_schema=WEB_VERSION)
    return data


def checked_data(data,kind=None):
    """Revalidate direct dict callers too; decoded data remains mutable."""
    if not isinstance(data,dict) or not isinstance(data.get('kind'),str):
        raise ValueError('invalid package')
    return decode(encode(data),data['kind'] if kind is None else kind)


def insert_personal(db,data):
    """Only into an empty database created from the application's own schema."""
    return insert_validated_personal(db,checked_data(data,'personal'))


def insert_validated_personal(db,data):
    if db.in_transaction:
        raise ValueError('unexpected restore transaction')
    with transaction(db):
        if any(db.execute('SELECT 1 FROM '+table+' LIMIT 1').fetchone() for table in PERSONAL):
            raise ValueError('personal restore requires empty database')
        for table,columns in PERSONAL.items():
            db.executemany('INSERT INTO '+table+'('+','.join(columns)+') VALUES ('+','.join('?' for _ in columns)+')',data['tables'][table])
        for table,value in data['sequences'].items():
            current=db.execute('SELECT seq FROM sqlite_sequence WHERE name=?',(table,)).fetchone()
            if current and current[0]>value:
                raise ValueError('invalid sequence floor')
            if current:
                db.execute('UPDATE sqlite_sequence SET seq=? WHERE name=?',(value,table))
            else:
                db.execute('INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)',(table,value))
        if db.execute("SELECT count(*) FROM import_batches WHERE status='open'").fetchone()[0]>4 or db.execute('SELECT count(*) FROM import_batches').fetchone()[0]>30:
            raise ValueError('journal capacity')
        inspect(db)


def preview_personal(data):
    with tempfile.TemporaryDirectory(prefix='bpv-package-') as tmp:
        with closing(open_web_db(Path(tmp)/'preview.sqlite')) as dest:
            insert_validated_personal(dest,data)
    return {'rows':sum(len(v) for v in data['tables'].values()),'existing':0,'conflicts':[]}


def preview(db,data):
    return preview_validated(db,checked_data(data))


def preview_validated(db,data):
    if data['kind']=='personal':
        return preview_personal(data)
    rows=data['tables']['source_checks']
    conflicts=sorted(r[0] for r in rows if db.execute('SELECT 1 FROM source_checks WHERE source_id=?',(r[0],)).fetchone() is not None)
    return {'rows':len(rows),'existing':len(conflicts),'conflicts':conflicts}


def restore(db_path,data,expected=None):
    """Create a separate copy. Never write the active database."""
    data=checked_data(data)
    with backups.locked(db_path) as root:
        if len(backups.entries(root))>=backups.MAX_FILES:
            raise ValueError('backup directory full')
        name=backups.new_name('restore')
        with tempfile.TemporaryDirectory(prefix='.package-',dir=root) as tmp:
            work=Path(tmp)/'work.sqlite'
            if data['kind']=='sync':
                backups.copy_checked(db_path,work)
            with closing(open_web_db(work)) as db:
                if data['kind']=='personal':
                    insert_validated_personal(db,data)
                else:
                    # Recheck against the exact copied snapshot, not merely a
                    # prior connection to the live database.
                    if expected is not None and preview_validated(db,data)!=expected:
                        raise ValueError('source conflicts changed')
                    with db:
                        cols=SYNC['source_checks']
                        # Source data is historical; preserve all existing local rows.
                        # Never resume a running operation from an imported package.
                        db.execute("UPDATE source_checks SET status='timeout',finished_at=MAX(started_at,?) WHERE status='running'",(int(time.time()),))
                        db.executemany('INSERT INTO source_checks('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+') ON CONFLICT(source_id) DO NOTHING',data['tables']['source_checks'])
                        inspect(db)
            backups.copy_checked(work,root/name)
        return name


def diagnose(path,kind,*,timeout=30,max_examples=20):
    """Read-only scalar compatibility scan, independent of JSON capacity.

    Not a migration, repair, backup or proof of full restore compatibility.
    Only counts, trusted table names and row ordinals are returned.
    """
    schema_guard()
    if kind not in TABLES:
        raise ValueError('invalid package kind')
    deadline=time.monotonic()+timeout
    path=check_database(path)
    result={'kind':kind,'checked_rows':0,'invalid_rows':0,'examples':[],
            'sequences_ok':True}
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.set_progress_handler(lambda:int(time.monotonic()>=deadline),1000)
        db.execute('BEGIN')
        check_layout(db,db.execute('PRAGMA user_version').fetchone()[0],table_names(db))
        if db.execute('SELECT version FROM web_schema WHERE id=1').fetchone()!=(WEB_VERSION,):
            raise ValueError('diagnosis requires current web schema')
        for table,columns in TABLES[kind].items():
            for index,row in enumerate(package_rows(db,table,columns),1):
                if time.monotonic()>=deadline:
                    raise TimeoutError('diagnosis time limit')
                result['checked_rows']+=1
                try:
                    check_row(table,columns,list(row),index)
                except ValueError:
                    result['invalid_rows']+=1
                    if len(result['examples'])<max_examples:
                        result['examples'].append({'table':table,'row':index})
        if kind=='personal':
            try:
                read_sequences(db)
            except ValueError:
                result['sequences_ok']=False
        if time.monotonic()>=deadline:
            raise TimeoutError('diagnosis time limit')
    return result


def main():
    parser=argparse.ArgumentParser(description='Read-only package field diagnosis (current web schema)')
    parser.add_argument('--check-db',required=True,type=Path)
    parser.add_argument('--kind',required=True,choices=tuple(TABLES))
    args=parser.parse_args()
    try:
        report=diagnose(args.check_db,args.kind)
    except (OSError,ValueError,sqlite3.Error):
        parser.exit(2,'Diagnosis incomplete: database, schema, access or time limit error.\n')
    print(json.dumps(report,ensure_ascii=False))
    return 1 if report['invalid_rows'] or not report['sequences_ok'] else 0


if __name__=='__main__':
    raise SystemExit(main())
