"""Opt-in local operator CLI for external SQLite snapshots, not an HTTP route.

The operator must provision and verify a separate trusted mount and control
its ancestors. Path/inode checks cannot prove physical disk independence or
detect every bind-mount alias. Never creates or repairs target directories.
"""
import argparse
import os
import shutil
import sqlite3
import stat
from pathlib import Path

from managed_backups import (MAX_FILES, copy_checked, entries, lock_directory,
                             new_name)
from private_files import check_database


def external_directory(db_path, directory):
    source=check_database(db_path)
    root=Path(directory)
    if not root.is_absolute() or root.resolve(strict=True)!=root:
        raise ValueError('external backup directory must be an absolute canonical path')
    info=root.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid()
            or stat.S_IMODE(info.st_mode)!=0o700):
        raise ValueError('external backup directory must be owner-only mode 0700')
    data=source.parent.resolve(strict=True)
    if root==data or root in data.parents or data in root.parents:
        raise ValueError('external backup directory overlaps active data directory')
    # Catch direct aliases and visible ancestor aliases, including many bind mounts.
    def identity(p):
        s=p.stat()
        return s.st_dev,s.st_ino
    if (identity(root) in {identity(p) for p in (data,*data.parents)}
            or identity(data) in {identity(p) for p in (root,*root.parents)}):
        raise ValueError('external backup directory aliases active data directory')
    return source,root


def create_external_backup(db_path, directory):
    source,root=external_directory(db_path,directory)
    with lock_directory(root):
        # Fail closed on interrupted snapshot leftovers. No automatic removal.
        if any(p.name.startswith('.bpv-') for p in root.iterdir()):
            raise ValueError('external backup directory contains unfinished snapshots')
        if len(entries(root))>=MAX_FILES:
            raise ValueError('external backup directory full')
        if shutil.disk_usage(root).free<source.stat().st_size:
            raise ValueError('insufficient free space for external backup')
        destination=root/new_name('backup')
        copy_checked(source,destination)
        return destination.name


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',required=True,type=Path)
    parser.add_argument('--backup-dir',required=True,type=Path)
    args=parser.parse_args()
    try:
        name=create_external_backup(args.db,args.backup_dir)
    except (OSError,ValueError,sqlite3.Error):
        # Never print exception paths or personal database values in operator logs.
        parser.exit(1,'External backup failed; check directory, permissions, space, limits and database integrity.\n')
    print(name)


if __name__=='__main__':
    main()
