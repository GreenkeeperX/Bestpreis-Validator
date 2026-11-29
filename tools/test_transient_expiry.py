"""Deterministic maintenance regressions for transient preview resources."""
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from time import monotonic

from web_auth import Auth, IDLE, CHALLENGE_TTL
from web_preview import make_server
from web_state import ServerState
from web_storage_routes import handle_package
import ssl
import tempfile
import http.client


class TransientExpiryTests(unittest.TestCase):
    def test_expired_preview_is_released_without_route_access(self):
        state=ServerState(Path('synthetic.sqlite'))
        state.staged_package.update(deadline=600,data=object())
        state.staged_organization.update(deadline=601,plan=object())
        state.prune_expired(599)
        self.assertTrue(state.staged_package)
        state.prune_expired(600)
        self.assertFalse(state.staged_package)
        self.assertTrue(state.staged_organization)
        state.prune_expired(601)
        self.assertFalse(state.staged_organization)

    def test_busy_preview_is_not_interrupted_or_blocking(self):
        state=ServerState(Path('synthetic.sqlite'))
        state.staged_package.update(deadline=1,data=object())
        state.staged_organization.update(deadline=1,plan=object())
        done=threading.Event()
        with state.package_lock:
            worker=threading.Thread(target=lambda: (state.prune_expired(2),done.set()),daemon=True)
            worker.start()
            self.assertTrue(done.wait(2))
            self.assertTrue(state.staged_package)
            self.assertFalse(state.staged_organization)
        worker.join(2)
        state.prune_expired(2)
        self.assertFalse(state.staged_package)

    def test_authenticated_maintenance_does_not_refresh_session(self):
        now=[0]
        class Verifier:
            def check(self,password):
                return True
        auth=Auth(Path('synthetic.sqlite'),Verifier(),clock=lambda:now[0])
        key,csrf=auth.challenge()
        active=auth.login(key,csrf,'synthetic')
        state=auth.session(active)
        state.staged_package.update(deadline=600,data=object())
        now[0]=600
        auth.maintenance()
        self.assertFalse(state.staged_package)
        self.assertEqual(auth.sessions[active][1],0)
        pending,_=auth.challenge()
        now[0]=600+CHALLENGE_TTL
        auth.maintenance()
        self.assertNotIn(pending,auth.challenges)
        self.assertIn(active,auth.sessions)
        now[0]=IDLE
        auth.maintenance()
        self.assertNotIn(active,auth.sessions)

    def test_busy_auth_lock_does_not_block_maintenance(self):
        auth=Auth(Path('synthetic.sqlite'),object(),clock=lambda:0)
        done=threading.Event()
        with auth.lock:
            worker=threading.Thread(target=lambda: (auth.maintenance(),done.set()),daemon=True)
            worker.start()
            self.assertTrue(done.wait(2))
        worker.join(2)
        self.assertFalse(worker.is_alive())

    def test_package_confirmation_at_deadline_rejected_before_database(self):
        state=ServerState(Path('synthetic.sqlite'))
        state.staged_package.update(deadline=600,key='synthetic',data=object())
        handler=Mock()
        handler.path='/package-confirm'
        with patch('web_storage_routes.time.monotonic',return_value=600),patch('web_storage_routes.open_web_db',side_effect=AssertionError('expired package reached database')):
            handle_package(handler,state,{'key':'synthetic'})
        self.assertFalse(state.staged_package)
        self.assertEqual(handler.reply.call_args.args[1],409)

    def test_secure_server_modes_use_same_maintenance(self):
        for mode in ('tls','unix'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as root:
                auth=Auth(Path('synthetic.sqlite'),object(),clock=lambda:0)
                kwargs={'tls_context':ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)} if mode=='tls' else {'proxy_socket':Path(root)/'test.sock','public_origin':'https://example.test'}
                with patch('web_preview.Auth',return_value=auth),patch.object(auth,'maintenance',wraps=auth.maintenance) as maintenance:
                    with make_server(auth.path,verifier=auth.verifier,**kwargs) as server:
                        server.service_actions()
                    maintenance.assert_called_once_with()


    def test_idle_server_releases_expired_preview_without_requests(self):
        state=ServerState(Path('synthetic.sqlite'))
        state.staged_package.update(deadline=monotonic()-1,data=object())
        with patch('web_preview.ServerState',return_value=state):
            with make_server(state.path) as server:
                server.service_actions()
                self.assertFalse(state.staged_package)

    def test_server_sweeps_authenticated_states_without_refresh(self):
        now=[0]
        class Verifier:
            def check(self,password):
                return True
        auth=Auth(Path('synthetic.sqlite'),Verifier(),clock=lambda:now[0])
        key,csrf=auth.challenge()
        active=auth.login(key,csrf,'synthetic')
        state=auth.session(active)
        state.staged_organization.update(deadline=600,plan=object())
        now[0]=600
        with patch('web_preview.Auth',return_value=auth):
            with make_server(state.path,verifier=auth.verifier) as server:
                server.service_actions()
                self.assertFalse(state.staged_organization)
                self.assertEqual(auth.sessions[active][1],0)

    def test_serve_forever_runs_maintenance_when_idle(self):
        state=ServerState(Path('synthetic.sqlite'))
        state.staged_package.update(deadline=monotonic()-1,data=object())
        done=threading.Event()
        with patch('web_preview.ServerState',return_value=state):
            with make_server(state.path) as server:
                original=server.service_actions
                def tick():
                    original()
                    done.set()
                with patch.object(server,'service_actions',side_effect=tick):
                    thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.01},daemon=True)
                    thread.start()
                    try:
                        self.assertTrue(done.wait(2))
                        self.assertFalse(state.staged_package)
                        c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
                        try:
                            c.request('GET','/healthz')
                            response=c.getresponse()
                            self.assertEqual(response.status,200)
                            response.read()
                        finally:
                            c.close()
                    finally:
                        server.shutdown()
                        thread.join(2)
                self.assertFalse(thread.is_alive())


if __name__=='__main__':
    unittest.main()
