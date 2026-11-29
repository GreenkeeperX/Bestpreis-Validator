"""Private managed SQLite backups. No arbitrary file paths or uploaded databases.

All operations assume a trusted local data directory and OS user (Linux).
Restore never switches or writes the running application database.
"""
import fcntl
import hashlib
import json
import os
import re
import secrets
import sqlite3
import stat
import struct
import tempfile
import time
from contextlib import closing,contextmanager
from datetime import datetime,timezone
from pathlib import Path

from backup_db import inspect,snapshot

MAX_BYTES=128*1024*1024
MAX_FILES=30
TIMEOUT=30
MONTH=30*86400
NAME=re.compile(r'(backup|restore)-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{16}\.sqlite')
RECEIPT='last-restore-test.json'
DIGEST_VERSION=2


class BusyError(ValueError):
    pass


def private_dir(db_path,create=False):
    path=Path(db_path).absolute()
    # The active database directory is a trusted operator-selected directory.
    root=path.parent.resolve(strict=True)/(path.name+'.backups')
    if create:
        try:
            root.mkdir(mode=0o700)
        except FileExistsError:
            pass
    try:
        info=root.lstat()
    except FileNotFoundError:
        if not create:
            return None
        raise
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o700:
        raise ValueError('private backup directory required (0700)')
    return root


@contextmanager
def locked(db_path):
    with lock_directory(private_dir(db_path,True)) as root:
        yield root


@contextmanager
def lock_directory(root):
    """Serialize operations in an already validated trusted private directory."""
    fd=os.open(root/'.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1:
            raise ValueError('invalid backup lock')
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise BusyError('another backup operation is running') from None
        yield root
    finally:
        os.close(fd)


def file_info(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1 or not 0<info.st_size<=MAX_BYTES:
        raise ValueError('invalid private backup file')
    return info


def chosen(root,name,kind='backup'):
    if not isinstance(name,str) or not NAME.fullmatch(name) or not name.startswith(kind+'-'):
        raise ValueError('invalid backup identifier')
    path=root/name
    file_info(path)
    for suffix in ('-wal','-shm','-journal'):
        p=root/(name+suffix)
        if p.exists() or p.is_symlink():
            raise ValueError('backup has SQLite sidecars')
    return path


def entries(root):
    if root is None:
        return []
    result=[]
    for path in root.iterdir():
        if not NAME.fullmatch(path.name):
            continue
        try:
            info=file_info(path)
            result.append((path.name,info.st_size,int(info.st_mtime),True))
        except (OSError,ValueError):
            # Expose an invalid entry without reading it or making it actionable.
            result.append((path.name,0,0,False))
    return sorted(result,reverse=True)


def temporary_artifact_counts(db_path):
    """Names only, no reads, deletes or traversal into temporary directories.

    Active snapshots and interrupted leftovers cannot be distinguished by
    naming alone. The parent count covers the shared directory, not this DB
    exclusively; managed-root count covers only this database's backup folder.
    """
    root=private_dir(db_path)
    parent=Path(db_path).absolute().parent
    def count(directory,pattern):
        if directory is None:
            return 0
        with os.scandir(directory) as entries:
            return sum(1 for entry in entries if pattern.fullmatch(entry.name))
    snapshot_pattern=re.compile(r'\.bpv-[A-Za-z0-9_-]+\.sqlite(?:-wal|-shm|-journal)?')
    managed_pattern=re.compile(r'(?:\.bpv-[A-Za-z0-9_-]+\.sqlite(?:-wal|-shm|-journal)?|\.restore-test-[A-Za-z0-9_-]+|\.test-[A-Za-z0-9_-]+)')
    return count(parent,snapshot_pattern),count(root,managed_pattern)


def new_name(kind):
    return kind+'-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(8)+'.sqlite'


def copy_checked(src,dest):
    return snapshot(src,dest,max_bytes=MAX_BYTES,timeout=TIMEOUT)


def create_backup(db_path):
    with locked(db_path) as root:
        if len(entries(root))>=MAX_FILES:
            raise ValueError('backup directory full')
        dest=root/new_name('backup')
        copy_checked(db_path,dest)
        return dest.name


def restore_copy(db_path,name):
    with locked(db_path) as root:
        if len(entries(root))>=MAX_FILES:
            raise ValueError('backup directory full')
        source=chosen(root,name)
        dest=root/new_name('restore')
        copy_checked(source,dest)
        return dest.name


@contextmanager
def download(db_path,name):
    with locked(db_path) as root:
        source=chosen(root,name)
        fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as stream:
            info=os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1 or not 0<info.st_size<=MAX_BYTES:
                raise ValueError('invalid backup')
            yield stream,info.st_size


def forget(db_path,name):
    # Explicit removal only; never touch the active database or migration backups.
    with locked(db_path) as root:
        # A restored copy may be the active database of another process.
        # Never delete one via this server, even if no SQLite sidecars exist.
        path=chosen(root,name,'backup')
        path.unlink()


def read_receipt(root):
    if root is None:
        return None
    try:
        path=root/RECEIPT
        info=file_info(path)
        if info.st_size>4096:
            raise ValueError('receipt too large')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as stream:
            data=json.loads(stream.read(4097))
        if not isinstance(data,dict):
            raise ValueError('invalid receipt')
        old_keys={'at','status','backup','fingerprint'}
        legacy=set(data)==old_keys
        if not legacy and (set(data)!=old_keys|{'digest_version'} or type(data['digest_version']) is not int or data['digest_version']!=DIGEST_VERSION):
            raise ValueError('invalid receipt version')
        if type(data['at']) is not int or not 0<=data['at']<=253402300799 or data['status'] not in ('ok','failed') or not isinstance(data['backup'],str) or not NAME.fullmatch(data['backup']) or not data['backup'].startswith('backup-') or not isinstance(data['fingerprint'],list) or len(data['fingerprint'])!=(3 if legacy else 5) or any(type(v) is not int or v<0 for v in data['fingerprint']):
            raise ValueError('invalid receipt')
        return data
    except (OSError,ValueError,TypeError):
        return None


def write_receipt(root,data):
    fd,name=tempfile.mkstemp(prefix='.test-',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(data,stream,separators=(',',':'))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name,root/RECEIPT)
        dirfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def digest_value(h,value):
    # Type and length framing: no SQL literal quoting, delimiter collisions,
    # NUL truncation or implicit conversion of BLOB, TEXT, INTEGER and REAL.
    if value is None:
        tag,payload=b'N',b''
    elif type(value) is int:
        tag,payload=b'I',struct.pack('>q',value)
    elif type(value) is float:
        tag,payload=b'R',struct.pack('>d',value)
    elif isinstance(value,str):
        tag,payload=b'T',value.encode('utf-8','surrogateescape')
    elif isinstance(value,bytes):
        tag,payload=b'B',value
    else:
        raise ValueError('unsupported SQLite value')
    h.update(tag)
    h.update(struct.pack('>Q',len(payload)))
    h.update(payload)


def digest_row(h,row):
    h.update(b'row')
    h.update(struct.pack('>Q',len(row)))
    for value in row:
        digest_value(h,value)


def logical_digest(path):
    """Typed, length-framed logical comparison in one read snapshot."""
    h=hashlib.sha256(b'BPV logical restore digest v2\x00')
    deadline=time.monotonic()+TIMEOUT
    def check_time():
        if time.monotonic()>=deadline:
            raise TimeoutError('restore verification time limit')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.set_progress_handler(lambda:int(time.monotonic()>=deadline),1000)
        db.execute('BEGIN')
        inspect(db)
        # Preserve raw UTF-8 bytes of legacy text even if malformed.
        db.text_factory=lambda raw: raw.decode('utf-8','surrogateescape')
        digest_value(h,db.execute('PRAGMA user_version').fetchone()[0])
        objects=list(db.execute('SELECT type,name,tbl_name,sql FROM main.sqlite_master ORDER BY type,name'))
        h.update(b'schema')
        for row in objects:
            check_time()
            digest_row(h,row)
        for kind,name,_,_ in objects:
            if kind!='table':
                continue
            check_time()
            h.update(b'table')
            digest_value(h,name)
            # All supported persisted tables (including sqlite_sequence and
            # SQLite statistics) are rowid tables. Preserve row identity.
            quoted='"'+name.replace('"','""')+'"'
            for row in db.execute('SELECT rowid,* FROM main.'+quoted+' ORDER BY rowid'):
                check_time()
                digest_row(h,row)
            h.update(b'endtable')
        check_time()
    return h.digest()


def fingerprint(path):
    info=file_info(path)
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns]


def test_restore(db_path,name):
    with locked(db_path) as root:
        source=chosen(root,name)
        ok=False
        original=fingerprint(source)
        try:
            with tempfile.TemporaryDirectory(prefix='.restore-test-',dir=root) as tmp:
                dest=Path(tmp)/'test.sqlite'
                copy_checked(source,dest)
                ok=logical_digest(source)==logical_digest(dest) and fingerprint(source)==original
        except (OSError,ValueError,sqlite3.Error):
            ok=False
        write_receipt(root,{'at':int(time.time()),'status':'ok' if ok else 'failed','backup':name,'fingerprint':original,'digest_version':DIGEST_VERSION})
        return ok


def status(db_path,now=None):
    root=private_dir(db_path)
    receipt=read_receipt(root)
    now=int(time.time()) if now is None else now
    rows=entries(root)
    current=False
    if receipt and receipt.get('digest_version')==DIGEST_VERSION and receipt['status']=='ok' and 0<=now-receipt['at']<MONTH:
        try:
            current=fingerprint(chosen(root,receipt['backup']))==receipt['fingerprint']
        except (OSError,ValueError):
            pass
    return rows,receipt,current
