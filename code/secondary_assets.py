"""Verified public records for the secondary evaluations. No extraction or execution at receipt."""
from pathlib import Path
import hashlib,json,requests,sys,time
S=Path("inputs/comparison-sources");S.mkdir(exist_ok=True)
specs={"lo":(18937117,"light-oauth2-logs.zip"),"trace":(8196385,"HDFS_v3_TraceBench.zip")}
def get(nick):
 rid,k=specs[nick]
 meta=Path('catalog')/('loghub-record.json' if rid==8196385 else 'z%d.json'%rid)
 d=json.loads(meta.read_text())
 f=next(x for x in d["files"] if x["key"]==k)
 assert d['metadata']['license']['id']=='cc-by-4.0'
 dest=S/k
 stage=dest.with_suffix(dest.suffix+'.partial')
 if not dest.exists():
  for i in range(4):
   start=stage.stat().st_size if stage.exists()else 0
   if start==f["size"]:break
   url='https://zenodo.org/records/%d/files/%s?download=1'%(rid,k)
   if i%2:url=f["links"]["self"]
   head={'Accept-Encoding':'identity'}
   if start:head['Range']=f'bytes={start}-'
   try:
    with requests.get(url,timeout=(12,90),stream=True,headers=head)as r:
     if r.status_code==429:
      time.sleep(max(30,int(r.headers.get('Retry-After','60'))));continue
     r.raise_for_status()
     if r.status_code==206:assert r.headers['Content-Range'].startswith(f'bytes {start}-')
     else:assert r.status_code==200 and start==0
     print(nick,r.status_code,start,f['size'],flush=True)
     with stage.open('ab')as w:
      for b in r.iter_content(1<<20):
       assert len(b)+w.tell()<=f["size"]
       w.write(b)
   except Exception as e:
    print('failed',repr(e)[:165]);time.sleep(7*(i+1))
 v=dest if dest.exists()else stage
 assert v.stat().st_size==f['size']
 with v.open('rb')as stream:assert hashlib.file_digest(stream,'md5').hexdigest()==f['checksum'].split(':')[1]
 if v==stage:stage.replace(dest)
 print('verified',nick,k,dest.stat().st_size,flush=True)
if __name__=='__main__':
 for q in sys.argv[1:]:get(q)
