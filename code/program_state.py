"""Fixed-archive diagnostic. Counts occupied dictionary entries, independent of CPU timing."""
from pathlib import Path
import argparse,os,subprocess
import pandas as pd
def report(exe,base,mode,workers):
    dest=base/'program_state'/mode
    dest.mkdir(parents=True,exist_ok=False)
    source=base/('primary'if mode=='bind'else'ablation')/mode/'run1'
    ref=pd.read_csv(base/'primary_report/metrics.csv').set_index('dataset')
    rows=dest/'frames.csv'
    with rows.open('xb')as out:
        out.write(b'dataset,frame,input,records,channels,used,entries,buckets,first,last,copy,implicit\n')
        out.flush()
        for k in ref.index:
            subprocess.run([exe,source,'inputs/Logs',k,str(workers)],stdout=out,check=True)
            print(mode,k,flush=True)
    d=pd.read_csv(rows)
    assert d.notna().all().all()and len(d)==3797 and d.dataset.nunique()==16
    assert (d['copy']+d['first']+d['last']+d['implicit']==d.entries).all()
    assert (d.used<=d.channels).all()
    for k,x in d.groupby('dataset'):
        assert x.frame.tolist()==list(range(ref.at[k,'chunks']))
        assert x.input.sum()==ref.at[k,'input']
    y=d.drop(columns='frame').groupby('dataset').sum()
    y['peak_entries']=d.groupby('dataset').entries.max()
    y['frames_nonempty']=d.groupby('dataset').entries.agg(lambda v:(v>0).sum())
    y['mode']=mode
    y.to_csv(dest/'summary.csv')
    print(mode,'entries',y.entries.sum(),'peak',y.peak_entries.max())
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('exe',type=Path);a.add_argument('study',type=Path)
    a.add_argument('modes',nargs='+',choices=['bind','rigid','onesided','icm'])
    q=a.parse_args()
    n=len(os.sched_getaffinity(0))
    assert __debug__ and 1<=n<=8
    for mode in q.modes:report(q.exe,q.study,mode,n)
