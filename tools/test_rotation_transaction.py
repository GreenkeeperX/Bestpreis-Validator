"""Real authenticated budget transaction during CLI shutdown; synthetic data only.

The test barrier is after INSERT and before the real transaction commits.
No mocked authorization, database write, commit, rollback or server shutdown.
"""
import http.client
import re
import select
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode

from web_auth import make_verifier, rotate_verifier, write_verifier

TOOLS = Path(__file__).resolve().parent
OLD = 'synthetic-old-password'
NEW = 'synthetic-new-password'
CHILD = '''import sys,time
from pathlib import Path
from contextlib import contextmanager
import personal_budgets,web_preview
entered,release=map(Path,sys.argv[1:3])
sys.argv=[sys.argv[0],*sys.argv[3:]]
original=personal_budgets.transaction
@contextmanager
def paused(db):
    with original(db):
        yield
        # The actual budget INSERT has executed; the real transaction is open.
        assert db.in_transaction
        assert db.execute("SELECT budget_cents FROM personal_budgets WHERE scope_key='2030-01'").fetchone()[0]==12345
        entered.touch()
        deadline=time.monotonic()+12
        while not release.exists():
            if time.monotonic()>=deadline:
                raise RuntimeError('test barrier expired')
            time.sleep(.01)
personal_budgets.transaction=paused
web_preview.main()
'''


class RotationTransactionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / 'test.sqlite'
        auth = self.root / 'auth'
        auth.mkdir(mode=0o700)
        self.verifier = auth / 'verifier.json'
        write_verifier(self.verifier, make_verifier(OLD))
        self.entered = self.root / 'entered'
        self.release = self.root / 'release'

    def start(self, barrier=False):
        args = [sys.executable, '-c', CHILD, str(self.entered), str(self.release)] if barrier else [sys.executable, 'web_preview.py']
        proc = subprocess.Popen(args + ['--db', str(self.db), '--auth-file', str(self.verifier), '--port', '0'],
                                cwd=TOOLS, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.stop, proc)
        self.assertTrue(select.select([proc.stdout], [], [], 10)[0], 'CLI startup timeout')
        match = re.search(r'127\.0\.0\.1:(\d+)', proc.stdout.readline())
        self.assertIsNotNone(match, 'CLI startup failed')
        return proc, int(match.group(1))

    @staticmethod
    def stop(proc):
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        proc.stdout.close()
        proc.stderr.close()

    @staticmethod
    def request(port, method, path, fields=None, cookie=None):
        headers = {'Cookie': cookie} if cookie else {}
        if fields is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=5)) as conn:
            conn.request(method, path, urlencode(fields) if fields is not None else None, headers)
            r = conn.getresponse()
            return r.status, dict(r.getheaders()), r.read().decode()

    def login(self, port, password):
        status, headers, body = self.request(port, 'GET', '/login')
        self.assertEqual(status, 200)
        pending = headers['Set-Cookie'].split(';')[0]
        csrf = re.search(r'name="csrf" value="([^"]+)"', body).group(1)
        status, headers, _ = self.request(port, 'POST', '/login', {'csrf': csrf, 'password': password}, pending)
        return status, headers.get('Set-Cookie', '').split(';')[0]

    def persisted(self, expected):
        with closing(sqlite3.connect(self.db, timeout=2)) as db:
            self.assertEqual(db.execute('SELECT kind,scope_key,budget_cents FROM personal_budgets').fetchall(), expected)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def exercise(self, force):
        proc, port = self.start(barrier=True)
        status, cookie = self.login(port, OLD)
        self.assertEqual(status, 303)
        status, _, body = self.request(port, 'GET', '/budgets', cookie=cookie)
        self.assertEqual(status, 200)
        csrf = re.search(r'name="csrf" value="([^"]+)"', body).group(1)
        fields = {'csrf': csrf, 'kind': 'month', 'scope_key': '2030-01', 'amount': '123.45'}
        # Negative control: wrong CSRF must not even enter the transaction.
        self.assertEqual(self.request(port, 'POST', '/budget-create', fields | {'csrf': 'invalid'}, cookie)[0], 403)
        self.assertFalse(self.entered.exists())
        self.persisted([])
        with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=5)) as conn:
            conn.request('POST', '/budget-create', urlencode(fields), {'Cookie': cookie, 'Content-Type': 'application/x-www-form-urlencoded'})
            deadline = time.monotonic() + 5
            while not self.entered.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(self.entered.exists(), 'transaction did not reach pre-commit barrier')
            self.persisted([])  # uncommitted write not visible to other connection
            proc.send_signal(signal.SIGTERM)
            deadline = time.monotonic() + 4
            while True:
                with closing(socket.socket()) as probe:
                    probe.settimeout(.2)
                    if probe.connect_ex(('127.0.0.1', port)) != 0:
                        break
                self.assertLess(time.monotonic(), deadline, 'listener still accepting')
                time.sleep(.02)
            self.assertIsNone(proc.poll(), 'server abandoned admitted transaction')
            with self.assertRaises(BlockingIOError):
                rotate_verifier(self.verifier, OLD, NEW)
            proc.send_signal(signal.SIGTERM)
            with self.assertRaises(BlockingIOError):
                rotate_verifier(self.verifier, OLD, NEW)
            if force:
                proc.kill()
                self.assertEqual(proc.wait(timeout=5), -signal.SIGKILL)
                self.persisted([])
            else:
                self.release.touch()
                r = conn.getresponse()
                self.assertEqual(r.status, 303)
                r.read()
                self.assertEqual(proc.wait(timeout=5), 0)
                self.persisted([('month', '2030-01', 12345)])
        rotate_verifier(self.verifier, OLD, NEW)
        restarted, port = self.start()
        self.assertEqual(self.request(port, 'GET', '/', cookie=cookie)[0], 303)
        self.assertEqual(self.login(port, OLD)[0], 401)
        self.assertEqual(self.login(port, NEW)[0], 303)
        self.persisted([] if force else [('month', '2030-01', 12345)])
        restarted.send_signal(signal.SIGTERM)
        self.assertEqual(restarted.wait(timeout=5), 0)

    def test_sigterm_commits_admitted_budget_before_releasing_lease(self):
        self.exercise(force=False)

    def test_sigkill_rolls_back_uncommitted_budget_before_rotation(self):
        self.exercise(force=True)


if __name__ == '__main__':
    unittest.main()
