"""Central, versioned web schema migration with pre-migration SQLite snapshot.

The base CLI schema remains user_version=2; web_schema marks the complete web
schema. All web migrations must be owned by this single transaction. Never
restore over a running database or open an untrusted uploaded SQLite database.
"""
import secrets
import sqlite3
import re
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from private_files import prepare_database

from backup_db import (snapshot, inspect, REQUIRED, PRICE_TABLES,
                       LIFECYCLE_TABLES, SOURCE_TABLES, WEB_TABLES, CHECK_TABLES, JOURNAL_TABLES, CORRECTION_TABLES, ORGANIZATION_TABLES, REMINDER_TABLES, VIEW_TABLES, PLANNING_TABLES, BUDGET_TABLES, HISTORY_TABLES, PURCHASE_AUDIT_TABLES, PRICE_AUDIT_TABLES, OFFER_AUDIT_TABLES, PURCHASE_REPLACEMENT_TABLES, VARIANT_AUDIT_TABLES)
from organization import init_organization
from review_reminders import init_reminders
from saved_views import init_views
from purchase_planning import init_planning
from personal_budgets import init_budgets
from purchase_history import init_history, init_purchase_changes, init_purchase_replacements
from source_corrections import init_corrections
from import_journal import init_journal
from source_registry import init_checks
from manual_prices import init_prices, init_observation_changes, init_offer_changes, init_variant_changes
from source_links import init_sources
from wish_lifecycle import init_lifecycle
from wish_store import SCHEMA

IMPORT_TABLES={'imported_links'}
COMPLETE=REQUIRED | PRICE_TABLES | LIFECYCLE_TABLES | SOURCE_TABLES | IMPORT_TABLES | WEB_TABLES
BASE_COMPLETE=COMPLETE
V2_COMPLETE=BASE_COMPLETE | CHECK_TABLES
V3_COMPLETE=V2_COMPLETE | JOURNAL_TABLES
V4_COMPLETE=V3_COMPLETE | CORRECTION_TABLES
V5_COMPLETE=V4_COMPLETE | ORGANIZATION_TABLES
V6_COMPLETE=V5_COMPLETE | REMINDER_TABLES
V7_COMPLETE=V6_COMPLETE | VIEW_TABLES
V8_COMPLETE=V7_COMPLETE | PLANNING_TABLES
V9_COMPLETE=V8_COMPLETE | BUDGET_TABLES
V10_COMPLETE=V9_COMPLETE | HISTORY_TABLES
V11_COMPLETE=V10_COMPLETE | PURCHASE_AUDIT_TABLES
V12_COMPLETE=V11_COMPLETE | PRICE_AUDIT_TABLES
V13_COMPLETE=V12_COMPLETE | OFFER_AUDIT_TABLES
V14_COMPLETE=V13_COMPLETE | PURCHASE_REPLACEMENT_TABLES
COMPLETE=V14_COMPLETE | VARIANT_AUDIT_TABLES
WEB_VERSION=15
MIGRATION_MAX_BYTES=128*1024*1024
MIGRATION_MAX_FILES=30
MIGRATION_TIMEOUT=30

# Keep the trusted reference independent of the migration's injectable call sites.
_REFERENCE_INITIALIZERS={fn.__name__:fn for fn in (
    init_prices,init_lifecycle,init_sources,init_checks,init_journal,init_corrections,
    init_organization,init_reminders,init_views,init_planning,init_budgets,init_history,
    init_purchase_changes,init_observation_changes,init_offer_changes,
    init_purchase_replacements,init_variant_changes)}


def table_names(db):
    return {r[0] for r in db.execute("SELECT name FROM main.sqlite_master WHERE type='table' AND name NOT GLOB 'sqlite_*'")}


def check_layout(db, version, tables):
    if version==0:
        if tables or db.execute("SELECT 1 FROM main.sqlite_master WHERE name NOT GLOB 'sqlite_*' LIMIT 1").fetchone():
            raise ValueError('refusing to initialize unrelated database')
        return
    if version not in (1,2) or not REQUIRED<=tables or tables-COMPLETE:
        raise ValueError('unsupported database layout')
    if version==1 and tables!=REQUIRED:
        raise ValueError('unsupported v1 components')
    if ('revision' in {r[1] for r in db.execute('PRAGMA table_info(wishes)')})!=(version==2):
        raise ValueError('base schema/revision mismatch')
    for component,group in [('price_component',PRICE_TABLES),('lifecycle_component',LIFECYCLE_TABLES),('source_component',SOURCE_TABLES)]:
        if tables & group:
            if not group<=tables or [tuple(r) for r in db.execute(f'SELECT id,version FROM {component}')]!=[(1,1)]:
                raise ValueError('incomplete or unsupported component schema')
    if tables & SOURCE_TABLES and not IMPORT_TABLES<=tables:
        raise ValueError('missing original import table')
    if tables & WEB_TABLES:
        marker=[tuple(r) for r in db.execute('SELECT id,version FROM web_schema')]
        if version!=2 or not ((marker==[(1,1)] and tables==BASE_COMPLETE) or (marker==[(1,2)] and tables==V2_COMPLETE) or (marker==[(1,3)] and tables==V3_COMPLETE) or (marker==[(1,4)] and tables==V4_COMPLETE) or (marker==[(1,5)] and tables==V5_COMPLETE) or (marker==[(1,6)] and tables==V6_COMPLETE) or (marker==[(1,7)] and tables==V7_COMPLETE) or (marker==[(1,8)] and tables==V8_COMPLETE) or (marker==[(1,9)] and tables==V9_COMPLETE) or (marker==[(1,10)] and tables==V10_COMPLETE) or (marker==[(1,11)] and tables==V11_COMPLETE) or (marker==[(1,12)] and tables==V12_COMPLETE) or (marker==[(1,13)] and tables==V13_COMPLETE) or (marker==[(1,14)] and tables==V14_COMPLETE) or (marker==[(1,WEB_VERSION)] and tables==COMPLETE)):
            raise ValueError('incomplete or unsupported web schema')
    elif tables & (CHECK_TABLES | JOURNAL_TABLES | CORRECTION_TABLES | ORGANIZATION_TABLES | REMINDER_TABLES | VIEW_TABLES | PLANNING_TABLES | BUDGET_TABLES | HISTORY_TABLES | PURCHASE_AUDIT_TABLES | PRICE_AUDIT_TABLES | OFFER_AUDIT_TABLES | PURCHASE_REPLACEMENT_TABLES | VARIANT_AUDIT_TABLES):
        raise ValueError('orphan web component')
    check_schema_structure(db,version,tables)


def apply_schema(db,version,marker,*,reference=False):
    """Shared trusted DDL for migrations and the empty in-memory reference."""
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    initializers=_REFERENCE_INITIALIZERS if reference else globals()
    if version==0:
        # executescript would commit implicitly; execute known statements
        # individually instead so DDL and marker roll back together.
        statement=''
        for line in SCHEMA.splitlines(keepends=True):
            statement+=line
            if sqlite3.complete_statement(statement):
                db.execute(statement)
                statement=''
        if statement.strip():
            raise ValueError('incomplete base migration')
        version=1
    if version==1:
        db.execute('ALTER TABLE wishes ADD COLUMN revision INTEGER NOT NULL DEFAULT 0')
        db.execute('CREATE INDEX alternatives_variant ON alternatives(variant_id)')
        db.execute('PRAGMA user_version=2')
    if marker==0:
        db.execute("""CREATE TABLE IF NOT EXISTS imported_links (
            url TEXT PRIMARY KEY, wish_id INTEGER NOT NULL REFERENCES wishes(id),
            source TEXT NOT NULL, imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        initializers['init_prices'](db,managed=True)
        initializers['init_lifecycle'](db,managed=True)
        initializers['init_sources'](db,managed=True)
        db.execute('CREATE TABLE web_schema(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL)')
        db.execute('INSERT INTO web_schema VALUES(1,1)')
    if marker<2:
        initializers['init_checks'](db)
    if marker<3:
        initializers['init_journal'](db)
    if marker<4:
        initializers['init_corrections'](db)
    if marker<5:
        initializers['init_organization'](db)
    if marker<6:
        initializers['init_reminders'](db)
    if marker<7:
        initializers['init_views'](db)
    if marker<8:
        initializers['init_planning'](db)
    if marker<9:
        initializers['init_budgets'](db)
    if marker<10:
        initializers['init_history'](db)
    if marker<11:
        initializers['init_purchase_changes'](db)
    if marker<12:
        initializers['init_observation_changes'](db)
    if marker<13:
        initializers['init_offer_changes'](db)
    if marker<14:
        initializers['init_purchase_replacements'](db)
    if marker<15:
        initializers['init_variant_changes'](db)
    db.execute('UPDATE web_schema SET version=? WHERE id=1',(WEB_VERSION,))


# Compare SQL tokens, ignoring formatting and unquoted keyword case only.
# Quoted text is preserved byte-for-byte; in particular CHECK string literals
# must not be changed. Do not normalize away constraints, index predicates,
# quoted names or operators. This is a deliberately conservative policy.
DDL_TOKEN=re.compile(r"""'(?:''|[^'])*'|"(?:""|[^"])*"|`(?:``|[^`])*`|\[[^\]]*\]|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|[^\s]""")


@lru_cache(maxsize=256)
def ddl_tokens(sql):
    if len(sql)>16384:
        raise ValueError('current web schema structure mismatch')
    return tuple(t.lower() if t[0] not in "'`\"[" else t for t in DDL_TOKEN.findall(sql))


def schema_objects(db):
    return {(kind,name,table):ddl_tokens(sql) if sql is not None else None
            for kind,name,table,sql in db.execute(
                "SELECT type,name,tbl_name,sql FROM main.sqlite_master WHERE name NOT GLOB 'sqlite_*'")}


@lru_cache(maxsize=1)
def canonical_schema():
    # Derive expected objects exclusively from application-owned DDL, never
    # from an existing database. No personal data or disk files are involved.
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        apply_schema(db,0,0,reference=True)
        return schema_objects(db)


@lru_cache(maxsize=1)
def canonical_base_v1():
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript(SCHEMA)
        return schema_objects(db)


def check_schema_structure(db,version,tables):
    # Historical web revisions only add whole tables/indices. The allowed
    # table sets are checked separately before projecting the trusted reference.
    if version==1:
        expected=canonical_base_v1()
    else:
        expected={key:tokens for key,tokens in canonical_schema().items() if key[2] in tables}
    if schema_objects(db)!=expected:
        # No names/SQL from the inspected database in errors.
        raise ValueError('current web schema structure mismatch' if tables==COMPLETE
                         else 'historical database schema structure mismatch')


def check_current_schema(db):
    check_schema_structure(db,2,COMPLETE)


def migration_snapshot(path):
    # Called under the database writer lock: only one migration of this file
    # can reserve a new snapshot. Count even invalid entries; never prune.
    pattern=re.compile(re.escape(path.name)+r'\.pre-migration-[0-9a-f]{16}\.sqlite')
    count=0
    for entry in path.parent.iterdir():
        if pattern.fullmatch(entry.name):
            count+=1
            if count>=MIGRATION_MAX_FILES:
                raise ValueError('migration backup limit; archive old copies explicitly')
    destination=path.with_name(path.name+'.pre-migration-'+secrets.token_hex(8)+'.sqlite')
    return snapshot(path,destination,max_bytes=MIGRATION_MAX_BYTES,timeout=MIGRATION_TIMEOUT)


def open_web_db(path):
    path=prepare_database(path)
    db=sqlite3.connect(path,timeout=10)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        # A normal open must not compete for the writer reservation.
        # Read layout and marker in one committed snapshot.
        db.execute('BEGIN')
        version=db.execute('PRAGMA user_version').fetchone()[0]
        tables=table_names(db)
        check_layout(db,version,tables)
        marker=db.execute('SELECT version FROM web_schema WHERE id=1').fetchone()[0] if 'web_schema' in tables else 0
        db.rollback()
        if marker==WEB_VERSION:
            db.row_factory=sqlite3.Row
            return db
        # Upgrade only: reserve the writer and recheck after acquiring the lock.
        # Another process may have completed the migration in the meantime.
        db.execute('BEGIN IMMEDIATE')
        version=db.execute('PRAGMA user_version').fetchone()[0]
        tables=table_names(db)
        check_layout(db,version,tables)
        marker=db.execute('SELECT version FROM web_schema WHERE id=1').fetchone()[0] if 'web_schema' in tables else 0
        if marker<WEB_VERSION:
            if version!=0:
                # Back up even an already complete legacy v2 web database before
                # adding the new marker. No writes have occurred yet.
                migration_snapshot(path)
            apply_schema(db,version,marker)
            check_layout(db,2,table_names(db))
            inspect(db)
        db.commit()
        db.row_factory=sqlite3.Row
        return db
    except BaseException:
        db.rollback()
        db.close()
        raise
