import io,html,json,csv,zipfile,uuid,os,re
from pathlib import Path
from PIL import Image,ImageOps
def read(p):return json.loads(Path(p).read_text('utf8'))
def save(p,data):
 tmp=p.with_suffix(p.suffix+'.tmp')
 tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
 tmp.replace(p)
def metadata(d,c):
 src=d/'source'
 checks=read(src/'checks.json')
 review=read(src/'review.json') if (src/'review.json').exists() else None
 v=read(src/'idea.json') if (src/'idea.json').exists() else {}
 issues=[]
 if not checks['solid'] or checks['bodies']!=1 or checks['significant_detached']:issues.append('Геометрия')
 if checks['duplicate']:issues.append('Похожая сетка')
 if (src/'similarity.json').exists():
  checks['visual']=read(src/'similarity.json')
  if checks['visual']['duplicate']:issues.append('Похожая модель')
 if (src/'mask-check.json').exists():
  checks['mask']=read(src/'mask-check.json')
  if checks['mask']['risk']:issues.append('Граница маски')
 if (src/'intersections.json').exists():checks['intersections']=read(src/'intersections.json')
 if c.get('inspect') and not checks.get('intersections',{}).get('passed'):issues.append('Самопересечения')
 if any(a>b+.001 for a,b in zip(checks['mm'],c['limits'])):issues.append('Выход за габариты')
 if not checks['stable_estimate']:issues.append('Опора')
 if checks['thin_samples'] or checks.get('wall_audit',{}).get('opposed_thin'):issues.append('Тонкие детали')
 if not review or review['score']<c['threshold']:issues.append('Художественная проверка')
 if c.get('slot') and not checks.get('fit',{}).get('passed'):issues.append('Проверить посадку')
 if c.get('hole') and not checks.get('hole',{}).get('passed'):issues.append('Проверить отверстие')
 if (src/'slice.json').exists():checks['slice']=read(src/'slice.json')
 if c.get('slice') and not checks.get('slice',{}).get('passed'):issues.append('Пробная нарезка')
 if checks.get('slice',{}).get('warnings'):issues.append('Замечания слайсера')
 info=dict(id=uuid.uuid4().hex,name_ru=v.get('name_ru',c['theme']),name_en=v.get('name_en'),description=v.get('description',''),tags=v.get('tags',[]),category=c['category'],theme=c['theme'],price_rub=v.get('price_rub'),prompt=c.get('prompt'),seed=c['seed'],printer=c['printer'],material=c['material'],engine='Импорт' if c.get('mesh') else 'Hunyuan3D 2 Mini FP16',image='Референс' if c.get('refs') else ('SDXL 1.0' if not c.get('mesh') else None),reviewer='Qwen3-VL 2B' if review else None,license='Проверить права на цифровую продажу и исходники. Tencent Hunyuan 3D 2.0 Community License для AI-геометрии, OpenRAIL++ для SDXL.',technical=checks,art=review,issues=issues,bytes={f.name:f.stat().st_size for f in d.iterdir() if f.suffix in ('.glb','.stl','.3mf','.jpg')})
 if not isinstance(info['price_rub'],(int,float)) or info['price_rub']<=0:
  info['price_rub']=c.get('draft_price',490)
  info['price_basis']='Стартовая рекомендация студии за цифровой файл. Требует проверки продавцом.'
 else:info['price_basis']='Оценка из карточки идеи. Рыночные данные не проверялись.'
 if c.get('mv'):info['engine']='Hunyuan3D 2mv FP16'
 remote=c.get('remote',[])
 if 'shape' in remote and not c.get('mesh'):info['engine']='fal • Hunyuan3D v2'
 if 'image' in remote and not c.get('refs') and not c.get('mesh'):info['image']='fal • FLUX Schnell'
 if 'critic' in remote and review:info['reviewer']='fal • any-llm/vision'
 if remote:info['license']='Проверить условия fal, лицензии выбранных моделей и права на входные материалы.'
 if c.get('revision_of'):info['revision_of']=c['revision_of']
 if (src/'winner.json').exists():
  info['reconstructions']=read(src/'winner.json')
  info['seed']=info['reconstructions']['seed']
  info['engine']=info['reconstructions'].get('engine',info['engine'])
 if c.get('cable'):info['cable_opening_mm']=c['cable']
 if c.get('slot'):info['requested_slot_mm']=c['slot']
 if (src/'selection.json').exists():
  choice=read(src/'selection.json')
  info['concept_number']=choice.get('index')
  if not c.get('refs'):info['concept_seed']=c.get('concept_seed',c['seed']+int(choice.get('index',1))-1)
 save(d/'metadata.json',info)
 return issues
def items(root):
 files=list(root.glob('[0-9]*/metadata.json'))+list(root.glob('Требует доработки/[0-9]*/metadata.json'))
 return [(f.parent,read(f)) for f in sorted(files)]
def overview(group):
 cols=min(5,len(group));size=240 if len(group)<=100 else 110
 board=Image.new('RGB',(size*cols,size*((len(group)+cols-1)//cols)),'#e7e5ef')
 for i,(p,m) in enumerate(group):
  with Image.open(p/'cover.jpg') as im:board.paste(ImageOps.fit(im,(size,size)),(i%cols*size,i//cols*size))
 buf=io.BytesIO()
 board.save(buf,'JPEG',quality=84)
 return buf.getvalue()
def catalog(root):
 group=items(root)
 if not group:return
 save(root/'catalog.json',[dict(m,folder=p.relative_to(root).as_posix()) for p,m in group])
 with (root/'catalog.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f,delimiter=';')
  w.writerow(['Папка','Название','Треугольники','Оценка','Проверить'])
  for p,m in group:w.writerow([p.name,"'"+str(m['name_ru']),m['technical']['triangles'],(m['art'] or {}).get('score'),', '.join(m['issues'])])
 (root/'overview.jpg').write_bytes(overview(group))
 from gallery import page
 (root/'gallery.html').write_text(page(root,group),'utf8')
 (root/'README.txt').write_text('STL и 3MF в мм. GLB в метрах. Откройте gallery.html. Перед продажей проверьте лицензию, геометрию, права на исходные материалы и пробную печать.','utf8')
def snapshot(root):
 from datetime import datetime
 root=root.resolve()
 if not items(root):raise ValueError('Коллекция пуста')
 dest=root.parent/(root.name+datetime.now().strftime('_Backup_%Y%m%d_%H%M%S_%f.zip'))
 temp=dest.with_suffix('.partial')
 with zipfile.ZipFile(temp,'x',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
  for d,_ in items(root):
   for p in d.rglob('*'):
    if p.is_file() and p.resolve().is_relative_to(root) and p.suffix not in ('.log','.tmp','.gcode') and not p.name.startswith('receipt-'):
     z.write(p,p.relative_to(root).as_posix())
  for name in ['README.txt','catalog.json','catalog.csv','overview.jpg','gallery.html','comparison.jpg']:
   if (root/name).is_file() and (root/name).resolve().is_relative_to(root):z.write(root/name,name)
 with zipfile.ZipFile(temp) as z:
  if z.testzip() is not None:raise ValueError('Ошибка проверки архива')
 temp.rename(dest)
 return dest
def export(root,limit,include=False,selection=None):
 group=[(p,m) for p,m in (items(root) if selection is None else selection) if include or not m['issues']]
 if not group:raise ValueError('Нет прошедших проверку моделей. Проверьте раздел доработки.')
 dest=root/('Export_'+uuid.uuid4().hex[:6])
 dest.mkdir()
 paths=[]
 def build(batch):
  tmp=dest/'building.tmp'
  with zipfile.ZipFile(tmp,'w',8,compresslevel=5) as z:
   rows=[]
   for i,(p,m) in enumerate(batch,1):
    folder=f'{i:03d}'
    meta={k:v for k,v in m.items() if k not in ('prompt','seed')}
    meta['folder']=folder
    raw=json.dumps(meta,ensure_ascii=False,indent=2)
    if re.search(r'(?i)([a-z]:\\\\|@|sk-[\w-]{15,}|bearer |api[_-]?key|password|пароль)',raw):raise ValueError('В метаданных возможны личные данные')
    rows.append(meta)
    z.writestr(folder+'/metadata.json',raw)
    for a,b in [('model.stl','model.stl'),('cover.jpg','cover.jpg'),('front.jpg','preview_1.jpg'),('clay.jpg','preview_2.jpg')]:
     z.writestr(folder+'/'+b,(p/a).read_bytes())
   z.writestr('catalog.json',json.dumps(rows,ensure_ascii=False,indent=2))
   z.writestr('overview.jpg',overview(batch))
  if tmp.stat().st_size>limit*1000000:
   tmp.unlink()
   if len(batch)==1:raise ValueError('Увеличьте лимит для '+batch[0][0].name)
   i=len(batch)//2
   build(batch[:i]);build(batch[i:])
  else:
   out=dest/f'Modelino_Ready_{len(paths)+1:03}.zip'
   tmp.replace(out)
   paths.append(out)
 build(group)
 if len(paths)==1:paths[0].rename(dest/'Modelino_Ready.zip')
 return dest
