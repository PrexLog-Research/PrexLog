"""Recompute the cut, exact fee sensitivity and emitted macro counts from frozen frames."""
from pathlib import Path
import os,sys,subprocess
import pandas as pd
def run(exe,folder,part):
    dest=folder/'usage'/part
    dest.mkdir(parents=True,exist_ok=False)
    fields='dataset frame input sites right links relationships profitable cross_site columns routed ordinary private bitmap script scalars direct first recent proposed used_dual dual_contacts'.split()
    modes=['free','cheap','fit','sparse','rigid','icm']
    fields+=[k+'_'+feature for k in modes for feature in ['reward','dual','active_clauses']]
    if part=='primary':
        directory=folder/'primary/bind/run1';raw=Path('inputs/Logs')
        ref=pd.read_csv(folder/'primary_report/metrics.csv')
    else:
        directory=folder/'external/proposed/Independent';raw=Path('inputs/Independent')
        ref=pd.read_csv(folder/'external/observations.csv').query('mode=="bind"')
    ref=ref.set_index('dataset').sort_index()
    assert len(ref)==16 and ref.byte_match.eq(True).all()
    n=len(os.sched_getaffinity(0))
    assert 0<n<=8
    output=dest/'frames.csv'
    with output.open('xb')as f:
        f.write((','.join(fields)+'\n').encode());f.flush()
        for k in ref.index:
            subprocess.run([exe,directory,raw,k,str(n)],stdout=f,check=True)
            print(part,k,'verified',flush=True)
    df=pd.read_csv(output)
    assert df.notna().all().all()and set(df.dataset)==set(ref.index)
    for k,g in df.groupby('dataset'):
        assert g.frame.to_list()==list(range(ref.loc[k,'chunks'])) and g.input.sum()==ref.loc[k,'input']
    assert (df.ordinary+df.private+df.bitmap+df.script==df.scalars).all()
    assert (df.used_dual<=df.fit_dual).all()and (df.rigid_dual==0).all()
    for i,j in zip(modes[:4],modes[1:5]):
        for f in ['dual','reward']:assert (df[i+'_'+f]>=df[j+'_'+f]).all()
    for j in modes:assert (df.fit_reward-24*df.fit_dual>=df[j+'_reward']-24*df[j+'_dual']).all()
    totals=df.drop(columns='frame').groupby('dataset').sum()
    totals['switched']=totals.direct+totals['first']+totals.recent
    totals.to_csv(dest/'counts.csv')
    t=totals.sum()
    print(part,'total',len(df),t.to_dict(),flush=True)
if __name__=='__main__':
    for k in ['external','primary']:run(Path(sys.argv[1]),Path(sys.argv[2]),k)
