"""Controlled same-database comparison against a checked-out reference module.

Only synthetic temporary data. Reference must be trusted Python source.
"""
import argparse
import importlib.util
import json
import statistics
import tempfile
import time
from contextlib import closing
from pathlib import Path

from benchmark_web import seed
from web_schema import open_web_db
from wish_lifecycle import list_wishes

CASES={
    'id':{},'title':{'sort':'title','direction':'asc'},
    'price':{'sort':'price','direction':'asc'},
    'price_desc':{'sort':'price','direction':'desc','offset':50},
    'grouped':{'group_by':'category'},
    'grouped_price':{'group_by':'category','sort':'price','direction':'asc','offset':50},
    'archived':{'archived':True},'search':{'search':'0001'},
}


def sample(db,fn,kwargs,repeat):
    fn(db,**kwargs)
    times=[]
    for _ in range(repeat):
        start=time.perf_counter()
        rows=fn(db,**kwargs)
        times.append((time.perf_counter()-start)*1000)
    ticks=[]
    statements=[]
    db.set_progress_handler(lambda:(ticks.append(1),0)[1],1000)
    db.set_trace_callback(statements.append)
    try:
        fn(db,**kwargs)
    finally:
        db.set_trace_callback(None)
        db.set_progress_handler(None,0)
    queries=[sql for sql in statements if sql.lstrip().upper().startswith(('WITH ','SELECT W.*'))]
    if len(queries)!=1:
        raise RuntimeError('unexpected list query count')
    plan=[r[3] for r in db.execute('EXPLAIN QUERY PLAN '+queries[0])]
    return [dict(r) for r in rows],{'median_ms':round(statistics.median(times),3),
                                     'vm_steps_approx':len(ticks)*1000,'query_plan':plan}


def compare(size,reference,repeat=3):
    with tempfile.TemporaryDirectory(prefix='bpv-list-bench-') as tmp:
        path=Path(tmp)/'synthetic.sqlite'
        now=int(time.time())
        seed(path,size,now)
        with closing(open_web_db(path)) as db:
            db.execute('PRAGMA query_only=ON')
            results={}
            for name,options in CASES.items():
                kwargs=dict(organization=True,reminders=True,now=now)|options
                old,baseline=sample(db,reference,kwargs,repeat)
                new,current=sample(db,list_wishes,kwargs,repeat)
                if old!=new:
                    raise RuntimeError(f'result parity failed: {name}')
                results[name]={'reference':baseline,'current':current,'rows':len(new),'equal':True}
            return {'size':size,'repeat':repeat,'cases':results}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--sizes',type=int,nargs='+',default=[100,1000,5000,10000],choices=[100,1000,5000,10000])
    parser.add_argument('--repeat',type=int,default=5,choices=range(1,11))
    args=parser.parse_args()
    spec=importlib.util.spec_from_file_location('reference_lifecycle',args.reference)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for size in args.sizes:
        print(json.dumps(compare(size,module.list_wishes,args.repeat),sort_keys=True),flush=True)


if __name__=='__main__':
    main()
