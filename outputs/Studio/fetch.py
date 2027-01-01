import urllib.request as u, json, concurrent.futures as cf, time, hashlib, shutil,sys
from pathlib import Path
base=Path(__file__).resolve().parents[2]/'work'
models={'image':('stabilityai/stable-diffusion-xl-base-1.0',lambda n:n.startswith(('scheduler/','tokenizer/','tokenizer_2/','text_encoder/','text_encoder_2/','unet/','vae/')) and n.endswith(('.json','.txt','.fp16.safetensors')) or n=='model_index.json'),
'shape':('tencent/Hunyuan3D-2mini',lambda n:n.startswith('hunyuan3d-dit-v2-mini/') and n.endswith(('yaml','fp16.safetensors'))),
'mv':('tencent/Hunyuan3D-2mv',lambda n:n.startswith('hunyuan3d-dit-v2-mv/') and n.endswith(('yaml','fp16.safetensors'))),
'vision':('Qwen/Qwen3-VL-2B-Instruct',lambda n:'/' not in n and n.endswith(('.json','.txt','.safetensors')))}
def segment(url,tmp,lo,hi):
 for retry in range(6):
  try:
   with u.urlopen(u.Request(url,headers={'Range':f'bytes={lo}-{hi}'}),timeout=90) as r,tmp.open('r+b') as out:
    if r.status!=206 or not r.headers['Content-Range'].startswith(f'bytes {lo}-{hi}/'):raise IOError('wrong range')
    out.seek(lo)
    shutil.copyfileobj(r,out,1024*1024)
    if out.tell()!=hi+1:raise IOError('incomplete')
   print(tmp.parent.name,lo,hi,flush=True)
   return
  except Exception as e:
   print(str(e)[:80],flush=True)
   if retry==5:raise
   time.sleep(2+retry)
def get(item):
 url,p,sha,size=item
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists() and p.stat().st_size==size and sha and hashlib.file_digest(p.open('rb'),'sha256').hexdigest()==sha:return
 tmp=p.with_suffix(p.suffix+'.part')
 if sha and size>200000000:
  start=tmp.stat().st_size if tmp.exists() and tmp.stat().st_size<size else 0
  part=p.with_suffix('.chunks')
  if start:shutil.copyfile(tmp,part)
  else:part.touch()
  step=64000000
  with cf.ThreadPoolExecutor(5) as pool:
   for task in [pool.submit(segment,url,part,i,min(i+step,size)-1) for i in range(start,size,step)]:task.result()
  if hashlib.file_digest(part.open('rb'),'sha256').hexdigest()!=sha:raise ValueError(p)
  part.replace(p)
  return
 for i in range(6):
  try:
   print(p.name,flush=True)
   start=tmp.stat().st_size if tmp.exists() else 0
   with u.urlopen(u.Request(url,headers={'Range':f'bytes={start}-'} if start else {}),timeout=100) as response,tmp.open('ab' if response.status==206 else 'wb') as out:
    shutil.copyfileobj(response,out,1024*1024)
   if tmp.stat().st_size!=size or sha and hashlib.file_digest(tmp.open('rb'),'sha256').hexdigest()!=sha:
    tmp.write_bytes(b'')
    raise ValueError('checksum')
   tmp.replace(p)
   return
  except Exception as e:
   print(p.name,str(e)[:100],flush=True)
   if i==5:raise
   time.sleep(3+i)
def manifest(key):
 repo,allow=models[key]
 info=json.load(u.urlopen('https://huggingface.co/api/models/'+repo+'?blobs=true',timeout=40))
 files={}
 for f in info['siblings']:
  n=f['rfilename']
  if allow(n) or n in ('LICENSE','LICENSE.md','NOTICE'):
   if not (base/key/n).resolve().is_relative_to((base/key).resolve()):raise ValueError(n)
   files[n]=[f.get('lfs',{}).get('sha256'),f['size']]
 if not any(n.endswith('.safetensors') for n in files):raise ValueError(repo)
 return dict(repo=repo,revision=info['sha'],files=files)
def inspect_files(key,deep=False):
 data=manifest(key)
 for n,(sha,size) in data['files'].items():
  p=base/key/n
  if not p.exists() or p.stat().st_size!=size:return 'Требуется установка или обновление • '+n
  if sha and deep:
   with p.open('rb') as stream:
    if hashlib.file_digest(stream,'sha256').hexdigest()!=sha:return 'Другая версия или повреждение • '+n
 return ('Размеры и SHA-256 весов совпадают • ' if deep else 'Размеры совпадают • ')+data['revision'][:10]
if __name__=='__main__':
 with cf.ThreadPoolExecutor(5) as pool:
  tasks=[]
  for key in sys.argv[1:] or ['image','shape','vision']:
   data=manifest(key)
   for n,(sha,size) in sorted(data['files'].items(),key=lambda x:-x[1][1]):
    tasks.append(pool.submit(get,('https://huggingface.co/'+data['repo']+'/resolve/'+data['revision']+'/'+n,base/key/n,sha,size)))
  for t in tasks:t.result()
