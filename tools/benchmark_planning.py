"""Compare trusted historical planning modules against current code on one synthetic DB."""
import argparse
import importlib.util
import json
import statistics
import tempfile
import time
from contextlib import closing
from pathlib import Path
from benchmark_web import seed
from backup_db import inspect
from web_schema import open_web_db
import purchase_planning as planning
import personal_budgets as budgets

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def measure(db,fn,kwargs,repeat):
    def call():
        value=fn(db,**kwargs)
        return [dict(row) for row in value] if isinstance(value,list) else value
    call()
    times=[]
    for _ in range(repeat):
        start=time.perf_counter()
        value=call()
        times.append((time.perf_counter()-start)*1000)
    ticks=[]
    statements=[]
    db.set_progress_handler(lambda:(ticks.append(1),0)[1],1000)
    db.set_trace_callback(statements.append)
    try:
        call()
    finally:
        db.set_trace_callback(None)
        db.set_progress_handler(None,0)
    queries=[s for s in statements if s.lstrip().upper().startswith(('SELECT ','WITH '))]
    plans=[[r[3] for r in db.execute('EXPLAIN QUERY PLAN '+s)] for s in queries]
    return value,dict(median_ms=round(statistics.median(times),3),vm_steps_approx=len(ticks)*1000,query_plans=plans)

def compare(size,old_plan,old_budget,repeat):
    with tempfile.TemporaryDirectory(prefix='bpv-plan-bench-') as tmp:
        path=Path(tmp)/'synthetic.sqlite'
        seed(path,size,int(time.time()))
        with closing(open_web_db(path)) as db:
            # Enrich only this fixture: undated, flexible, fulfilled, voided,
            # unknown quantities and real month budgets. HTTP fixture unchanged.
            with db:
                db.execute("UPDATE purchase_plans SET planned_start=NULL WHERE wish_id%7=0")
                db.execute("UPDATE purchase_plans SET planned_end='2027-02-01' WHERE planned_start IS NOT NULL AND wish_id%5=0")
                db.execute("UPDATE purchase_plans SET quantity=NULL WHERE wish_id%11=0")
                db.execute("UPDATE purchase_history SET quantity=4 WHERE wish_id%3=1")
                db.execute("INSERT INTO personal_budgets(kind,scope_key,budget_cents) VALUES ('month','2026-11',1000000),('month','2026-12',1000000),('month','2027-01',1000000)")
            inspect(db)
            db.execute('PRAGMA query_only=ON')
            cases={}
            for name,old,new,kwargs in [
                *[(f'plan_{sort}',old_plan.planned_rows,planning.planned_rows,dict(sort=sort)) for sort in ('date','title','quantity','urgency','estimate','remaining','bought')],
                ('plan_next',old_plan.planned_rows,planning.planned_rows,dict(sort='estimate',direction='desc',offset=50)),
                *[(f'summary_{group}',old_plan.cost_summary,planning.cost_summary,dict(group=group)) for group in ('month','category','project')],
                ('summary_filtered',old_plan.cost_summary,planning.cost_summary,dict(period_start='2026-12-01',period_end='2027-01-31')),
                *[(f'budget_{kind}',old_budget.comparison,budgets.comparison,dict(kind=kind)) for kind in ('month','category','project')],
                ('budget_empty_page',old_budget.comparison,budgets.comparison,dict(kind='month',offset=50)),
            ]:
                before,a=measure(db,old,kwargs,repeat)
                after,b=measure(db,new,kwargs,repeat)
                if before!=after:
                    raise RuntimeError(f'planning parity failed: {name}')
                cases[name]=dict(reference=a,current=b,equal=True)
            return dict(size=size,repeat=repeat,cases=cases)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-planning',type=Path,required=True)
    parser.add_argument('--reference-budgets',type=Path,required=True)
    parser.add_argument('--sizes',type=int,nargs='+',default=[100,1000,5000,10000],choices=[100,1000,5000,10000])
    parser.add_argument('--repeat',type=int,default=5,choices=range(1,11))
    args=parser.parse_args()
    old_plan=load(args.reference_planning,'reference_planning')
    old_budget=load(args.reference_budgets,'reference_budgets')
    for size in args.sizes:
        print(json.dumps(compare(size,old_plan,old_budget,args.repeat),sort_keys=True),flush=True)

if __name__=='__main__':
    main()
