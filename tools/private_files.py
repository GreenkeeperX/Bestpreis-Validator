"""Linux local-file policy for personal SQLite databases and snapshots.

Reject unsafe existing files rather than silently chmod or follow links.
The operator must control ancestors and the same-user processes; path checks
are not a sandbox against an adversary with write access to the directory.
"""
import os
import stat
from pathlib import Path

SIDECARS=('-wal','-shm','-journal')


def private_parent(path):
    parent=Path(path).absolute().parent
    info=parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode & 0o022:
        raise ValueError('database directory must be owned by the current user and not writable by group/others')
    return parent


def private_file(path,*,optional=False):
    try:
        info=Path(path).lstat()
    except FileNotFoundError:
        if optional:
            return None
        raise
    if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid()
            or stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1):
        raise ValueError('unsafe database file or SQLite sidecar: regular owner-only mode 0600 and one link required')
    return info


def check_sidecars(path):
    for suffix in SIDECARS:
        private_file(str(path)+suffix,optional=True)


def check_database(path):
    path=Path(path).absolute()
    private_parent(path)
    private_file(path)
    check_sidecars(path)
    return path


def prepare_database(path):
    path=Path(path).absolute()
    private_parent(path)
    check_sidecars(path)
    try:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    except FileExistsError:
        pass
    else:
        try:
            # Only files exclusively created by this invocation are chmod'ed.
            os.fchmod(fd,0o600)
        finally:
            os.close(fd)
    return check_database(path)
