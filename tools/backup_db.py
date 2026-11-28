"""Offline SQLite snapshot and restore-to-new-file utility.

Run with the application stopped for restores. Never replaces an existing file.
"""
import argparse
from revision_guard import inspect_revisions
import os
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path
from private_files import check_database, private_parent, SIDECARS

REQUIRED = {'wishes','products','variants','alternatives'}
LIFECYCLE_TABLES = {'lifecycle_component','wish_lifecycle','wish_decisions'}
SOURCE_TABLES = {'source_component','source_evidence'}
WEB_TABLES = {'web_schema'}
CHECK_TABLES = {'source_checks'}
JOURNAL_TABLES = {'import_batches','import_entries'}
CORRECTION_TABLES = {'source_changes'}
ORGANIZATION_TABLES = {'organization_labels','wish_labels','organization_changes'}
from review_reminders import TABLES as REMINDER_TABLES, inspect_reminders
from saved_views import TABLES as VIEW_TABLES, inspect_views
from purchase_planning import TABLES as PLANNING_TABLES, inspect_plans
from personal_budgets import TABLES as BUDGET_TABLES, inspect_budgets
from purchase_history import (TABLES as HISTORY_TABLES, AUDIT_TABLES as PURCHASE_AUDIT_TABLES,
                              inspect_history, inspect_purchase_changes, REPLACEMENT_TABLES as PURCHASE_REPLACEMENT_TABLES, inspect_purchase_replacements)
from manual_prices import PRICE_AUDIT_TABLES, inspect_observation_changes, OFFER_AUDIT_TABLES, inspect_offer_changes, VARIANT_AUDIT_TABLES, inspect_variant_changes
PRICE_TABLES = {'price_component','merchants','manual_offers','price_observations'}


def inspect(db):
    version = db.execute('PRAGMA user_version').fetchone()[0]
    # Lazy import: migration code imports this module's inspect function.
    from web_schema import check_layout, table_names
    tables=table_names(db)
    if version not in (1,2):
        raise ValueError('unsupported database')
    check_layout(db,version,tables)
    if tables & PRICE_TABLES:
        if not PRICE_TABLES <= tables:
            raise ValueError('incomplete price schema')
        if [tuple(r) for r in db.execute('SELECT id,version FROM price_component')] != [(1,1)]:
            raise ValueError('unsupported price schema')
    if tables & LIFECYCLE_TABLES:
        if not LIFECYCLE_TABLES <= tables or [tuple(r) for r in db.execute('SELECT id,version FROM lifecycle_component')] != [(1,1)]:
            raise ValueError('unsupported lifecycle schema')
    if tables & SOURCE_TABLES:
        if not SOURCE_TABLES | {'imported_links'} <= tables or [tuple(r) for r in db.execute('SELECT id,version FROM source_component')] != [(1,1)]:
            raise ValueError('incomplete or unsupported source schema')
        if db.execute("""SELECT 1 FROM imported_links i WHERE NOT EXISTS(
            SELECT 1 FROM source_evidence e WHERE e.wish_id=i.wish_id AND e.url=i.url
            AND e.source=i.source AND e.imported_at=i.imported_at) LIMIT 1""").fetchone():
            raise ValueError('missing original source evidence')
    if tables & WEB_TABLES:
        expected=REQUIRED | PRICE_TABLES | LIFECYCLE_TABLES | SOURCE_TABLES | WEB_TABLES | {'imported_links'}
        marker=[tuple(r) for r in db.execute('SELECT id,version FROM web_schema')]
        layouts={1:expected,2:expected | CHECK_TABLES,3:expected | CHECK_TABLES | JOURNAL_TABLES,4:expected | CHECK_TABLES | JOURNAL_TABLES | CORRECTION_TABLES,5:expected | CHECK_TABLES | JOURNAL_TABLES | CORRECTION_TABLES | ORGANIZATION_TABLES}
        layouts[6]=layouts[5] | REMINDER_TABLES
        layouts[7]=layouts[6] | VIEW_TABLES
        layouts[8]=layouts[7] | PLANNING_TABLES
        layouts[9]=layouts[8] | BUDGET_TABLES
        layouts[10]=layouts[9] | HISTORY_TABLES
        layouts[11]=layouts[10] | PURCHASE_AUDIT_TABLES
        layouts[12]=layouts[11] | PRICE_AUDIT_TABLES
        layouts[13]=layouts[12] | OFFER_AUDIT_TABLES
        layouts[14]=layouts[13] | PURCHASE_REPLACEMENT_TABLES
        layouts[15]=layouts[14] | VARIANT_AUDIT_TABLES
        if version!=2 or len(marker)!=1 or marker[0][0]!=1 or marker[0][1] not in layouts or tables!=layouts[marker[0][1]]:
            raise ValueError('incomplete or unsupported web schema')
        if marker[0][1]>=3:
            if db.execute("""SELECT 1 FROM import_batches b WHERE
                b.row_count!=(SELECT count(*) FROM import_entries e WHERE e.batch_id=b.id)
                OR b.offset!=(SELECT count(*) FROM import_entries e WHERE e.batch_id=b.id AND e.status!='pending')
                OR (b.status='open')!=(b.offset<b.row_count)
                OR EXISTS(SELECT 1 FROM import_entries e WHERE e.batch_id=b.id AND
                    (e.position<0 OR e.position>=b.row_count OR (e.position<b.offset)=(e.status='pending')
                     OR (e.status IN ('new','existing'))!=(e.wish_id IS NOT NULL)
                     OR (e.status='pending')!=(e.decided_at IS NULL))) LIMIT 1""").fetchone():
                raise ValueError('inconsistent import journal')
        if marker[0][1]>=4 and db.execute("""SELECT 1 FROM source_changes r
            LEFT JOIN source_changes o ON o.id=r.undo_of
            WHERE r.action='restore' AND (o.id IS NULL OR o.action!='remove'
              OR o.wish_id!=r.wish_id OR o.url!=r.url OR o.source!=r.source
              OR o.imported_at!=r.imported_at OR o.id>=r.id) LIMIT 1""").fetchone():
            raise ValueError('inconsistent source correction history')
        if marker[0][1]>=5:
            import unicodedata
            for name,key in db.execute('SELECT name,name_key FROM organization_labels'):
                if name!=unicodedata.normalize('NFKC',name).strip() or key!=name.casefold() or any(unicodedata.category(c).startswith('C') for c in name):
                    raise ValueError('invalid organization label')
            if db.execute('SELECT 1 FROM organization_labels GROUP BY kind HAVING count(*)>200 LIMIT 1').fetchone() or db.execute("SELECT 1 FROM wish_labels WHERE kind='tag' GROUP BY wish_id HAVING count(*)>20 LIMIT 1").fetchone():
                raise ValueError('organization capacity exceeded')
        if marker[0][1]>=6:
            inspect_reminders(db)
        if marker[0][1]>=7:
            inspect_views(db)
        if marker[0][1]>=8:
            inspect_plans(db)
        if marker[0][1]>=9:
            inspect_budgets(db)
        if marker[0][1]>=10:
            inspect_history(db)
        if marker[0][1]>=11:
            inspect_purchase_changes(db)
        if marker[0][1]>=12:
            inspect_observation_changes(db)
        if marker[0][1]>=13:
            inspect_offer_changes(db)
        if marker[0][1]>=14:
            inspect_purchase_replacements(db)
        if marker[0][1]>=15:
            inspect_variant_changes(db)
    elif tables & (CHECK_TABLES | JOURNAL_TABLES | CORRECTION_TABLES | ORGANIZATION_TABLES | REMINDER_TABLES | VIEW_TABLES | PLANNING_TABLES | BUDGET_TABLES | HISTORY_TABLES | PURCHASE_AUDIT_TABLES | PRICE_AUDIT_TABLES | OFFER_AUDIT_TABLES | PURCHASE_REPLACEMENT_TABLES | VARIANT_AUDIT_TABLES):
        raise ValueError('orphan web component')
    inspect_revisions(db,tables,version)
    if [tuple(r) for r in db.execute('PRAGMA integrity_check')] != [('ok',)]:
        raise ValueError('integrity check failed')
    if db.execute('PRAGMA foreign_key_check').fetchone() is not None:
        raise ValueError('foreign key check failed')
    return version


def require_unused_destination(destination):
    for candidate in (destination, *(Path(str(destination)+suffix) for suffix in SIDECARS)):
        if candidate.exists() or candidate.is_symlink():
            raise FileExistsError('destination or SQLite sidecar already exists')


def publish_snapshot(name,destination):
    # Trusted same-user directory, same filesystem, no overwrite. Remove the
    # temporary link BEFORE syncing the directory so a successful publication
    # has both durable name and a single link. No claim of protection against
    # another same-user process racing individual path operations.
    require_unused_destination(destination)
    dirfd=os.open(destination.parent,os.O_RDONLY|os.O_DIRECTORY)
    linked=False
    try:
        identity=os.stat(name,follow_symlinks=False)
        os.link(name,destination)
        linked=True
        os.unlink(name)
        os.fsync(dirfd)
    except BaseException:
        if linked:
            # A failed publication may be visible briefly. Roll back only our
            # own inode, never a pre-existing or replaced destination.
            try:
                try:
                    current=destination.lstat()
                except FileNotFoundError:
                    current=None
                if current is not None and (current.st_dev,current.st_ino)==(identity.st_dev,identity.st_ino):
                    destination.unlink()
                    os.fsync(dirfd)
            except OSError:
                raise OSError('snapshot publication failed; destination durability or cleanup uncertain') from None
        raise
    finally:
        os.close(dirfd)


def snapshot(source, destination, *, max_bytes=None, timeout=None):
    source, destination = check_database(source), Path(destination).absolute()
    private_parent(destination)
    require_unused_destination(destination)
    # The directory must already exist and be trusted by the local operator.
    fd, name = tempfile.mkstemp(prefix='.bpv-',suffix='.sqlite',dir=destination.parent)
    os.close(fd)
    try:
        deadline=None if timeout is None else time.monotonic()+timeout
        def expired():
            return deadline is not None and time.monotonic()>=deadline
        def progress(status,remaining,total):
            if expired():
                raise TimeoutError('snapshot time limit')
            if max_bytes is not None and total*page_size>max_bytes:
                raise ValueError('snapshot size limit')
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True,timeout=5)) as src:
            src.execute('PRAGMA trusted_schema=OFF')
            src.set_progress_handler(lambda: int(expired()),1000)
            # A single read snapshot for the preflight and backup, including WAL.
            src.execute('BEGIN')
            page_size=src.execute('PRAGMA page_size').fetchone()[0]
            if max_bytes is not None and src.execute('PRAGMA page_count').fetchone()[0]*page_size>max_bytes:
                raise ValueError('snapshot size limit')
            inspect(src)
            with closing(sqlite3.connect(name,timeout=5)) as dst:
                dst.execute('PRAGMA trusted_schema=OFF')
                dst.set_progress_handler(lambda: int(expired()),1000)
                src.backup(dst,pages=128,progress=progress,sleep=0.05)
                inspect(dst)
        if expired():
            raise TimeoutError('snapshot time limit')
        if max_bytes is not None and os.stat(name).st_size>max_bytes:
            raise ValueError('snapshot size limit')
        with open(name,'rb') as f:
            os.fsync(f.fileno())
        publish_snapshot(name,destination)
        return destination
    finally:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['backup','restore'])
    p.add_argument('source',type=Path)
    p.add_argument('destination',type=Path)
    args=p.parse_args()
    try:
        print(snapshot(args.source,args.destination))
    except (OSError,ValueError,sqlite3.Error) as e:
        p.exit(1,f'Abgebrochen: {e}\n')


if __name__=='__main__':
    main()
