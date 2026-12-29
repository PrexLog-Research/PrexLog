"""No parsing or value-specific cleaning. Inputs are assembled as bytes on the research host."""
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import hashlib,json,sys,re,os
from secondary_assets import specs,get,S

def materialize(z, paths, role, dataset, source, group):
    assert paths and len(paths)==len(set(paths))
    out=Path("inputs")/role/dataset
    out.mkdir(parents=True,exist_ok=False)
    total,lines,joins,empty=0,0,0,0
    dig=hashlib.sha256()
    members=[]
    prev=None
    def append(b,w):
        nonlocal total,lines,prev
        if b:
            w.write(b);dig.update(b);total+=len(b);prev=b[-1];lines+=b.count(b'\n')
    with (out/(dataset+'.log')).open('xb')as w:
        for k in paths:
            size=z.getinfo(k).file_size
            if size and prev is not None and prev!=10:
                append(b'\n',w);joins+=1
            if not size: empty+=1
            start=total
            with z.open(k)as f:
                while b:=f.read(4<<20): append(b,w)
            assert start+size==total
            members.append(dict(name=k,start=start,length=size))
    assert total>0
    meta=dict(dataset=dataset,archive=source,size=total,sources=len(members),group=group,
        sha256=dig.hexdigest(),added_newlines=joins,empty=empty,lines=lines+(prev!=10),members=members)
    (out/'origin.json').write_text(json.dumps(meta,indent=2))
    print(role,dataset,source,'members',len(paths),'size',total,'lines',meta['lines'],'extra joins',joins,'empty',empty,flush=True)

def assemble(nick):
    get(nick)
    _,source=specs[nick]
    with ZipFile(S/source)as z:
        if nick=='trace':
            # Separate instrumented TraceBench HDFS setup, with no v1 benchmark input.
            events=sorted(k for k in z.namelist()if k.startswith("tracebench/")and k.endswith("/event.csv"))
            assert len(events)==364
            for i in range(14):
                materialize(z,events[i::14],'Development','Trace%02d'%i,source,'TraceBench event rank mod 14')
        else:raise KeyError(nick)
if __name__=='__main__':
    for arg in sys.argv[1:]:assemble(arg)
