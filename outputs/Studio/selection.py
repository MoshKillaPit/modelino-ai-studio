"""Independent local reconstruction candidates with checkpoints for Ultra."""
from catalog import read,save
from pathlib import Path
import shutil
def choose(d,c,phase,python,app,blender):
 src=d/'source'
 if (src/'winner.json').exists():return
 dirs=[]
 for i in range(2):
  p=src/('version'+str(i+1));s=p/'source'
  s.mkdir(exist_ok=True,parents=True)
  dirs.append(p)
  if not (p/'job.json').exists():
   alternate=i==1 and not c.get('mv') and (app.parents[1]/'work/mv/hunyuan3d-dit-v2-mv/model.fp16.safetensors').exists()
   save(p/'job.json',dict(c,seed=(c['seed']+i*15485863)%(2**31),mv=bool(c.get('mv') or alternate),single_view_mv=alternate))
  if not (p/'concept.png').exists():
   shutil.copyfile(d/'concept.png',p/'concept.png')
 def run(tag,script,op,files,marker):
  todo=[p for p in files if not (p/marker).exists()]
  if todo:phase(tag,[python,app/script,op,*todo],todo[-1]/marker)
 for idx,p in enumerate(dirs,1):
  run('Реконструкция '+str(idx),'neural.py','shape',[p],'source/raw.ply')
 for i,p in enumerate(dirs,1):
  phase('Вариант '+str(i),[python,app/'geometry.py','process',p],p/'preview.html')
  phase('Сравнение '+str(i),[blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',app/'render.py','--',p,1024,10],p/'top.jpg')
 if c.get('critique'):run('Оценка вариантов','neural.py','critic',dirs,'source/review.json')
 def assess(p):
  tech=read(p/'source/checks.json')
  score=read(p/'source/review.json')['score'] if (p/'source/review.json').exists() else None
  flags=[not tech['solid'],tech['bodies']!=1,tech['duplicate'],not tech['stable_estimate'],tech['thin_samples']>0,tech['wall_audit']['opposed_thin']>0,bool(tech.get('significant_detached')),not tech.get('fit',{'passed':True})['passed'],not tech.get('hole',{'passed':True})['passed']]
  config=read(p/'job.json')
  return dict(seed=config['seed'],engine='Hunyuan3D 2mv FP16' if config.get('mv') else 'Hunyuan3D 2 Mini FP16',views=4 if config.get('mv') and not config.get('single_view_mv') else 1,flags=sum(flags),score=score,triangles=tech['triangles'])
 stats=[assess(p) for p in dirs]
 i=min(range(len(stats)),key=lambda i:(stats[i]['flags'],-(stats[i]['score'] or 0)))
 for name in ['raw.ply','visual.npy','mask.png','mask-check.json']:
  f=dirs[i]/'source'/name
  if f.exists():shutil.copyfile(f,src/name)
 save(src/'winner.json',dict(winner=i+1,candidates=stats,seed=stats[i]['seed'],engine=stats[i]['engine']))
