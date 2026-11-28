"""Fixed source registry and bounded connection diagnostics, not price adapters."""
import ipaddress
import json
import socket
import ssl
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from extraction_v2 import extract_v2
from field_validation import MAX_TIMESTAMP, valid_int

@dataclass(frozen=True)
class Source:
    name: str
    role: str
    host: str
    url: str
    mode: str
    access: str
    alias: str = ''

SOURCES={
    'geizhals':Source('Geizhals','Listen / Preise','geizhals.de','https://geizhals.de/','tls','Portalimport und HTTP-Rechte offen'),
    'idealo':Source('Idealo','Listen / Preise','www.idealo.de','https://www.idealo.de/','tls','Privater Browserexport / HTTP-Rechte offen'),
    'amazon':Source('Amazon','Listen / Preise','www.amazon.de','https://www.amazon.de/','tls','Autorisierter Export / HTTP-Rechte offen'),
    'google':Source('Google Shopping','Händlerentdeckung','www.google.com','https://shopping.google.de/','tls','Suchlink; keine Such-API'),
    'mydealz':Source('mydealz','Deals','www.mydealz.de','https://www.mydealz.de/','tls','Suchlink; RSS / Rechte offen'),
    'topcashback':Source('TopCashback','Cashback','www.topcashback.de','https://www.topcashback.de/','tls','Anbieterbedingungen / HTTP-Rechte offen'),
    'shoop':Source('Shoop','Cashback','www.shoop.de','https://www.shoop.de/','tls','HTTP-Rechte / Adapter offen'),
    'optimizer':Source('Cashback Optimizer','Sparhinweise','cashback-optimizer.de','https://cashback-optimizer.de/','tls','API / Datenlizenz offen','https://kolateeprojects.gitlab.io/cashback_optimizer/'),
    'payback':Source('PAYBACK','Punkte / Coupons','www.payback.de','https://www.payback.de/','tls','Optional; persönliche Coupons lokal'),
    'igraal':Source('iGraal','Cashback','de.igraal.com','https://de.igraal.com/','tls','Optional; Adapter offen'),
    'shopback':Source('ShopBack','Cashback','www.shopback.de','https://www.shopback.de/','tls','Optional; Adapter offen'),
    'corporate':Source('Corporate Benefits','Persönliche Vorteile','','https://www.corporate-benefits.de/','none','Nur autorisierte lokale Erfassung'),
    'check24':Source('CHECK24','Ergänzende Preise','preisvergleich.check24.de','https://preisvergleich.check24.de/','tls','Nachrangig; Adapter offen'),
    'keepa':Source('Keepa','Preishistorie','keepa.com','https://keepa.com/','tls','Optional; API und Kosten offen'),
    'manual':Source('Direkte Händler','Preise / Gutscheine','','','none','Lokale HTML-Probe; keine beliebigen Netzabrufe'),
    'diagnostic':Source('Netzwerkdiagnose','Technischer Referenztest','example.com','https://example.com/','http','Öffentlicher Referenzhost, HEAD /; kein Produktadapter'),
}

STATUSES={'running':'Läuft','dns_error':'DNS fehlgeschlagen','unsafe_address':'Nicht öffentliche Adresse','tcp_error':'TCP fehlgeschlagen','tls_error':'TLS fehlgeschlagen','tls_ok':'DNS/TLS erfolgreich','http_ok':'HTTP erreichbar','http_redirect':'HTTP-Weiterleitung (nicht verfolgt)','http_blocked':'HTTP gesperrt / limitiert','http_error':'HTTP-Fehler','timeout':'Zeitlimit','internal_error':'Diagnosefehler'}
SUCCESS={'tls_ok','http_ok'}
COOLDOWN=60
BLOCK_COOLDOWN=3600
LEASE=40
TIMEOUT=12


def init_checks(db):
    if not db.in_transaction:
        raise ValueError('migration transaction required')
    db.execute("""CREATE TABLE source_checks(
        source_id TEXT PRIMARY KEY, status TEXT NOT NULL,
        started_at INTEGER NOT NULL, finished_at INTEGER,
        last_success INTEGER, next_at INTEGER NOT NULL,
        duration_ms INTEGER, http_status INTEGER,
        CHECK(next_at>=started_at))""")


def public_addresses(host):
    # Reject the entire mixed DNS answer rather than choosing a seemingly safe subset.
    rows=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM,proto=socket.IPPROTO_TCP)
    if not rows:
        raise socket.gaierror('empty DNS answer')
    result=[]
    for family,kind,proto,_,address in rows:
        ip=ipaddress.ip_address(address[0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local or ip.is_unspecified or getattr(ip,'ipv4_mapped',None) is not None:
            raise ValueError('non-public address')
        if (family,kind,proto,address) not in result:
            result.append((family,kind,proto,address))
    return result


def probe(source_id):
    """Worker only. Connect to a validated numeric address, retain TLS hostname."""
    source=SOURCES[source_id]
    if source.mode=='none':
        raise ValueError('source not enabled for diagnostics')
    try:
        addresses=public_addresses(source.host)
    except socket.gaierror:
        return {'status':'dns_error'}
    except ValueError:
        return {'status':'unsafe_address'}
    # Single connection per click; do not retry through alternative IPs.
    family,kind,proto,address=addresses[0]
    with socket.socket(family,kind,proto) as sock:
        sock.settimeout(4)
        try:
            sock.connect(address)
        except OSError:
            return {'status':'tcp_error'}
        try:
            with ssl.create_default_context().wrap_socket(sock,server_hostname=source.host) as tls:
                if source.mode=='tls':
                    return {'status':'tls_ok'}
                # Fixed HEAD, no cookies, proxy, query, redirect or product data.
                import http.client
                tls.sendall(('HEAD / HTTP/1.1\r\nHost: '+source.host+'\r\nUser-Agent: Bestpreis-Validator-Diagnostic/0.1\r\nConnection: close\r\n\r\n').encode('ascii'))
                response=http.client.HTTPResponse(tls,method='HEAD')
                try:
                    response.begin()
                    code=response.status
                    retry=response.getheader('Retry-After')
                    delay=0
                    if retry:
                        from email.utils import parsedate_to_datetime
                        try:
                            if retry.isascii() and retry.isdecimal():
                                delay=min(int(retry),2**31-1)
                            else:
                                delay=max(0,min(int(parsedate_to_datetime(retry).timestamp()-time.time()),2**31-1))
                        except (ValueError,TypeError,OverflowError):
                            pass
                    status='http_ok' if 200<=code<300 else 'http_blocked' if code in (403,429) else 'http_redirect' if 300<=code<400 else 'http_error'
                    return {'status':status,'http_status':code,'retry_after':delay}
                finally:
                    response.close()
        except ssl.SSLError:
            return {'status':'tls_error'}
        except (OSError,ValueError):
            return {'status':'timeout' if source.mode=='http' else 'tls_error'}


def run_worker(source_id):
    """Hard wall-clock limit includes DNS; no network in the web process."""
    try:
        p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker',source_id],
                         capture_output=True,timeout=TIMEOUT,check=True)
        result=json.loads(p.stdout)
        if not isinstance(result,dict) or result.get('status') not in set(STATUSES)-{'running'}:
            raise ValueError('worker result')
        code=result.get('http_status')
        delay=result.get('retry_after',0)
        if code is not None and (SOURCES[source_id].mode!='http' or not valid_int(code,100,599)):
            raise ValueError('worker HTTP status')
        if type(delay) is not int or not 0<=delay<=2**31-1:
            raise ValueError('worker cooldown')
        return {'status':result['status'],'http_status':code,'retry_after':delay}
    except subprocess.TimeoutExpired:
        return {'status':'timeout'}
    except (OSError,subprocess.SubprocessError,ValueError,TypeError):
        return {'status':'internal_error'}


def validate_finished_check(source_id,status,started,finished,last_success,next_at,duration_ms,http_status):
    if (not isinstance(source_id,str) or source_id not in SOURCES or SOURCES[source_id].mode=='none'
            or not isinstance(status,str) or status not in set(STATUSES)-{'running'}):
        raise ValueError('invalid source diagnostic')
    if (not all(valid_int(v,0,MAX_TIMESTAMP) for v in (started,finished,next_at))
            or finished<started or next_at<started
            or (last_success is not None and not valid_int(last_success,0,finished))):
        raise ValueError('invalid diagnostic times')
    if duration_ms is not None and not valid_int(duration_ms):
        raise ValueError('invalid diagnostic duration')
    if http_status is not None and (SOURCES[source_id].mode!='http' or not valid_int(http_status,100,599)):
        raise ValueError('invalid HTTP status')


def validate_stored_check(row):
    source_id,status,started,finished,last_success,next_at,duration_ms,http_status=tuple(row)
    if status!='running':
        validate_finished_check(*tuple(row))
        return
    if (not isinstance(source_id,str) or source_id not in SOURCES or SOURCES[source_id].mode=='none'
            or not valid_int(started,0,MAX_TIMESTAMP-COOLDOWN)
            or next_at!=started+COOLDOWN or not valid_int(next_at,0,MAX_TIMESTAMP)
            or (last_success is not None and not valid_int(last_success,0,started))
            or any(v is not None for v in (finished,duration_ms,http_status))):
        raise ValueError('invalid running diagnostic')


def diagnostic_rows(db):
    """Read valid display records and invalid counts from one statement."""
    known=set()
    count=0
    valid={}
    for row in db.execute('SELECT source_id,status,started_at,finished_at,last_success,next_at,duration_ms,http_status FROM source_checks'):
        try:
            validate_stored_check(row)
        except ValueError:
            count+=1
            if isinstance(row[0],str) and row[0] in SOURCES:
                known.add(row[0])
        else:
            valid[row[0]]=row
    return valid,known,count


def invalid_checks(db):
    """Report counts/known source IDs only; never return corrupt field values."""
    _,known,count=diagnostic_rows(db)
    return known,count


def reserve(db,source_id,now):
    if not isinstance(source_id,str) or source_id not in SOURCES or SOURCES[source_id].mode=='none':
        raise ValueError('source not enabled')
    if not valid_int(now,0,MAX_TIMESTAMP-COOLDOWN):
        raise ValueError('invalid diagnostic start')
    try:
        db.execute('BEGIN IMMEDIATE')
        # Preserve damaged historical records, but never use them for a
        # cooldown/lease decision or issue another network request.
        if invalid_checks(db)[1]:
            db.commit()
            return 'invalid_history'
        # Expired runs are explicitly marked interrupted; lease exceeds worker limit.
        db.execute("UPDATE source_checks SET status='timeout',finished_at=? WHERE status='running' AND started_at<=?",(now,now-LEASE))
        if db.execute("SELECT 1 FROM source_checks WHERE status='running'").fetchone():
            db.commit()
            return 'busy'
        row=db.execute('SELECT next_at FROM source_checks WHERE source_id=?',(source_id,)).fetchone()
        if row and row[0]>now:
            db.commit()
            return 'cooldown'
        db.execute("""INSERT INTO source_checks(source_id,status,started_at,next_at) VALUES (?,'running',?,?)
            ON CONFLICT(source_id) DO UPDATE SET status='running',started_at=excluded.started_at,
            next_at=excluded.next_at,finished_at=NULL,duration_ms=NULL,http_status=NULL""",(source_id,now,now+COOLDOWN))
        db.commit()
        return 'started'
    except BaseException:
        db.rollback()
        raise


def finish(db,source_id,started,result,now,duration_ms):
    if not isinstance(result,dict) or not valid_int(result.get('retry_after',0),0,2**31-1):
        raise ValueError('invalid diagnostic result')
    status=result.get('status')
    if not isinstance(status,str) or not valid_int(now,0,MAX_TIMESTAMP):
        raise ValueError('invalid diagnostic result')
    delay=max(COOLDOWN,BLOCK_COOLDOWN if status=='http_blocked' else 0,result.get('retry_after',0))
    next_at=now+delay
    validate_finished_check(source_id,status,started,now,now if status in SUCCESS else None,
                            next_at,duration_ms,result.get('http_status'))
    with db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute("SELECT source_id,status,started_at,finished_at,last_success,next_at,duration_ms,http_status FROM source_checks WHERE source_id=? AND started_at=? AND status='running'",(source_id,started)).fetchone()
        if row is None:
            return False
        validate_stored_check(row)
        last_success=now if status in SUCCESS else row[4]
        validate_finished_check(source_id,status,started,now,last_success,next_at,duration_ms,result.get('http_status'))
        cursor=db.execute("""UPDATE source_checks SET status=?,finished_at=?,next_at=?,duration_ms=?,http_status=?,
            last_success=CASE WHEN ? THEN ? ELSE last_success END
            WHERE source_id=? AND started_at=? AND status='running'""",
            (status,now,next_at,duration_ms,result.get('http_status'),status in SUCCESS,now,source_id,started))
        return cursor.rowcount==1


def check_source(db,source_id):
    started=int(time.time())
    state=reserve(db,source_id,started)
    if state!='started':
        return state
    tick=time.monotonic()
    result=run_worker(source_id)
    ended=int(time.time())
    duration=int((time.monotonic()-tick)*1000)
    if ended<started:
        # Never claim success with a reversed wall clock. Keep the lease's
        # original time as a conservative lower bound for cooldowns, including
        # any server-requested delay. Direct finish() remains strictly validated.
        delay=max(result.get('retry_after',0),BLOCK_COOLDOWN if result.get('status')=='http_blocked' else 0)
        result={'status':'internal_error','retry_after':delay}
        ended=started
    return 'finished' if finish(db,source_id,started,result,ended,duration) else 'superseded'


def sample_summary(html):
    # Offline diagnostic only; no source attribution, persistence or verified price.
    data=extract_v2(html)
    rows=data['candidates']
    return {'count':len(rows),'eur':sum(r.get('currency')=='EUR' for r in rows),
            'shipping':sum(r.get('shipping_cents') is not None for r in rows),
            'identity':sum(bool(r.get('gtin') or r.get('mpn')) for r in rows),
            'issues':len(data['issues'])}


if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1]!='--worker' or sys.argv[2] not in SOURCES:
        raise SystemExit(2)
    try:
        print(json.dumps(probe(sys.argv[2])))
    except Exception:
        print(json.dumps({'status':'internal_error'}))
