"""Local-only experimental web UI and URL/CSV import. No outbound requests."""
import argparse
import atexit
import csv
import re
import secrets
import signal
import sqlite3
import ssl
import shutil
import threading
import time
from contextlib import closing, contextmanager, ExitStack
from datetime import datetime, timezone
from web_http import BoundedHTTPServer, PrivateUnixHTTPServer, validate_public_origin, LocalHTTPHandler, FormRequestError, MAX_BODY, MAX_QUERY_FIELDS, MAX_CONNECTIONS, MAX_IMPORT_BODY
from pathlib import Path
from web_get import handle_get
from web_post import handle_post, IMPORT_PAGE
from web_state import ServerState
from web_auth import Auth, AuthError, cookie_token, cookie_header, load_verifier, verifier_directory, _load_verifier
from urllib.parse import parse_qs, urlsplit, urlencode

from store_v2 import update_wish
from web_schema import open_web_db
from source_registry import SOURCES, check_source, sample_summary
from web_common import esc, price_input, price_text, options, page, money, source_link, signed_money, INTENTS, RESEARCH
from web_prices import price_panel, variant_manage_page, offer_manage_page, price_history_page, observation_changes_page
from web_purchases import purchase_record_table, purchase_history_panel, purchase_history_page, purchase_changes_page
from web_planning import planning_panel, planning_page, planning_summary_page, budget_page
from web_settings import backup_panel, package_panel, settings_panel
from web_organization import org_options, organization_panel, organization_manager, group_panel, bulk_org_selection, bulk_org_form, bulk_org_preview_page
from web_import import browser_export_panel, import_form, preview_page, journal_panel, import_detail, result_page
from web_wishes import wish_form, decision_panel, correction_form, correction_history, WISH_COLUMNS, selected_columns, columns_panel, saved_views_panel, wish_page_details, wish_table, wish_table_rows
from wish_store import add_wish
from field_validation import BASE_TEXT_LIMITS, checked_text, stripped_text
from source_links import checked_url, plan_import, import_rows, import_conflict
from list_import import parse_list, read_upload, ImportInputError
from portal_links import product_key, key_label
from browser_export import bookmarklet
from collections import Counter
from itertools import groupby
import import_journal as journal
import source_corrections as corrections
import managed_backups as backups
import data_packages as packages
import organization as org
import review_reminders as reminders
import saved_views as views
import purchase_planning as planning
import personal_budgets as budgets
import purchase_history as purchases
from wish_lifecycle import list_wishes, decide, set_priority, STATES, PRIORITIES, ACTIONS
from manual_prices import add_alternative, add_offer, record, overview, history, CONDITIONS, AVAILABILITY, reached_targets, change_observation, observation_changes, OFFER_STATES, offer_changes, offer_revision, change_offer_state, replace_offer, variant_revision, variant_changes, change_variant, replace_variant

LIMIT = 100


def parse_import(raw, mode, source):
    # Keep the existing test/CLI-facing helper compatible.
    return parse_list(raw,mode,source)[0]


def make_server(path,port=0,*,max_connections=MAX_CONNECTIONS,verifier=None,tls_context=None,proxy_socket=None,public_origin=None):
    if (proxy_socket is None)!=(public_origin is None):
        raise ValueError('proxy mode requires socket and HTTPS origin')
    if proxy_socket is not None and tls_context is not None:
        raise ValueError('proxy socket and direct TLS are mutually exclusive')
    if (tls_context is not None or proxy_socket is not None) and verifier is None:
        raise ValueError('secure mode requires authentication')
    secure=tls_context is not None or proxy_socket is not None
    auth=Auth(path,verifier) if verifier is not None else None
    state=ServerState(path) if auth is None else None

    class Handler(LocalHTTPHandler):
        def end_headers(self):
            cookie=getattr(self,'auth_cookie',None)
            if cookie is not None:
                self.send_header('Set-Cookie',cookie)
                self.auth_cookie=None
            super().end_headers()

        def reply(self,body,status=200):
            current=getattr(self,'auth_state',None)
            if current is not None:
                body='<form method="post" action="/logout"><input type="hidden" name="csrf" value="'+current.token+'"><button>Abmelden</button></form>'+body
            return super().reply(body,status)

        def auth_dispatch(self):
            if self.command=='GET' and self.path=='/healthz':
                return handle_get(self,path,'')
            key=cookie_token(self.headers,secure=secure)
            current=auth.session(key)
            if self.command=='GET' and self.path=='/login':
                if current is not None:
                    return self.redirect('/')
                try:
                    key,csrf=auth.challenge(key)
                except AuthError:
                    return self.reply('Anmeldung vorübergehend nicht verfügbar.',429)
                self.auth_cookie=cookie_header(key,secure=secure)
                return self.reply('<h2>Anmelden</h2><form method="post" action="/login"><input type="hidden" name="csrf" value="'+csrf+'"><label>Passwort<input type="password" name="password" required autocomplete="current-password"></label><button>Anmelden</button></form>')
            if self.command=='POST' and self.path=='/login':
                if current is not None:
                    return self.reply('Bereits angemeldet.',409)
                csrf=auth.challenge_csrf(key)
                if csrf is None:
                    return self.reply('Anmeldung erneut öffnen. <a href="/login">Anmelden</a>',403)
                try:
                    f,_=self.read_post_form(csrf,package_limit=4096)
                    if set(f)!={'csrf','password'}:
                        raise FormRequestError('Ungültige Anmeldung',400)
                    token=auth.login(key,csrf,f['password'])
                except FormRequestError as error:
                    return self.reply(str(error),error.status)
                except (ValueError,UnicodeError) as error:
                    self.auth_cookie=cookie_header(secure=secure)
                    status=error.status if isinstance(error,AuthError) else 400
                    return self.reply('Anmeldung fehlgeschlagen. <a href="/login">Erneut versuchen</a>',status)
                self.auth_cookie=cookie_header(token,secure=secure)
                return self.redirect('/')
            if current is None:
                if self.command=='GET':
                    return self.redirect('/login')
                return self.reply('Anmeldung erforderlich.',401)
            if self.command=='POST' and self.path=='/logout':
                try:
                    f,_=self.read_post_form(current.token,package_limit=4096)
                    if set(f)!={'csrf'}:
                        raise FormRequestError('Ungültige Abmeldung',400)
                except FormRequestError as error:
                    return self.reply(str(error),error.status)
                except (ValueError,UnicodeError):
                    return self.reply('Ungültige Abmeldung',400)
                auth.logout(key)
                self.auth_cookie=cookie_header(secure=secure)
                return self.redirect('/login')
            self.auth_state=current
            if self.command=='GET':
                return handle_get(self,current.path,current.token)
            return handle_post(self,current,authorize=lambda: auth.session(key) is current)

        def guarded(self,action):
            try:
                self.check_request_boundary()
            except FormRequestError as error:
                self.close_connection=True
                return self.reply(str(error),error.status)
            return self.auth_dispatch() if auth is not None else action()

        def do_GET(self):
            return self.guarded(lambda: handle_get(self,state.path,state.token))

        def do_POST(self):
            return self.guarded(lambda: handle_post(self,state))

    if proxy_socket is not None:
        server=PrivateUnixHTTPServer(proxy_socket,Handler,public_origin=public_origin,max_connections=max_connections)
    else:
        server=BoundedHTTPServer(('127.0.0.1',port),Handler,max_connections=max_connections,tls_context=tls_context)
    server.maintenance=auth.maintenance if auth is not None else state.prune_expired
    return server


def make_tls_context(cert,key):
    from private_files import private_parent, private_file
    # Local operator-controlled certificate/key directory, never an HTTP input.
    private_parent(key)
    private_file(key)
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert,key)
    return context


@contextmanager
def cli_stop_request():
    """Signals only record intent; do not interrupt dispatch or worker drain."""
    stopping=False
    def request_stop(signum,frame):
        nonlocal stopping
        stopping=True
    with ExitStack() as restore:
        for signum in (signal.SIGINT,signal.SIGTERM):
            previous=signal.signal(signum,request_stop)
            restore.callback(signal.signal,signum,previous)
        yield lambda: stopping


def serve_cli(server,stopping):
    """Use the stdlib shutdown contract from a different thread."""
    if stopping():
        return
    finished=threading.Event()
    def watch():
        while not finished.wait(.1):
            if stopping():
                server.shutdown()
                return
    watcher=threading.Thread(target=watch,name='bpv-cli-stop')
    watcher.start()
    try:
        server.serve_forever()
    finally:
        finished.set()
        watcher.join()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=Path('data/web-preview.sqlite'))
    p.add_argument('--port',type=int,default=8788)
    p.add_argument('--auth-file',type=Path,help='private verifier file; loopback mode only')
    p.add_argument('--tls-cert',type=Path,help='local certificate chain; requires --auth-file and --tls-key')
    p.add_argument('--tls-key',type=Path,help='private TLS key file')
    p.add_argument('--proxy-socket',type=Path,help='private Unix socket, no TCP listener')
    p.add_argument('--public-origin',help='exact canonical HTTPS origin for trusted local proxy')
    args=p.parse_args()
    with cli_stop_request() as stopping, ExitStack() as lease:
        try:
            if (args.proxy_socket is None)!=(args.public_origin is None) or (args.proxy_socket is not None and (args.auth_file is None or args.tls_cert is not None or args.tls_key is not None)):
                raise ValueError('invalid proxy configuration')
            if args.public_origin is not None:
                validate_public_origin(args.public_origin)
            if (args.tls_cert is None)!=(args.tls_key is None) or (args.tls_cert is not None and args.auth_file is None):
                raise ValueError('TLS requires certificate, key and authentication')
            verifier=None
            if args.auth_file is not None:
                dirfd,name=lease.enter_context(verifier_directory(args.auth_file))
                verifier=_load_verifier(name,dirfd=dirfd)
            tls_context=make_tls_context(args.tls_cert,args.tls_key) if args.tls_cert is not None else None
        except (OSError,ValueError,TypeError):
            p.exit(1,'Ungültige private Authentifizierungs-/TLS-Konfiguration.\n')
        args.db.parent.mkdir(parents=True,exist_ok=True)
        with closing(open_web_db(args.db)):
            pass
        with make_server(args.db,args.port,verifier=verifier,tls_context=tls_context,proxy_socket=args.proxy_socket,public_origin=args.public_origin) as server:
            if verifier is not None:
                # Keep lease until process teardown, even if closing the
                # server is interrupted. Non-daemon workers drain before
                # interpreter atexit; abrupt process death releases the FD.
                server.daemon_threads=False
                atexit.register(lease.pop_all().close)
            if args.proxy_socket is not None:
                print('Bestpreis-Validator: privater Proxy-Socket aktiv',flush=True)
            else:
                scheme='https' if tls_context is not None else 'http'
                print(f'Bestpreis-Validator: {scheme}://127.0.0.1:{server.server_port}',flush=True)
            serve_cli(server,stopping)


if __name__=='__main__':
    main()
