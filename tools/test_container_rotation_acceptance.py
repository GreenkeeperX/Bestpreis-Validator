"""R45.2b.2: manual Docker acceptance of the offline password rotation contract.

Synthetic data only, disposable volume and temporary bind directories; no ports,
no network, no real verifier. Needs root on a disposable Docker host (bind
directories are chowned to UID 10001) and an image built from this checkout:

    docker build -t bpv:rotation-test .
    sudo python3 tools/test_container_rotation_acceptance.py bpv:rotation-test tools

Checks: hardened runtime (read-only root, UID 10001, no capabilities, network
none, read-only auth mount), EROFS through the read-only mount, refused start
while maintenance holds the exclusive lease, docker stop with an admitted
authenticated SQLite transaction (drain, commit, exit 0), expired stop grace
period (SIGKILL, rollback), offline rotation, restart, old session/password
rejected. Not part of CI; not a power-loss or target-system test.
"""
import http.client, json, os, re, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlencode

if len(sys.argv) != 3 or os.geteuid() != 0:
    raise SystemExit(__doc__)
IMAGE, TOOLS = sys.argv[1], Path(sys.argv[2]).resolve()
CHILD = re.search(r"CHILD = '''(.*?)'''", (TOOLS/'test_rotation_transaction.py').read_text(), re.S).group(1)
ORIGIN = 'https://bpv.example.test'
OLD, NEW = 'synthetic-old-password', 'synthetic-new-password'
UID = 10001
run_id = os.urandom(4).hex()
VOL = f'bpv-r452b2-{run_id}'
results = []

def check(cond, label):
    results.append((bool(cond), label))
    print(('PASS ' if cond else 'FAIL ') + label, flush=True)
    if not cond:
        raise SystemExit(1)

def sh(*a, check_rc=True, **kw):
    r = subprocess.run(a, capture_output=True, text=True, **kw)
    if check_rc and r.returncode:
        raise RuntimeError(f'{a}: {r.returncode}\n{r.stdout}\n{r.stderr}')
    return r

tmp = Path(tempfile.mkdtemp(prefix='bpv-acc-'))
os.chmod(tmp, 0o755)
auth, sock, barrier = (tmp/x for x in ('auth', 'sock', 'barrier'))
for d in (auth, sock, barrier):
    d.mkdir(mode=0o700); os.chown(d, UID, UID)
HARDEN = ['--user', f'{UID}:{UID}', '--init', '--read-only', '--cap-drop', 'ALL',
          '--security-opt', 'no-new-privileges:true', '--network', 'none',
          '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777',
          '--memory', '384m', '--pids-limit', '64', '-w', '/app/tools']

def maint(code, *extra, rw=True):
    """One-off maintenance container: auth mounted writable (original path)."""
    return sh('docker', 'run', '--rm', *HARDEN, *extra, '-v', f'{auth}:/auth' + ('' if rw else ':ro'),
              IMAGE, 'python', '-c', code, check_rc=False)

def server(name, *, barrier_mode, stop_timeout=60):
    cmd = (['python', '-c', CHILD, '/barrier/entered', '/barrier/release'] if barrier_mode else ['python', 'web_preview.py'])
    cmd += ['--db', '/data/bestpreis.sqlite', '--auth-file', '/auth/verifier.json',
            '--proxy-socket', '/run/bpv/app.sock', '--public-origin', ORIGIN]
    return sh('docker', 'run', '-d', '--name', name, *HARDEN, '--stop-timeout', str(stop_timeout),
              '-v', f'{VOL}:/data', '-v', f'{auth}:/auth:ro', '-v', f'{sock}:/run/bpv', '-v', f'{barrier}:/barrier',
              IMAGE, *cmd, check_rc=False)

def wait_socket(timeout=20):
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        try:
            if request('GET', '/healthz')[0] == 200:
                return True
        except OSError:
            pass
        time.sleep(.1)
    return False

class UnixConn(http.client.HTTPConnection):
    def __init__(self): super().__init__(ORIGIN.removeprefix('https://'), timeout=5)
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX); self.sock.settimeout(5); self.sock.connect(str(sock/'app.sock'))

def request(method, path, fields=None, cookie=None):
    headers = {'Cookie': cookie} if cookie else {}
    if fields is not None: headers['Content-Type'] = 'application/x-www-form-urlencoded'
    c = UnixConn()
    try:
        c.request(method, path, urlencode(fields) if fields is not None else None, headers)
        r = c.getresponse(); return r.status, dict(r.getheaders()), r.read().decode()
    finally: c.close()

def login(password):
    s, h, b = request('GET', '/login'); pending = h['Set-Cookie'].split(';')[0]
    csrf = re.search(r'name="csrf" value="([^"]+)"', b).group(1)
    s, h, _ = request('POST', '/login', {'csrf': csrf, 'password': password}, pending)
    return s, h.get('Set-Cookie', '').split(';')[0]

def accepts():
    with socket.socket(socket.AF_UNIX) as p:
        p.settimeout(.3)
        return p.connect_ex(str(sock/'app.sock')) == 0

def state(name):
    return json.loads(sh('docker', 'inspect', name).stdout)[0]

def db_rows():
    code = ("import sqlite3;d=sqlite3.connect('/data/bestpreis.sqlite');"
            "print(d.execute('SELECT kind,scope_key,budget_cents FROM personal_budgets ORDER BY scope_key').fetchall());"
            "print(d.execute('PRAGMA integrity_check').fetchone()[0])")
    r = sh('docker', 'run', '--rm', *HARDEN, '-v', f'{VOL}:/data:ro', IMAGE, 'python', '-c', code)
    rows, integ = r.stdout.strip().splitlines(); return rows, integ

ROTATE = f"from web_auth import rotate_verifier; rotate_verifier('/auth/verifier.json',{OLD!r},{NEW!r}); print('rotated')"

def admitted_transaction(name, scope, stop_timeout):
    """Start barrier server, admit a real authenticated budget POST, then docker stop."""
    for f in ('entered', 'release'): (barrier/f).unlink(missing_ok=True)
    check(server(name, barrier_mode=True, stop_timeout=stop_timeout).returncode == 0, f'{name}: container started')
    check(wait_socket(), f'{name}: healthz 200 via private Unix socket')
    s, cookie = login(OLD); check(s == 303, f'{name}: login with current password')
    s, _, body = request('GET', '/budgets', cookie=cookie); check(s == 200, f'{name}: authenticated GET')
    csrf = re.search(r'name="csrf" value="([^"]+)"', body).group(1)
    fields = {'csrf': csrf, 'kind': 'month', 'scope_key': scope, 'amount': '123.45'}
    check(request('POST', '/budget-create', fields | {'csrf': 'invalid'}, cookie)[0] == 403
          and not (barrier/'entered').exists(), f'{name}: wrong CSRF rejected before transaction')
    c = UnixConn(); c.connect()
    c.request('POST', '/budget-create', urlencode(fields), {'Cookie': cookie, 'Content-Type': 'application/x-www-form-urlencoded'})
    deadline = time.monotonic()+5
    while not (barrier/'entered').exists() and time.monotonic() < deadline: time.sleep(.01)
    check((barrier/'entered').exists(), f'{name}: transaction reached pre-commit barrier')
    t0 = time.monotonic()
    stopper = subprocess.Popen(['docker', 'stop', '-t', str(stop_timeout), name], stdout=subprocess.DEVNULL)
    deadline = time.monotonic()+5
    while accepts() and time.monotonic() < deadline: time.sleep(.05)
    check(not accepts(), f'{name}: listener closed after docker stop (SIGTERM)')
    check(state(name)['State']['Running'], f'{name}: container still running while admitted transaction pending')
    r = maint(ROTATE)
    check(r.returncode != 0 and 'BlockingIOError' in r.stderr, f'{name}: concurrent rotation blocked by lease during drain')
    return c, stopper, t0, cookie

try:
    sh('docker', 'volume', 'create', VOL)
    # Image and fresh-volume properties
    info = json.loads(sh('docker', 'image', 'inspect', IMAGE).stdout)[0]
    check(info['Config']['User'] == '10001:10001', 'image runs as UID/GID 10001')
    # Initial publication inside container (non-interactive API, synthetic password)
    r = maint(f"from web_auth import make_verifier,write_verifier; write_verifier('/auth/verifier.json',make_verifier({OLD!r}))")
    check(r.returncode == 0 and (auth/'verifier.json').stat().st_uid == UID
          and oct((auth/'verifier.json').stat().st_mode & 0o777) == '0o600', 'verifier created in container: owner 10001, mode 0600')
    r = sh('docker', 'run', '--rm', '-i', *HARDEN, '-v', f'{auth}:/auth', IMAGE, 'python', 'web_auth.py', 'rotate', '/auth/verifier.json', check_rc=False, input='x\n')
    check(r.returncode == 1 and 'rejected' in r.stderr, 'CLI rotate without TTY refused in container')
    r = maint(ROTATE, rw=False)
    check(r.returncode != 0 and ('Read-only file system' in r.stderr or 'EROFS' in r.stderr or 'Errno 30' in r.stderr), 'rotation through read-only auth mount fails (EROFS), old verifier kept')

    # Concurrent start while maintenance holds the exclusive lease
    hold = subprocess.Popen(['docker', 'run', '--rm', '--name', f'bpv-maint-{run_id}', *HARDEN, '-v', f'{auth}:/auth', '-v', f'{barrier}:/barrier', IMAGE, 'python', '-c',
        "import time,pathlib\nfrom web_auth import verifier_directory\nwith verifier_directory('/auth/verifier.json',exclusive=True):\n pathlib.Path('/barrier/held').touch()\n while not pathlib.Path('/barrier/drop').exists(): time.sleep(.05)\n"])
    deadline = time.monotonic()+20
    while not (barrier/'held').exists() and time.monotonic() < deadline: time.sleep(.05)
    check((barrier/'held').exists(), 'maintenance container holds exclusive lease')
    name = f'bpv-blocked-{run_id}'
    server(name, barrier_mode=False)
    sh('docker', 'wait', name)
    st = state(name)['State']
    logs = sh('docker', 'logs', name).stderr
    check(st['ExitCode'] == 1 and 'Ungültige private Authentifizierungs' in logs and not (sock/'app.sock').exists(), 'server start refused while maintenance lease held (exit 1, no socket)')
    sh('docker', 'rm', name); (barrier/'drop').touch(); hold.wait(timeout=20)
    for f in ('held', 'drop'): (barrier/f).unlink()

    # 1) Regular docker stop with admitted transaction inside grace period
    name = f'bpv-drain-{run_id}'
    c, stopper, t0, pre_cookie = admitted_transaction(name, '2030-01', 60)
    st = state(name)
    check(st['HostConfig']['ReadonlyRootfs'] and st['HostConfig']['CapDrop'] == ['ALL'] and st['Config']['User'] == '10001:10001'
          and {m['Destination']: m['RW'] for m in st['Mounts']}['/auth'] is False, 'runtime: read-only root, no capabilities, UID 10001, auth mount read-only')
    rows, _ = db_rows(); check(rows == '[]', 'uncommitted write not visible to separate reader')
    (barrier/'release').touch()
    resp = c.getresponse(); status = resp.status; resp.read(); c.close()
    stopper.wait(timeout=70)
    st = state(name)['State']
    check(status == 303 and st['ExitCode'] == 0 and not st['OOMKilled'], f'drain: admitted POST answered 303, container exit 0 after {time.monotonic()-t0:.1f}s')
    check(not (sock/'app.sock').exists(), 'drain: own socket removed on regular stop')
    rows, integ = db_rows(); check(rows == "[('month', '2030-01', 12345)]" and integ == 'ok', 'drain: transaction committed exactly once, integrity ok')
    sh('docker', 'rm', name)

    # 2) Grace period expires -> SIGKILL -> rollback
    name = f'bpv-kill-{run_id}'
    c, stopper, t0, _ = admitted_transaction(name, '2030-02', 3)
    stopper.wait(timeout=30)
    st = state(name)['State']
    check(st['ExitCode'] == 137, f'kill: grace period (3s) expired, SIGKILL exit 137 after {time.monotonic()-t0:.1f}s')
    try: c.getresponse(); got = True
    except (http.client.HTTPException, OSError): got = False
    c.close(); check(not got, 'kill: client gets no success response')
    rows, integ = db_rows(); check(rows == "[('month', '2030-01', 12345)]" and integ == 'ok', 'kill: uncommitted budget rolled back, integrity ok')
    stale = (sock/'app.sock').exists()
    print(f'INFO (R51) stale socket after SIGKILL: {stale}')
    sh('docker', 'rm', name)
    if stale:
        name = f'bpv-stale-{run_id}'
        server(name, barrier_mode=False); sh('docker', 'wait', name)
        print('INFO (R51) restart with stale socket: exit', state(name)['State']['ExitCode'], sh('docker', 'logs', name).stderr.strip()[-200:])
        sh('docker', 'rm', name)
        (sock/'app.sock').unlink()  # operator step after forced stop

    # 3) Offline rotation after full stop, restart, sessions/passwords
    r = maint(ROTATE); check(r.returncode == 0 and 'rotated' in r.stdout, 'rotation succeeds after container fully stopped')
    check((auth/'verifier.json').stat().st_uid == UID and (auth/'verifier.json').stat().st_mode & 0o777 == 0o600
          and sorted(p.name for p in auth.iterdir()) == ['verifier.json'], 'rotated verifier 0600/10001, no temporary leftovers')
    name = f'bpv-restart-{run_id}'
    # old session cookie from before rotation
    check(server(name, barrier_mode=False).returncode == 0 and wait_socket(), 'restart with new verifier')
    s, h, _ = request('GET', '/budgets', cookie=pre_cookie)
    check(s == 303 and '/login' in h.get('Location', ''), 'session cookie from before rotation rejected after restart')
    s, new_cookie = login(NEW); check(s == 303, 'new password accepted after restart')
    check(request('GET', '/budgets', cookie=new_cookie)[0] == 200, 'new session works')
    check(login(OLD)[0] == 401, 'old password rejected after restart')
    rows, integ = db_rows(); check(rows == "[('month', '2030-01', 12345)]" and integ == 'ok', 'data unchanged after rotation and restart')
    sh('docker', 'stop', name); check(state(name)['State']['ExitCode'] == 0, 'final regular stop exit 0'); sh('docker', 'rm', name)
finally:
    subprocess.run(f"docker ps -aq --filter name={run_id} | xargs -r docker rm -f", shell=True, capture_output=True)
    subprocess.run(['docker', 'volume', 'rm', '-f', VOL], capture_output=True)
    shutil.rmtree(tmp, ignore_errors=True)
print(f'{sum(ok for ok, _ in results)}/{len(results)} checks passed')
