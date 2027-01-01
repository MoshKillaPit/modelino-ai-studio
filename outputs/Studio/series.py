"""Production series progress, independent artifact checks and verified split delivery."""
import hashlib,zipfile,sys,json,time,sqlite3,html,os,traceback
from pathlib import Path
from collections import Counter
from PIL import Image
from engine import app,base,query
from catalog import items,read,save,export
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def audit(d,m):
 t=m['technical']
 config=read(d/'job.json')
 src=d/'source'
 if config.get('level')!=2 or config.get('remote') or config['threshold']<80:raise ValueError('Профиль')
 if m['issues'] or not all([t['solid'],t['bodies']==1,t['stable_estimate'],t['intersections']['passed'],t['slice']['passed'],t['slice']['layers']>0,not t['slice']['warnings'],not t['duplicate'],not t['visual']['duplicate'],not t['thin_samples'],not t['wall_audit']['opposed_thin']]):raise ValueError('Технический контроль')
 scores=m['art']['ratings']
 if len(scores)!=10 or round(sum(scores)/10,1)!=m['art']['score'] or m['art']['score']<80:raise ValueError('Оценка')
 if digest(d/'model.stl')!=t['sha256'] or (d/'model.stl').stat().st_size!=84+50*t['triangles']:raise ValueError('STL')
 if len({digest(src/f'c{i}.png') for i in range(4)})!=4:raise ValueError('Концепты')
 for name in ['cover','clay','front','side','back','top','details','usage']:
  with Image.open(d/(name+'.jpg')) as im:
   if min(im.size)<1024:raise ValueError('Разрешение')
   im.verify()
 with zipfile.ZipFile(d/'model.3mf') as ar:
  if ar.testzip() is not None:raise ValueError('3MF')
 with (d/'model.glb').open('rb') as f:
  if f.read(4)!=b'glTF':raise ValueError('GLB')
 if (d/'preview.html').stat().st_size<(d/'model.stl').stat().st_size:raise ValueError('Просмотр')
 return [t['sha256'],digest(d/'concept.png'),digest(src/'raw.ply'),digest(d/'clay.jpg'),config['prompt'].strip().casefold(),config['seed']]
def review(root,cache):
 result=[];errors={};seen={}
 for d,m in items(root):
  if m['issues']:continue
  try:
   key=(str(d),m['id'])
   if key not in cache:cache[key]=audit(d,m)
   for i,x in enumerate(cache[key]):
    if (i,x) in seen:raise ValueError('Повтор '+seen[i,x])
   for i,x in enumerate(cache[key]):seen[i,x]=d.name
   result.append((d,m))
  except Exception as e:errors[d.name]=str(e)
 return result,errors
def deliver(root,group):
 if not group:return []
 dest=export(root,200,False,group)
 ids=[];files=[]
 for z in sorted(dest.glob('*.zip')):
  with zipfile.ZipFile(z) as ar:
   rows=json.loads(ar.read('catalog.json'))
   if z.stat().st_size>200000000 or ar.testzip() or len(ar.namelist())!=len(rows)*5+2:raise ValueError(z.name)
   for m in rows:
    with ar.open(m['folder']+'/model.stl') as f:
     if hashlib.file_digest(f,'sha256').hexdigest()!=m['technical']['sha256']:raise ValueError(m['id'])
    ids.append(m['id'])
  files.append(dict(path=z.relative_to(root).as_posix(),count=len(rows),sha256=digest(z)))
 if ids!=[m['id'] for _,m in group]:raise ValueError('Состав архива')
 return files
def snapshot(root,cache):
 jobs=query('select num,state,stage,attempt,path,error from jobs where root=? order by num',str(root))
 if not jobs:raise ValueError(root)
 counts=Counter(j['state'] for j in jobs)
 active=sum(counts[k] for k in ['Ожидает','Работа','Выбор'])
 group,errors=review(root,cache)
 versions=items(root)
 flags=Counter(err for d,m in versions for err in m['issues'])
 report=dict(updated=time.strftime('%Y-%m-%d %H:%M:%S'),requested=len(jobs),active=active,accepted=len(group),states=counts,versions=len(versions),reasons=flags,errors=errors,queue=jobs)
 save(root/'progress.json',report)
 body=['<!doctype html><html lang="ru"><meta charset=utf-8><title>Modelino • Производство</title>'+('<meta http-equiv=refresh content=30>' if active else '')+'<style>body{font:16px Segoe UI;background:#14141e;color:#eeefff;margin:4%}a,b{color:#ab96ff}td,th{padding:10px;border-bottom:1px solid #343443;text-align:left}img{border-radius:8px;vertical-align:middle}table{width:100%}small{color:#aaaac5}</style><h1>Modelino　/　Премиум</h1>',f"<p>Принято <b>{len(group)} из {len(jobs)}</b>　·　На доработке {counts['Доработка']}　·　Ошибок {counts['Ошибка']}　·　Создано версий {len(versions)}</p><small>{report['updated']}　·　Обновление каждые 30 секунд во время работы</small>"]
 if versions and (root/'gallery.html').exists():body.append('<p><a href="gallery.html">Все версии и просмотр STL</a></p>')
 body.append('<table><tr><th>№</th><th>Сюжет</th><th>Попытка</th><th>Состояние</th><th>Этап</th><th>Оценка</th></tr>')
 titles=read(root/'briefs.json')
 for j in jobs:
  n=j['num'];folder=Path(j['path']);score='';pic=''
  if j['path'] and folder.is_relative_to(root) and (folder/'metadata.json').exists():
   score=str((read(folder/'metadata.json').get('art') or {}).get('score','—'))
   ref=html.escape(folder.relative_to(root).as_posix())
   pic=f'<a href="{ref}/preview.html"><img width=72 src="{ref}/clay.jpg"></a> '
  body.append(f"<tr><td>{n}</td><td>{pic}{html.escape(titles[n-1])}</td><td>{j['attempt']}</td><td>{html.escape(j['state'])}</td><td>{html.escape(j['stage'])}</td><td>{score}</td></tr>")
 tmp=root/'progress.tmp'
 tmp.write_text(''.join(body)+'</table></html>','utf8')
 tmp.replace(root/'progress.html')
 return report,group
def monitor(root):
 cache={};last=None
 while True:
  try:
   rep,group=snapshot(root,cache)
   key=[(j['state'],j['stage'],j['attempt']) for j in rep['queue']]
   if key!=last:
    print(rep['updated'],rep['states'],rep['accepted'],rep['errors'],flush=True)
    last=key
   if not rep['active']:
    group,errors=review(root,{})
    manifest=root/'delivery.json'
    ids=[m['id'] for _,m in group]
    if not manifest.exists() or read(manifest)['ids']!=ids:save(manifest,dict(ids=ids,files=deliver(root,group),errors=errors))
    return
  except (PermissionError,FileNotFoundError,sqlite3.OperationalError,json.JSONDecodeError):
   traceback.print_exc()
  time.sleep(20)
if __name__=='__main__':monitor(Path(sys.argv[1]).resolve())
