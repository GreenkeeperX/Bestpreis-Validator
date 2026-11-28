"""Reproducible offline HTTP baseline. Only freshly created synthetic databases."""
import argparse
import http.client
import json
import platform
import resource
import sqlite3
import statistics
import sys
import tempfile
import threading
import time
import tracemalloc
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import web_get
from backup_db import inspect
from web_preview import make_server, open_web_db

SIZES=(100,1000,5000,10000)
ROUTES=(
    ('list','/'),('price_sort','/?sort=price&dir=asc'),
    ('grouped','/?group=category'),('archive','/?archived=1'),
    ('detail_dense','/wish?id=1'),('detail_next','/wish?id=1&variant_offset=10&prices=1'),
    ('variant_offers','/variant-offers?wish_id=1&variant_id=1'),('price_history','/price-history?wish_id=1&offer_id=1'),
    ('planning','/planning'),('summary','/planning-summary'),
    ('budgets','/budgets?kind=category'),('purchases','/purchase-history'),
    ('targets','/now'),('settings','/settings'),
)


def seed(path,size,now):
    if type(size) is not int or not 1<=size<=10000:
        raise ValueError('invalid benchmark size')
    with closing(open_web_db(path)) as db:
        with db:
            db.executemany("INSERT INTO wishes(id,title,intent,research,archived,target_cents) VALUES (?,?,'want','idea',?,?)",
                           ((i,f'Synthetic wish {i:05d}',int(i%10==0),12000 if i%3 else None) for i in range(1,size+1)))
            db.executemany("INSERT INTO organization_labels(id,kind,name,name_key) VALUES (?,'category',?,?)",
                           ((i,f'Category {i:02d}',f'category {i:02d}') for i in range(1,11)))
            db.executemany("INSERT INTO wish_labels(wish_id,label_id,kind) VALUES (?,?,'category')",
                           ((i,1+i%10) for i in range(1,size+1)))
            db.executemany("INSERT INTO imported_links(url,wish_id,source,imported_at) VALUES (?,?,'Synthetic','2026-01-01 00:00:00')",
                           ((f'https://shop.example/{i}/{j}',i) for i in range(1,size+1) for j in range(2)))
            db.execute('INSERT INTO source_evidence SELECT wish_id,url,source,imported_at FROM imported_links')
            db.executemany("INSERT INTO purchase_plans(wish_id,planned_start,quantity,urgency,unit_estimate_cents) VALUES (?,'2026-12-01',3,2,?)",
                           ((i,None if i%9==0 else 10000) for i in range(1,size+1,3)))
            db.executemany("INSERT INTO purchase_history(wish_id,purchased_on,quantity,paid_cents,merchant_text,cashback_cents,planned_unit_cents) VALUES (?,'2026-11-01',1,10000,'Synthetic shop',100,10000)",
                           ((i,) for i in range(1,size+1,5)))
            db.executemany("INSERT INTO personal_budgets(kind,scope_key,budget_cents) VALUES ('category',?,1000000)",
                           ((str(i),) for i in range(1,11)))
            db.executemany('INSERT INTO merchants(id,name) VALUES (?,?)',((j,f'Shop {j}') for j in range(1,4)))
            # Dense wish #1: 24 alternatives, 3 offers each, 35 observations
            # each; other odd wishes: one alternative, 2 offers, 5 observations.
            owners=[1]*24+list(range(3,size+1,2))
            offer_id=0
            for vid,wid in enumerate(owners,1):
                db.execute("INSERT INTO products(id,manufacturer,model) VALUES (?,'Synthetic',?)",(vid,f'Model {vid}'))
                db.execute("INSERT INTO variants(id,product_id,description) VALUES (?,?,'Standard')",(vid,vid))
                db.execute('INSERT INTO alternatives VALUES (?,?)',(wid,vid))
                for merchant in range(1,4 if wid==1 else 3):
                    offer_id+=1
                    db.execute("INSERT INTO manual_offers(id,variant_id,merchant_id,url,condition) VALUES (?,?,?,?,'new')",
                               (offer_id,vid,merchant,f'https://offer.example/{offer_id}'))
                    db.executemany("INSERT INTO price_observations(offer_id,observed_at,price_cents,shipping_cents,availability,conditional) VALUES (?,?,?,?, 'in_stock',0)",
                                   ((offer_id,now-60-j*3600,9000+j*100+merchant,500) for j in range(35 if wid==1 else 5)))
        inspect(db)
        return {table:db.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in
                ('wishes','alternatives','manual_offers','price_observations','source_evidence','purchase_plans','purchase_history')}


def request(server,route):
    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=60)
    try:
        conn.request('GET',route)
        response=conn.getresponse()
        content=response.read()
        if response.status!=200:
            raise RuntimeError(f'benchmark route {route} returned {response.status}')
        return len(content)
    finally:
        conn.close()


def measure(server,route,repeat):
    request(server,route)  # warmup, not included
    elapsed=[]
    sizes=[]
    for _ in range(repeat):
        start=time.perf_counter()
        sizes.append(request(server,route))
        elapsed.append((time.perf_counter()-start)*1000)
    if len(set(sizes))!=1:
        raise RuntimeError('unexpected response size variation')
    counts=[]
    original=web_get.open_web_db
    def opened(path):
        db=original(path)
        db.set_trace_callback(lambda _:counts.append(1))
        return db
    # Separate instrumentation: SQL statements after open, not startup/schema.
    with patch.object(web_get,'open_web_db',opened):
        request(server,route)
    # Separate memory sample; process-wide Python traced allocations, not RSS.
    tracemalloc.start()
    try:
        request(server,route)
        _,peak=tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {'median_ms':round(statistics.median(elapsed),3),'min_ms':round(min(elapsed),3),
            'max_ms':round(max(elapsed),3),'response_bytes':sizes[0],
            'route_sql_statements':len(counts),'python_peak_bytes':peak}


def benchmark(size,repeat=3,routes=ROUTES):
    if type(repeat) is not int or not 1<=repeat<=10:
        raise ValueError('invalid repeat')
    with tempfile.TemporaryDirectory(prefix='bpv-benchmark-') as tmp:
        path=Path(tmp)/'synthetic.sqlite'
        now=int(time.time())
        counts=seed(path,size,now)
        db_bytes=path.stat().st_size
        with make_server(path) as server:
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            try:
                results={name:measure(server,route,repeat) for name,route in routes}
            finally:
                server.shutdown()
                worker.join()
        return {'size':size,'seed_time_unix':now,'counts':counts,'db_bytes':db_bytes,
                'repeat':repeat,'routes':results,
                'process_max_rss_kib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if sys.platform.startswith('linux') else None}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes',type=int,nargs='+',default=list(SIZES),choices=SIZES)
    parser.add_argument('--repeat',type=int,default=3,choices=range(1,11))
    args=parser.parse_args()
    print(json.dumps({'benchmark_version':1,'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,
                      'platform':platform.system(),'machine':platform.machine(),'processor':platform.processor()},sort_keys=True),flush=True)
    for size in args.sizes:
        print(json.dumps(benchmark(size,args.repeat),sort_keys=True),flush=True)


if __name__=='__main__':
    main()
