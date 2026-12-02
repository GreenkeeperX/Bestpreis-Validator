"""Optional single-owner loopback authentication; no network/TLS activation.

Passwords are never passed as command-line arguments. Sessions and login
challenges are bounded, process-local and lost on restart.
"""
import argparse
from collections import deque
from contextlib import contextmanager
import fcntl
import warnings
from dataclasses import dataclass, field
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import threading
import time

from private_files import private_parent
from web_state import ServerState

ITERATIONS=600_000
COOKIE='BPVSession'
TOKEN=re.compile(r'[A-Za-z0-9_-]{43}')
IDLE=1800
ABSOLUTE=43200
CHALLENGE_TTL=600
MAX_SESSIONS=2
MAX_CHALLENGES=8
ATTEMPTS=5
WINDOW=60


@dataclass(frozen=True)
class Verifier:
    salt: bytes=field(repr=False)
    digest: bytes=field(repr=False)

    def check(self,password):
        if not isinstance(password,str):
            return False
        raw=password.encode('utf-8')
        if not 1<=len(raw)<=256:
            return False
        return secrets.compare_digest(hashlib.pbkdf2_hmac('sha256',raw,self.salt,ITERATIONS),self.digest)


def make_verifier(password):
    raw=password.encode('utf-8')
    if len(password)<12 or len(raw)>256:
        raise ValueError('password must contain at least 12 characters and at most 256 UTF-8 bytes')
    salt=secrets.token_bytes(16)
    return Verifier(salt,hashlib.pbkdf2_hmac('sha256',raw,salt,ITERATIONS))


def load_verifier(path):
    private_parent(path)
    return _load_verifier(path)


def _load_verifier(path,*,dirfd=None):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dirfd)
    with os.fdopen(fd,'rb') as stream:
        s=os.fstat(stream.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.geteuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1 or not 0<s.st_size<=1024:
            raise ValueError('invalid private verifier file')
        raw=stream.read(1025)
        if len(raw)>1024:
            raise ValueError('invalid private verifier file')
        obj=json.loads(raw)
    if (not isinstance(obj,dict) or set(obj)!={'version','salt','digest'}
            or type(obj['version']) is not int or obj['version']!=1
            or not isinstance(obj['salt'],str) or not re.fullmatch(r'[0-9a-f]{32}',obj['salt'])
            or not isinstance(obj['digest'],str) or not re.fullmatch(r'[0-9a-f]{64}',obj['digest'])):
        raise ValueError('invalid verifier')
    return Verifier(bytes.fromhex(obj['salt']),bytes.fromhex(obj['digest']))


class VerifierDurabilityError(OSError):
    """The complete verifier was published, but directory sync failed."""


def _rename_noreplace(dirfd,source,destination):
    # Linux renameat2 avoids the two-link crash window of link/unlink.
    # Unsupported libc/kernel/filesystem: fail closed, never overwrite.
    import ctypes
    import errno
    libc=ctypes.CDLL(None,use_errno=True)
    try:
        rename=libc.renameat2
    except AttributeError:
        raise OSError(errno.ENOSYS,'atomic no-replace rename unavailable') from None
    rename.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    rename.restype=ctypes.c_int
    if rename(dirfd,os.fsencode(source),dirfd,os.fsencode(destination),1)!=0:
        code=ctypes.get_errno()
        raise OSError(code,os.strerror(code))


@contextmanager
def verifier_directory(path,*,exclusive=False):
    """Cooperative lock on a stable directory, not the replaceable verifier inode.

    Linux local filesystem only; server uses a shared lease and maintenance
    uses an exclusive lease. Older processes and manual writers must be stopped.
    """
    path=Path(path).absolute()
    parent=private_parent(path)
    dirfd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        info=os.fstat(dirfd)
        if info.st_uid!=os.geteuid() or info.st_mode & 0o022:
            raise ValueError('invalid private verifier directory')
        fcntl.flock(dirfd,(fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
        yield dirfd,path.name
    finally:
        os.close(dirfd)


def _publish_verifier(dirfd,destination,verifier,*,replace=False):
    if (not isinstance(verifier,Verifier) or type(verifier.salt) is not bytes
            or type(verifier.digest) is not bytes or len(verifier.salt)!=16
            or len(verifier.digest)!=32):
        raise ValueError('invalid verifier')
    temporary=None
    try:
        name='.bpv-verifier-'+secrets.token_hex(16)+'.tmp'
        if name==destination:
            raise ValueError('temporary name collides with destination')
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=dirfd)
        temporary=name
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            os.fchmod(stream.fileno(),0o600)
            json.dump({'version':1,'salt':verifier.salt.hex(),'digest':verifier.digest.hex()},stream)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary,destination,src_dir_fd=dirfd,dst_dir_fd=dirfd)
        else:
            _rename_noreplace(dirfd,temporary,destination)
        temporary=None
        try:
            os.fsync(dirfd)
        except OSError:
            raise VerifierDurabilityError('verifier published; directory sync failed') from None
    finally:
        if temporary is not None:
            os.unlink(temporary,dir_fd=dirfd)


def write_verifier(path,verifier):
    """Low-level exclusive initial publication; never replaces an existing name."""
    # Keep the existing non-overwriting API; the CLI takes the maintenance lock.
    path=Path(path).absolute()
    parent=private_parent(path)
    dirfd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        info=os.fstat(dirfd)
        if info.st_uid!=os.geteuid() or info.st_mode & 0o022:
            raise ValueError('invalid private verifier directory')
        _publish_verifier(dirfd,path.name,verifier)
    finally:
        os.close(dirfd)


def rotate_verifier(path,old_password,new_password):
    """Offline password change; fail closed on busy directory or invalid verifier."""
    with verifier_directory(path,exclusive=True) as (dirfd,name):
        old=_load_verifier(name,dirfd=dirfd)
        if not old.check(old_password):
            raise ValueError('current password rejected')
        if new_password==old_password:
            raise ValueError('new password must differ')
        new=make_verifier(new_password)
        _publish_verifier(dirfd,name,new,replace=True)


def cookie_token(headers,*,secure=False):
    expected='__Host-'+COOKIE if secure else COOKIE
    values=[]
    for line in headers.get_all('Cookie',[]):
        for part in line.split(';'):
            name,sep,value=part.strip().partition('=')
            if name==expected:
                values.append(value if sep else '')
    return values[0] if len(values)==1 and TOKEN.fullmatch(values[0]) else None


def cookie_header(token=None,*,secure=False):
    name='__Host-'+COOKIE if secure else COOKIE
    return name+'='+(token or '')+'; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if secure else '')+('' if token else '; Max-Age=0')


class AuthError(ValueError):
    def __init__(self,status):
        super().__init__('authentication rejected')
        self.status=status


class Auth:
    def __init__(self,path,verifier,clock=time.monotonic):
        self.path=path
        self.verifier=verifier
        self.clock=clock
        self.lock=threading.Lock()
        self.verify_lock=threading.Lock()
        self.sessions={}
        self.challenges={}
        self.attempts=deque()

    def prune(self,now):
        for key,(created,last,state) in list(self.sessions.items()):
            if now-created>=ABSOLUTE or now-last>=IDLE:
                del self.sessions[key]
        for key,(created,csrf) in list(self.challenges.items()):
            if now-created>=CHALLENGE_TTL:
                del self.challenges[key]
        while self.attempts and now-self.attempts[0]>=WINDOW:
            self.attempts.popleft()

    def maintenance(self):
        # The accept loop must not wait for authentication or preview work.
        if not self.lock.acquire(blocking=False):
            return
        try:
            now=self.clock()
            self.prune(now)
            states=[state for _,_,state in self.sessions.values()]
        finally:
            self.lock.release()
        for state in states:
            state.prune_expired(now)

    def session(self,key):
        with self.lock:
            now=self.clock()
            self.prune(now)
            item=self.sessions.get(key)
            if item is None:
                return None
            created,_,state=item
            self.sessions[key]=(created,now,state)
            return state

    def challenge(self,key=None):
        with self.lock:
            now=self.clock()
            self.prune(now)
            self.challenges.pop(key,None)
            if len(self.challenges)>=MAX_CHALLENGES:
                raise AuthError(429)
            key,csrf=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
            self.challenges[key]=(now,csrf)
            return key,csrf

    def challenge_csrf(self,key):
        with self.lock:
            self.prune(self.clock())
            item=self.challenges.get(key)
            return item[1] if item else None

    def login(self,key,csrf,password):
        with self.lock:
            now=self.clock()
            self.prune(now)
            item=self.challenges.pop(key,None)
            if item is None or not secrets.compare_digest(item[1],csrf):
                raise AuthError(403)
            # Reject when no session can be admitted, before expensive PBKDF2.
            # Consume the challenge, but do not charge an unused verification.
            if len(self.sessions)>=MAX_SESSIONS:
                raise AuthError(429)
            if len(self.attempts)>=ATTEMPTS or not self.verify_lock.acquire(blocking=False):
                raise AuthError(429)
            self.attempts.append(now)
        try:
            if not self.verifier.check(password):
                raise AuthError(401)
            with self.lock:
                now=self.clock()
                self.prune(now)
                if len(self.sessions)>=MAX_SESSIONS:
                    raise AuthError(429)
                token=secrets.token_urlsafe(32)
                self.sessions[token]=(now,now,ServerState(self.path))
                return token
        finally:
            self.verify_lock.release()

    def logout(self,key):
        with self.lock:
            self.sessions.pop(key,None)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['init','rotate'])
    p.add_argument('file',type=Path)
    args=p.parse_args()
    try:
        import sys
        if not sys.stdin.isatty():
            raise ValueError('interactive terminal required')
        # Never allow getpass to fall back to an echoing input stream.
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            old=getpass.getpass('Current password: ') if args.command=='rotate' else None
            password=getpass.getpass('New password: ')
            if password!=getpass.getpass('Repeat password: '):
                raise ValueError('password mismatch')
        if args.command=='rotate':
            rotate_verifier(args.file,old,password)
        else:
            with verifier_directory(args.file,exclusive=True) as (dirfd,name):
                _publish_verifier(dirfd,name,make_verifier(password))
    except VerifierDurabilityError:
        p.exit(1,'Private verifier published but directory sync failed; check the existing file before retrying.\n')
    except (OSError,ValueError,EOFError,getpass.GetPassWarning):
        p.exit(1,'Verifier operation rejected (check password, permissions, file and stop all server processes).\n')
    print('Private verifier saved. Keep it outside the repository; start the server again after maintenance.')


if __name__=='__main__':
    main()
