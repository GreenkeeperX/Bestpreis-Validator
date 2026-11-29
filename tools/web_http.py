"""Local HTTP transport and bounded form decoding; no domain mutation."""
import io
import os
import re
import socket
import socketserver
import stat
from pathlib import Path
import secrets
import ssl
import threading
from time import monotonic, monotonic as header_clock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import data_packages as packages
from list_import import read_upload
from web_common import page

MAX_BODY = 262144
MAX_QUERY_FIELDS = 256
MAX_CONNECTIONS = 16
MAX_IMPORT_BODY = 3100000
BODY_DEADLINE = 30
HEADER_DEADLINE = 15
BODY_CHUNK = 65536


class FormRequestError(ValueError):
    def __init__(self,message,status):
        super().__init__(message)
        self.status=status


class BoundedHTTPServer(ThreadingHTTPServer):
    """Bound concurrent connection handlers, including slow local clients."""
    def __init__(self,address,handler,*,max_connections=MAX_CONNECTIONS,tls_context=None):
        if type(max_connections) is not int or not 1<=max_connections<=128:
            raise ValueError('invalid connection limit')
        self.slots=threading.BoundedSemaphore(max_connections)
        self.tls_context=tls_context
        self.public_origin=None
        self.maintenance=None
        super().__init__(address,handler)

    def service_actions(self):
        super().service_actions()
        if self.maintenance is not None:
            self.maintenance()

    def process_request(self,request,client_address):
        if not self.slots.acquire(blocking=False):
            try:
                if self.tls_context is not None:
                    return  # Do not send plaintext HTTP on a TLS listener.
                request.settimeout(0.2)
                request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nRetry-After: 1\r\nConnection: close\r\n\r\n')
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request,client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self,request,client_address):
        try:
            if self.tls_context is not None:
                request.settimeout(10)
                try:
                    request=self.tls_context.wrap_socket(request,server_side=True)
                except (OSError,ValueError):
                    self.shutdown_request(request)
                    return
            super().process_request_thread(request,client_address)
        finally:
            self.slots.release()

    def handle_error(self,request,client_address):
        # Do not emit tracebacks containing local paths or private request data.
        # Expected validation errors are returned by the handler.
        import sys
        print('Bestpreis-Validator: interner HTTP-Verbindungsfehler.',file=sys.stderr)


def validate_public_origin(origin):
    """One canonical HTTPS origin; no URL paths, credentials or wildcards."""
    if not isinstance(origin,str) or len(origin)>270:
        raise ValueError('invalid HTTPS origin')
    match=re.fullmatch(r'https://([a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)(?::([1-9][0-9]{0,4}))?',origin)
    if not match:
        raise ValueError('invalid HTTPS origin')
    host,port=match.groups()
    if (len(host)>253 or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label)
                            for label in host.split('.'))
            or (port is not None and (int(port)>65535 or int(port)==443))):
        raise ValueError('invalid HTTPS origin')
    return origin


class PrivateUnixHTTPServer(BoundedHTTPServer):
    """HTTP over a private filesystem socket; no application TCP listener."""
    address_family=socket.AF_UNIX

    def __init__(self,path,handler,*,public_origin,max_connections=MAX_CONNECTIONS):
        self.socket_path=Path(path)
        self.socket_identity=None
        origin=validate_public_origin(public_origin)
        parent=self.socket_path.parent
        if (not self.socket_path.is_absolute()
                or parent.resolve(strict=True)!=parent
                or self.socket_path.name in ('','.','..')
                or len(os.fsencode(self.socket_path))>107):
            raise ValueError('invalid private socket path')
        info=parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid()
                or stat.S_IMODE(info.st_mode)!=0o700):
            raise ValueError('socket directory must be owned and mode 0700')
        # Never unlink a stale socket, ordinary file or symlink automatically.
        if os.path.lexists(self.socket_path):
            raise FileExistsError('socket path already exists')
        super().__init__(str(self.socket_path),handler,max_connections=max_connections)
        self.public_origin=origin

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        info=self.socket_path.lstat()
        self.socket_identity=(info.st_dev,info.st_ino)
        os.chmod(self.socket_path,0o600)
        self.server_name='private-unix'
        self.server_port=0

    def server_close(self):
        try:
            super().server_close()
        finally:
            if self.socket_identity is not None:
                try:
                    info=self.socket_path.lstat()
                    if stat.S_ISSOCK(info.st_mode) and (info.st_dev,info.st_ino)==self.socket_identity:
                        self.socket_path.unlink()
                except FileNotFoundError:
                    pass
                self.socket_identity=None


class HeaderDeadlineReader(io.RawIOBase):
    """Keep the standard buffered HTTP parser; bound only header reception."""
    def __init__(self,raw,connection):
        super().__init__()
        self.raw=raw
        self.connection=connection
        self.deadline=None

    def readable(self):
        return True

    def readinto(self,buffer):
        if self.deadline is None:
            return self.raw.readinto(buffer)
        remaining=self.deadline-header_clock()
        if remaining<=0:
            raise TimeoutError
        original=self.connection.gettimeout()
        try:
            self.connection.settimeout(min(original,remaining) if original is not None else remaining)
            count=self.raw.readinto(buffer)
            if header_clock()>=self.deadline:
                raise TimeoutError
            return count
        finally:
            self.connection.settimeout(original)

    def close(self):
        try:
            self.raw.close()
        finally:
            super().close()


class LocalHTTPHandler(BaseHTTPRequestHandler):
    def setup(self):
        # Use one buffer throughout parsing and body reads. The raw wrapper
        # affects blocking reads only while the request line/headers arrive.
        self.rbufsize=0
        super().setup()
        self.connection.settimeout(10)
        self.header_reader=HeaderDeadlineReader(self.rfile,self.connection)
        self.rfile=io.BufferedReader(self.header_reader)

    def handle_one_request(self):
        self.header_reader.deadline=header_clock()+HEADER_DEADLINE
        try:
            return super().handle_one_request()
        finally:
            self.header_reader.deadline=None

    def parse_request(self):
        try:
            return super().parse_request()
        finally:
            # Body reception, response writes and admitted actions use their
            # existing independent limits, even when header parsing failed.
            self.header_reader.deadline=None

    def log_message(self,*args):
        pass  # URLs and private inputs are not logged.

    def reply(self,body,status=200):
        content=page(body)
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
        self.wfile.write(content)

    def allowed(self):
        if self.server.public_origin is not None:
            return self.headers.get_all('Host')==[self.server.public_origin.removeprefix('https://')]
        port=self.server.server_port
        return self.headers.get_all('Host') in ([f'127.0.0.1:{port}'],[f'localhost:{port}'])

    def check_request_boundary(self):
        """Local-only ingress contract; forwarded headers never grant trust.

        Native loopback clients may omit browser metadata. When present,
        metadata must agree with the exact Host origin. CSRF remains required
        for every POST, independently of these additional checks.
        """
        if not self.allowed():
            raise FormRequestError('Ungültiger Host',403)
        # BaseHTTPRequestHandler normalizes a leading //; inspect original
        # request-target as well, before any route or database is reached.
        parts=self.requestline.split()
        target=parts[1] if len(parts)==3 else ''
        if (not target.startswith('/') or target.startswith('//')
                or '\\' in target or '#' in target
                or any(ord(c)<33 or ord(c)==127 for c in target)):
            raise FormRequestError('Ungültiges Anfrageziel',400)
        if any(k.lower()=='forwarded' or k.lower().startswith('x-forwarded-')
               for k in self.headers.keys()):
            raise FormRequestError('Unzulässige Proxy-Header',403)
        if self.headers.get_all('Transfer-Encoding') or self.headers.get_all('Expect'):
            raise FormRequestError('Ungültige Anfrage',400)
        lengths=self.headers.get_all('Content-Length',[])
        types=self.headers.get_all('Content-Type',[])
        if (len(lengths)>1 or len(types)>1
                or (lengths and not re.fullmatch(r'(?:0|[1-9][0-9]{0,9})',lengths[0]))):
            raise FormRequestError('Ungültige Anfrage',400)
        if self.command=='GET':
            if lengths and lengths[0]!='0':
                raise FormRequestError('Ungültige Anfrage',400)
            return
        if len(lengths)!=1 or len(types)!=1:
            raise FormRequestError('Ungültige Anfrage',400)
        host=self.headers['Host']
        scheme='https' if self.server.tls_context is not None or self.server.public_origin is not None else 'http'
        expected=scheme+'://'+host
        origins=self.headers.get_all('Origin',[])
        referers=self.headers.get_all('Referer',[])
        sites=self.headers.get_all('Sec-Fetch-Site',[])
        if (len(origins)>1 or len(referers)>1 or len(sites)>1
                or (origins and origins[0]!=expected)
                or (sites and sites[0] not in ('same-origin','none'))):
            raise FormRequestError('Fremder Anfrageursprung',403)
        if referers:
            try:
                ref=urlsplit(referers[0])
                if ref.scheme!=scheme or ref.netloc!=host:
                    raise ValueError('foreign origin')
            except ValueError:
                raise FormRequestError('Fremder Anfrageursprung',403) from None

    def redirect(self,location):
        self.send_response(303)
        self.send_header('Location',location)
        self.send_header('Cache-Control','no-store')
        self.end_headers()

    def read_body(self,n):
        """Bound total body reception, not just inactivity between reads."""
        deadline=monotonic()+BODY_DEADLINE
        original_timeout=self.connection.gettimeout()
        raw=bytearray()
        try:
            while len(raw)<n:
                remaining=deadline-monotonic()
                if remaining<=0:
                    raise TimeoutError
                self.connection.settimeout(min(original_timeout,remaining)
                                           if original_timeout is not None else remaining)
                chunk=self.rfile.read1(min(BODY_CHUNK,n-len(raw)))
                if monotonic()>=deadline:
                    raise TimeoutError
                if not chunk:
                    break
                raw.extend(chunk)
        except TimeoutError:
            self.close_connection=True
            raise FormRequestError('Zeitlimit für Anfrage überschritten',408) from None
        finally:
            self.connection.settimeout(original_timeout)
        return bytes(raw)

    def read_post_form(self,token,*,package_limit):
        """Return decoded scalar/multivalue fields only after CSRF validation."""
        if self.headers.get_all('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:
            raise FormRequestError('Ungültige Anfrage',400)
        n=int(self.headers.get('Content-Length','0'))
        limit=4096 if self.path in ('/login','/logout') else package_limit if self.path=='/package-preview' else MAX_IMPORT_BODY if self.path in ('/preview','/preview-file') else MAX_BODY
        if not 0<n<=limit:
            raise FormRequestError('Ungültige Anfrage oder Größenlimit',400)
        raw=self.read_body(n)
        if len(raw)!=n:
            raise FormRequestError('Unvollständige Anfrage',400)
        kind=self.headers.get_content_type()
        if self.path=='/package-preview' and kind=='multipart/form-data':
            f=packages.read_upload(self.headers.get('Content-Type'),raw)
            fields={}
        elif self.path=='/preview-file' and kind=='multipart/form-data':
            f=read_upload(self.headers.get('Content-Type'),raw)
            fields={}
        elif self.path not in ('/preview-file','/package-preview') and kind=='application/x-www-form-urlencoded':
            max_fields=455 if self.path=='/organization-bulk-preview' else 205 if self.path=='/organization-assign' else 105 if self.path in ('/commit','/commit-selected') else 60
            fields=parse_qs(raw.decode('utf-8'),keep_blank_values=True,max_num_fields=max_fields,errors='strict')
            if any(len(v)!=1 for k,v in fields.items() if not (self.path in ('/bulk','/organization-bulk-select','/organization-bulk-preview') and k=='selection') and not (self.path=='/organization-bulk-preview' and k in ('add_tag','remove_tag')) and not (self.path in ('/commit','/commit-selected') and k=='include') and not (self.path=='/organization-assign' and k=='tag')):
                raise ValueError('Doppelte Formularfelder')
            f={k:v[0] for k,v in fields.items()}
        else:
            raise FormRequestError('Ungültiges Formularformat',400)
        if not secrets.compare_digest(f.get('csrf','').encode('utf-8'),token.encode('ascii')):
            raise FormRequestError('Ungültige Formularfreigabe',403)
        return f,fields
