"""Prepare post-selection LO windows from public generated logs only. No execution of archive members."""
from zipfile import ZipFile
from pathlib import Path
import json,sys,hashlib,os,collections,re
import pandas as pd
from bench.trial import persist,now
from secondary_assets import S
def run():
    src=S/'light-oauth2-logs.zip'
    author=json.loads(Path('catalog/z18937117.json').read_text())
    entry=next(x for x in author['files']if x['key']==src.name)
    assert src.stat().st_size==entry['size']
    with src.open('rb')as f:assert hashlib.file_digest(f,'md5').hexdigest()==entry['checksum'].split(':')[-1]
    groups=collections.defaultdict(list)
    with ZipFile(src)as z:
        for i,item in enumerate(z.infolist()):
            if item.is_dir()or not item.filename.endswith('.log'):continue
            key=Path(item.filename).parts[1]
            assert re.fullmatch(r'oauth2_logs_LO2_run_[0-9]+',key)
            groups[key].append((i,item))
        names=sorted(groups,key=lambda x:int(x.split('_')[-1]))
        assert len(names)==115
        meta=[]
        known=set(pd.read_csv('evidence/ledgers/inputs.csv').sha256)
        for q in range(16):
            j=(len(names)-1)*q//15
            seq=groups[names[j]]
            k=f'LO{q:02}';folder=Path('inputs/Independent')/k
            folder.mkdir(exist_ok=False)
            intervals=[];h=hashlib.sha256();count=0;cap=64*2**20
            with (folder/(k+'.log')).open('xb')as out:
                stop=False
                for index,member in seq:
                    assert member.file_size<2**22 and member.flag_bits&1==0
                    payload=z.read(member)
                    assert len(payload)==member.file_size
                    add=not payload.endswith(b'\n') and index!=seq[-1][0]
                    if add:payload+=b'\n'
                    begin=out.tell();c0=count;pos=0
                    while pos<len(payload):
                        last=payload.find(b'\n',pos)
                        after=last+1 if last!=-1 else len(payload)
                        if count>=16384 or begin+after>cap:
                            stop=True;break
                        count+=1;pos=after
                    if pos:
                        out.write(payload[:pos]);h.update(payload[:pos])
                        intervals.append(dict(index=index,read_bytes=min(pos,member.file_size),added=int(pos>member.file_size),lines=count-c0))
                    if stop:break
                size=out.tell()
            assert count>0 and h.hexdigest()not in known
            known.add(h.hexdigest())
            record=dict(dataset=k,record=18937117,role='post-selection',run_rank=j,available_members=len(seq),sources=len(intervals),
                        size=size,lines=count,sha256=h.hexdigest(),joins=sum(x['added']for x in intervals))
            meta.append(record)
            persist(folder/'origin.json',dict(**record,intervals=intervals))
            print(k,j,len(intervals),count,size,flush=True)
        out=Path('evidence/ledgers/LO_windows.csv');assert not out.exists()
        pd.DataFrame(meta).to_csv(out,index=False)
        print('sealed',len(meta),sum(a['size']for a in meta),sum(a['lines']for a in meta))
if __name__=='__main__':run()
