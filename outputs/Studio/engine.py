import os,sys,time,threading,sqlite3,json,secrets,subprocess as sp,traceback,shutil
from pathlib import Path
from catalog import save,read,catalog,metadata
app=Path(__file__).resolve().parent
base=app.parents[1]/'work'
python=base/'env/Scripts/python.exe'
blender=base/'blender-4.5.3-windows-x64/blender.exe'
dbfile=base/'studio.sqlite'
defaults=dict(level=2,concepts=4,tries=3,threshold=80,size=120,limits=[220,220,250],wall=.8,printer='FDM',material='PLA',category='Скульптура',style='Коллекционная миниатюра',resolution=1024,faces=0,flat=False,critique=True)
def query(sql,*args):
 with sqlite3.connect(dbfile,timeout=30) as db:
  db.row_factory=sqlite3.Row
  return list(map(dict,db.execute(sql,args).fetchall()))
query('create table if not exists jobs(id integer primary key,root text,num integer,cfg text,state text,stage text,priority integer,attempt integer,path text,error text,started real,elapsed real)')
def add(folder,configs):
 root=Path(folder)
 for i in range(1,100000):
  r=root/f'Modelino_Collection_{i:03}'
  try:r.mkdir(parents=True);break
  except FileExistsError:continue
 with sqlite3.connect(dbfile,timeout=30) as db:
  for i,c in enumerate(configs,1):
   config={**defaults,'seed':secrets.randbelow(2**31),**c}
   db.execute("insert into jobs values(null,?,?,?,'Ожидает','В очереди',0,1,'','',0,0)",(str(r),i,json.dumps(config,ensure_ascii=False)))
 return r
def backup():
 dest=base/('backup-'+time.strftime('%a')+'.sqlite')
 with sqlite3.connect(dbfile) as db,sqlite3.connect(dest) as out:db.backup(out)
class Cancel(Exception):pass
class Worker:
 def __init__(self):
  self.pause=False
  self.stopping=False
  self.rest=0
  self.night=False
  self.current=None
  self.proc=None
  query("update jobs set state='Ожидает' where state='Работа'")
  backup()
 def loop(self):
  while not self.stopping:
   jobs=query("select * from jobs where state='Ожидает' order by priority desc,id limit 1")
   if not jobs or self.pause or (self.night and 7<=time.localtime().tm_hour<23):time.sleep(.6);continue
   j=jobs[0]
   self.current=j['id']
   try:
    query("update jobs set state='Работа',started=?,error='' where id=? and state='Ожидает'",time.time(),self.current)
    if query('select state from jobs where id=?',self.current)[0]['state']=='Работа':self.run(j)
   except Cancel:pass
   except Exception as e:
    err=traceback.format_exc()
    with (base/'errors.log').open('a',encoding='utf8') as l:l.write(err)
    query("update jobs set state='Ошибка',error=? where id=? and state='Работа'",str(e)[-1800:],self.current)
   finally:
    query('update jobs set elapsed=?-started where id=?',time.time(),self.current)
    self.current=None
    time.sleep(.2+self.rest)
 def gate(self):
  while True:
   if self.stopping or query('select state from jobs where id=?',self.current)[0]['state']!='Работа':raise Cancel()
   if not self.pause:return
   time.sleep(.5)
 def run(self,j):
  c=json.loads(j['cfg'])
  root=Path(j['root'])
  dest=root/f"{j['num']:03}_Model"
  d=root/'.pending'/str(j['num'])
  if dest.exists() and (dest/'metadata.json').exists():
   catalog(root)
   query("update jobs set state='Готово',path=? where id=?",str(dest),self.current)
   return
  d.mkdir(parents=True,exist_ok=True)
  src=d/'source'
  src.mkdir(exist_ok=True)
  if (d/'job.json').exists():
   disk=read(d/'job.json')
   if disk.get('permit')!=c.get('permit') or disk.get('remote',[])!=c.get('remote',[]):raise ValueError('Параметры внешней обработки изменены.')
   c=disk
  else:
   c['previous']=[m['name_ru'] for m in [read(p) for p in list(root.glob('[0-9]*/metadata.json'))[-20:]]]
   save(d/'job.json',c)
  def phase(label,cmd,marker):
   self.gate()
   if marker.exists():return
   query('update jobs set stage=?,path=? where id=?',label,str(d),self.current)
   log=src/(label+'.log')
   for attempt in range(2):
    started=time.perf_counter()
    with log.open('wb') as stream:
     self.proc=sp.Popen(list(map(str,cmd)),stdout=stream,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW|sp.BELOW_NORMAL_PRIORITY_CLASS,env={**os.environ,'PYTHONUTF8':'1'})
     rc=self.proc.wait()
     self.proc=None
    with (src/'timing.jsonl').open('a',encoding='utf8') as timeline:
     timeline.write(json.dumps(dict(stage=label,seconds=round(time.perf_counter()-started,2),code=rc),ensure_ascii=False)+'\n')
    self.gate()
    if rc==0 and marker.exists():return
    msg=log.read_text('utf8',errors='replace')[-1600:]
    if attempt==0 and 'out of memory' in msg.lower() and not c.get('offload'):
     c['offload']=True
     save(d/'job.json',c)
     for folder in src.glob('version[12]'):
      config=folder/'job.json'
      if config.exists():save(config,dict(read(config),offload=True))
     continue
    raise RuntimeError(label+' • '+str(rc)+' '+msg)
  def ai(key,label,marker):
   external=key in c.get('remote',[])
   phase(label+(' fal' if external else ''),[python,app/('remote.py' if external else 'neural.py'),key,d],marker)
  if c.get('mesh'):
   if not (src/'raw.ply').exists():
    from geometry import load
    load(c['mesh']).export(src/'raw.ply')
  else:
   if not c.get('refs'):
    if not c.get('prompt'):
     ai('idea','Идея',src/'idea.json')
     c['prompt']=read(src/'idea.json')['prompt']
     save(d/'job.json',c)
    ai('image','Концепты',src/f"c{c['concepts']-1}.png")
   files=c.get('refs') or list(src.glob('c[0-9].png'))
   if len(files)>1 and c.get('manual') and not c.get('mv') and not (d/'concept.png').exists():
    save(src/'choices.json',list(map(str,sorted(files))))
    query("update jobs set state='Выбор',stage='Выберите концепт',path=? where id=?",str(d),self.current)
    return
   if len(files)>1 and not c.get('mv'):ai('choose','Выбор',d/'concept.png')
   elif not (d/'concept.png').exists():
    from PIL import Image
    Image.open(files[0]).save(d/'concept.png')
   if c['level']==3 and not c.get('remote'):
    from selection import choose
    choose(d,c,phase,python,app,blender)
   else:ai('shape','Реконструкция',src/'raw.ply')
  phase('Сетка',[python,app/'geometry.py','process',d],d/'preview.html')
  if c.get('inspect'):
   phase('Пересечения',[python,app/'intersections.py',d],src/'intersections.json')
   check=read(src/'checks.json')
   needs=not read(src/'intersections.json')['passed'] or check['wall_audit']['opposed_thin'] or check['thin_samples'] or not check['solid']
   if (needs and c.get('auto_repair') or (src/'repair-plan.json').exists()) and not c.get('slot') and not c.get('hole'):
    c['voxel']=round(max(.08,min(.32,c['wall']*.35,c['size']/400)),3)
    save(d/'job.json',c)
    if not (src/'repair-plan.json').exists():save(src/'repair-plan.json',dict(spacing=c['voxel'],before=check,intersections=read(src/'intersections.json')))
    phase('Восстановление',[blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',app/'resurface.py','--',d/'model.stl',src/'resurfaced.stl',c['voxel']],src/'resurfaced.stl')
    if not (src/'repaired.json').exists():
     phase('Повторная проверка',[python,app/'geometry.py','process',d],src/'repaired.json')
    if not (src/'final-intersections.json').exists():
     phase('Контроль поверхности',[python,app/'intersections.py',d],src/'final-intersections.json')
    report=read(src/'intersections.json')
    if 0<report['affected_faces']<=24 or (src/'local.json').exists():
     phase('Локальное сглаживание',[python,app/'relax.py',d],src/'local.json')
     phase('Проверка сглаживания',[python,app/'geometry.py','process',d],src/'relaxed.json')
     phase('Итоговые пересечения',[python,app/'intersections.py',d],src/'local-intersections.json')
  if c.get('slice'):
   phase('Нарезка',[python,app/'slice_test.py',d],src/'slice.json')
  phase('Cycles',[blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',app/'render.py','--',d,c['resolution'],[3,8,20,48][c['level']]],d/'usage.jpg')
  if c['critique']:ai('critic','Арт-директор',src/'review.json')
  self.gate()
  from similarity import compare
  compare(d)
  issues=metadata(d,c)
  if (src/'winner.json').exists() and c.get('critique'):
   from ultra_report import board_for
   board_for(d)
  retry=bool(issues and not c.get('mesh') and j['attempt']<c['tries'])
  if issues:
   dest=root/'Требует доработки'/f"{j['num']:03}_v{j['attempt']}_{c['seed']}"
   dest.parent.mkdir(exist_ok=True)
  d.rename(dest)
  if retry:
   c.pop('voxel',None)
   c['revision_of']=read(dest/'metadata.json')['technical']['sha256']
   c['seed']=secrets.randbelow(2**31)
   c['extra']=c.get('extra','')+' Исправить: '+str(issues)+' '+str((read(dest/'metadata.json')['art'] or {}).get('issues',''))
   if (dest/'source/idea.json').exists():c.pop('prompt',None)
   if 'Опора' in issues and not c.get('slot'):c['plinth']={'height':4.5,'overlap':2}
   if 'Тонкие детали' in issues:c.update(reinforce=True,inspect=True,auto_repair=True)
   query("update jobs set state='Ожидает',attempt=attempt+1,cfg=?,stage='Повтор',path=? where id=?",json.dumps(c),str(dest),self.current)
  else:
   if not issues:
    from geometry import checkdup,load
    checkdup(dest/'model.stl',load(dest/'model.stl'),True)
    compare(dest,True)
   catalog(root)
   query("update jobs set state=?,stage=?,path=? where id=?",'Доработка' if issues else 'Готово',', '.join(issues) or 'Завершено',str(dest),self.current)
   backup()
 def stop(self):
  self.stopping=True
  if self.proc:self.proc.terminate()
