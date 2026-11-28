"""Bound revision arithmetic to SQLite's exact signed integer domain.

Only interpolate this constant into application-owned SQL, never user input.
Every revision column is NOT NULL; exhausted or invalid revisions cause an
IntegrityError and roll back the enclosing mutation. MAX_INT remains readable
and exportable, but no further increment is possible.
"""
MAX_REVISION = 2**63-1
NEXT_REVISION = (
    "CASE WHEN typeof(revision)='integer' AND revision>=0 "
    f"AND revision<{MAX_REVISION} THEN revision+1 ELSE NULL END"
)
REVISION_TABLES = ('wishes','organization_labels','saved_views','personal_budgets','purchase_history')


def inspect_revisions(db, tables, version):
    for table in REVISION_TABLES:
        if table in tables and (table!='wishes' or version==2):
            if db.execute(f"SELECT 1 FROM {table} WHERE typeof(revision)!='integer' OR revision<0 LIMIT 1").fetchone():
                raise ValueError('invalid revision type or value')
    if 'import_batches' in tables and db.execute(
        "SELECT 1 FROM import_batches WHERE target_revision IS NOT NULL "
        "AND (typeof(target_revision)!='integer' OR target_revision<0) LIMIT 1"
    ).fetchone():
        raise ValueError('invalid import target revision')
