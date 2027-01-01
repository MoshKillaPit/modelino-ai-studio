"""Optional fal adapter. No network activity on import or for local jobs."""
import base64,ctypes,io,json,sqlite3,hashlib,time,uuid
from ctypes import wintypes as wt
from pathlib import Path
from urllib.parse import urlparse
from PIL import Image,ImageOps
from catalog import read,save
base=Path(__file__).resolve().parents[2]/'work'
keyfile=base/'provider.dpapi'
dbfile=base/'spending.sqlite'
class Blob(ctypes.Structure):
 _fields_=[('size',wt.DWORD),('data',ctypes.c_void_p)]
def protect(data,encrypt):
 buf=ctypes.create_string_buffer(data)
 b=Blob(len(data),ctypes.cast(buf,ctypes.c_void_p))
 out=Blob()
 api=ctypes.windll.crypt32
 fn=api.CryptProtectData if encrypt else api.CryptUnprotectData
 if not fn(ctypes.byref(b),None,None,None,None,1,ctypes.byref(out)):raise ctypes.WinError()
 try:return ctypes.string_at(out.data,out.size)
 finally:ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out.data))
def setkey(key):
 if not key.strip():raise ValueError('Не задан ключ fal.')
 keyfile.write_bytes(protect(key.strip().encode(),True))
def ledger():
 db=sqlite3.connect(dbfile,timeout=10)
 db.execute('create table if not exists permits(id text primary key,amount integer,used integer,rate real,enabled integer)')
 db.execute('create table if not exists receipts(id text primary key,batch text,cost integer,stamp real)')
 return db
def authorize(limit,rate):
 if not keyfile.exists() or limit<=0 or rate<=0:raise ValueError('Необходимы ключ, лимит и расчётный курс.')
 ident=uuid.uuid4().hex
 with ledger() as db:db.execute('insert into permits values (?,?,0,?,1)',(ident,int(limit*100),float(rate)))
 return ident
def revoke():
 with ledger() as db:db.execute('update permits set enabled=0')
def spending():
 if not dbfile.exists():return 0
 with ledger() as db:return db.execute('select coalesce(sum(used),0) from permits').fetchone()[0]/100
def reserve(batch,receipt,dollars):
 import math
 with ledger() as db:
  db.execute('begin immediate')
  row=db.execute('select rate from permits where id=? and enabled=1',(batch,)).fetchone()
  if not row:raise ValueError('Облачная обработка не разрешена для этой коллекции.')
  cost=math.ceil(100*dollars*row[0])
  if not db.execute('update permits set used=used+? where id=? and used+?<=amount',(cost,batch,cost)).rowcount:raise ValueError('Исчерпан расчётный бюджет. Задание остановлено до нового разрешения.')
  try:db.execute('insert into receipts values(?,?,?,?)',(receipt,batch,cost,time.time()))
  except sqlite3.IntegrityError:raise RuntimeError('Запрос уже учитывался. Проверьте историю fal перед новым заданием.') from None
 return cost
def routes(mode,level,allowed,local_ok=True):
 if mode=='local':return []
 if mode=='auto':
  if not allowed:return []
  if not local_ok:return ['idea','image','choose','shape','critic']
  return ['shape'] if level==3 else []
 if not allowed:raise ValueError('Внешние сервисы отключены.')
 if mode=='hybrid':return ['shape']
 if mode=='cloud':return ['idea','image','choose','shape','critic']
 raise ValueError(mode)
def data_image(p):
 im=ImageOps.exif_transpose(Image.open(p)).convert('RGBA')
 im.thumbnail((1280,1280))
 buf=io.BytesIO()
 im.save(buf,'PNG')
 return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
def fetch(url,cap):
 import requests
 host=urlparse(url)
 if host.scheme!='https' or not (host.hostname=='fal.media' or (host.hostname or '').endswith('.fal.media')):raise RuntimeError('Адрес результата вне разрешённого домена fal.media')
 with requests.get(url,timeout=(15,180),allow_redirects=False,stream=True) as r:
  if r.status_code!=200:raise RuntimeError('Не удалось получить результат fal.')
  buf=io.BytesIO()
  for block in r.iter_content(262144):
   if buf.tell()+len(block)>cap:raise ValueError('Превышен допустимый размер файла.')
   buf.write(block)
  buf.seek(0)
  return buf
def execute(op,d,c):
 import requests
 src=d/'source'
 src.mkdir(exist_ok=True,parents=True)
 if op not in c.get('remote',[]) or not c.get('permit') or not keyfile.exists():raise PermissionError('Внешние сервисы выключены')
 def call(endpoint,payload,tag,price):
  stamp=hashlib.sha256((str(d.resolve())+tag+c['permit']+str(c['seed'])).encode()).hexdigest()
  cached=src/('receipt-'+tag+'.json')
  if cached.exists():
   receipt=read(cached)
   if receipt['id']==stamp:return receipt['result']
  secret=protect(keyfile.read_bytes(),False).decode()
  cost=reserve(c['permit'],stamp,price)
  try:
   r=requests.post('https://fal.run/fal-ai/'+endpoint,json=payload,headers={'Authorization':'Key '+secret},allow_redirects=False,timeout=(15,1200))
   if r.status_code!=200:raise RuntimeError('HTTP '+str(r.status_code))
   data=r.json()
  except Exception:raise RuntimeError('Нет подтверждения от fal. Не повторяйте запрос без проверки истории списаний.') from None
  save(cached,dict(id=stamp,reserved_kopecks=cost,result=data))
  return data
 def vl(prompt,images):
  raw=call('any-llm/vision',dict(prompt=prompt+' Only valid JSON.',image_urls=[data_image(x) for x in images],temperature=.1,max_tokens=650),op,.01)['output']
  return json.JSONDecoder().raw_decode(raw[raw.index('{'):])[0]
 if op=='image':
  for i in range(c['concepts']):
   f=src/f'c{i}.png'
   if f.exists():continue
   v=call('flux/schnell',dict(prompt=c['prompt']+', entire isolated sculpture on white, no text, 3/4 view',image_size='square_hd',output_format='png',seed=c['seed']+i,num_images=1),f'image{i}',.006)
   if any(v.get('has_nsfw_concepts') or []):raise ValueError('Генерация остановлена фильтром поставщика.')
   Image.open(fetch(v['images'][0]['url'],32000000)).save(f)
 elif op=='shape':
  import trimesh as tm,numpy as np
  v=call('hunyuan3d/v2',dict(input_image_url=data_image(d/'concept.png'),seed=c['seed'],num_inference_steps=[20,32,50,50][c['level']],octree_resolution=[224,320,384,512][c['level']],textured_mesh=False),'shape',.16)
  mesh=tm.load(fetch(v['model_mesh']['url'],300000000),file_type='glb',force='mesh',skip_materials=True,allow_remote=False)
  mesh.apply_transform(tm.transformations.rotation_matrix(np.pi/2,[1,0,0]))
  mesh.export(src/'raw.ply')
 elif op=='idea':
  v=vl('Original printable sculpture, fields name_ru, name_en, description (Russian), tags, price_rub, prompt (English, 45 words). '+c['theme']+' '+c.get('extra','')+' '+c.get('style','')+' Avoid '+c.get('negative','')+' variant '+str(c['seed']),[])
  if not v.get('prompt'):raise ValueError('Нет промпта.')
  save(src/'idea.json',v)
 elif op=='choose':
  paths=c.get('refs') or [src/f'c{i}.png' for i in range(c['concepts'])]
  v=vl('Choose intact single subject for 3D. Return index starting at 1 and reason. '+c['theme'],paths)
  if not 1<=int(v['index'])<=len(paths):raise ValueError('Выбор вне диапазона.')
  save(src/'selection.json',v)
  Image.open(paths[int(v['index'])-1]).save(d/'concept.png')
 elif op=='critic':
  fields='concept beauty originality detail silhouette proportions rear defect_free market clay'.split()
  images=[d/n for n in ('concept.png','cover.jpg','side.jpg','back.jpg','clay.jpg') if (d/n).exists()]
  v=vl('Evaluate concept and renders. Give ratings (array of ten integer scores 0-100 for '+', '.join(fields)+') and issues in Russian. '+c['theme'],images)
  scores=v['ratings']
  if len(scores)!=10 or any(type(x)!=int or not 0<=x<=100 for x in scores):raise ValueError('Неверные оценки fal.')
  v.update(dict(zip(fields,scores)),score=round(sum(scores)/10,1))
  save(src/'review.json',v)
 else:raise ValueError('Неизвестный этап.')
if __name__=='__main__':
 import sys
 d=Path(sys.argv[2])
 execute(sys.argv[1],d,read(d/'job.json'))
