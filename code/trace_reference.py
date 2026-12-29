"""Generic reference for the secondary workload case. No retries or performance gate."""
import os,json,sys,csv,subprocess
import pandas as pd
from pathlib import Path
import score_log as ln
from bench.trial import now,persist
assert len(os.sched_getaffinity(0))==4
base=Path('inputs/Development')
keys=['Trace%02d'%i for i in range(14)]
KEY=json.loads((Path(__file__).resolve().parents[1]/'protocols/profile.json').read_text())['key']
control=Path('evidence')/KEY/'traces_source'
control.mkdir(exist_ok=False)
main=set(pd.read_csv('evidence/ledgers/inputs.csv').sha256)
seen=set();ids=set();meta=[]
for k in keys:
    q=json.load(open(base/k/'origin.json'))
    assert len(q['members'])==26
    assert q['sha256']not in main|ids
    ids.add(q['sha256'])
    for m in q['members']:
        ident=m['name'];assert ident not in seen
        seen.add(ident)
    meta.append(dict(dataset=k,sources=26,used_in_development=k in ['Trace00','Trace07'],size=q['size'],sha256=q['sha256'],lines=q['lines']))
assert len(seen)==364
pd.DataFrame(meta).to_csv(control/'scope.csv',index=False)
rows=[]
ln.INPUT=ln.P/'inputs/Development'
for k in keys:
    if k in ['Trace00','Trace07']:continue
    ln.TIMES[k]='0.02'
    try:
        ln.measure(k,'LN','traces')
        row=json.load(open(ln.P/'replay/traces/LN'/k/'measured.json'))
        assert row['token_match'] is True
        rows.append(dict(status='verified',**row))
    except (subprocess.CalledProcessError,AssertionError,RuntimeError)as e:
        rows.append(dict(dataset=k,mode='LN',status=type(e).__name__+' '+str(getattr(e,'returncode','invalid'))))
    persist(control/(k+'.json'),rows[-1])
x=pd.DataFrame(rows);assert len(x)==12
x.to_csv(control/'observations.csv',index=False)
print('finished',x.status.value_counts().to_dict())
