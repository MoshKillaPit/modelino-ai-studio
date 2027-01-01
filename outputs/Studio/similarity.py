"""Compare image, visual features, geometry and text. Similar themes alone never reject a mesh."""
from pathlib import Path
import numpy as np,sqlite3
from PIL import Image,ImageOps
from difflib import SequenceMatcher
from catalog import read,save
base=Path(__file__).resolve().parents[2]/'work'
def signature(path):
 gray=ImageOps.grayscale(Image.open(path)).resize((24,24),Image.Resampling.LANCZOS)
 x=np.array(gray,np.float32)
 return ((x-x.mean())/max(1.,np.linalg.norm(x-x.mean()))).ravel()
def similar(a,b):
 if a is None or b is None:return 0.
 return max(float(a@b),float(a@b.reshape(24,24)[:,::-1].ravel()))
def mask_report(image):
 from scipy.ndimage import label
 a=np.asarray(image.getchannel('A').resize((256,256)))>127
 components,count=label(a)
 areas=np.bincount(components.ravel())[1:]
 coverage=float(a.mean())
 edge=int(np.concatenate([a[0],a[-1],a[:,0],a[:,-1]]).sum())
 major=int((areas>max(50,a.sum()*.02)).sum())
 return dict(edge_pixels=edge,area=round(coverage,4),major_parts=major,risk=bool(major!=1 or edge>5 or coverage<.05 or coverage>.93))
def isolate_sheet(image):
 from scipy.ndimage import label,find_objects,binary_dilation
 a=np.asarray(image.convert('RGBA'))
 h,w=a.shape[:2]
 ids,_=label(a[:,:,3]>127)
 candidates=[]
 for i,(y,x) in enumerate(find_objects(ids),1):
  if min(y.start,x.start,h-y.stop,w-x.stop)<3 or y.stop-y.start<h*.5 or x.stop-x.start<w*.14:continue
  mask=ids[y,x]==i
  if mask.sum()<.04*w*h:continue
  rgba=a[y,x].copy()
  rgba[:,:,3][~binary_dilation(mask,iterations=2)]=0
  side=round(max(rgba.shape[:2])*1.14)
  pic=Image.new('RGBA',(side,side),(235,235,235,0))
  pic.paste(Image.fromarray(rgba),((side-rgba.shape[1])//2,(side-rgba.shape[0])//2))
  candidates.append((int(mask.sum()),pic))
 return max(candidates,key=lambda v:v[0])[1] if candidates else None
def compare(d,record=False):
 d=Path(d)
 s=d/'source'
 if not (s/'checks.json').exists() or not (d/'clay.jpg').exists():return {}
 sha=read(s/'checks.json')['sha256']
 prompt=str(read(d/'job.json').get('prompt','')).casefold()[:900]
 concept=signature(d/'concept.png') if (d/'concept.png').exists() else None
 clay=signature(d/'clay.jpg')
 vec=np.load(s/'visual.npy',allow_pickle=False).astype('f') if (s/'visual.npy').exists() else None
 def binary(x):return None if x is None else x.astype('f').tobytes()
 def arr(x):return None if x is None else np.frombuffer(x,'f')
 high=dict(duplicate=False)
 best=-1
 with sqlite3.connect(base/'prints.db',timeout=30) as db:
  db.execute('create table if not exists visual(sha text primary key, prompt text,concept blob,clay blob,embedding blob)')
  for h,old,a,b,v in db.execute('select * from visual where sha<>?',(sha,)):
   concept_score=similar(concept,arr(a))
   render_score=similar(clay,arr(b))
   latent=float(vec@arr(v)) if vec is not None and v and len(vec)==len(arr(v)) else None
   score=render_score+max(concept_score,latent or 0)
   duplicate=render_score>.986 and (concept_score>.98 or (latent or 0)>.995)
   if score>best or duplicate:
    high=dict(nearest=h,concept=round(concept_score,5),clay=round(render_score,5),embedding=latent,prompt=round(SequenceMatcher(None,prompt,old).ratio(),4) if prompt and old else None,duplicate=duplicate)
    best=score
    if duplicate:break
  if record:db.execute('insert or replace into visual values(?,?,?,?,?)',(sha,prompt,binary(concept),binary(clay),binary(vec)))
 if not record:save(s/'similarity.json',high)
 return high
