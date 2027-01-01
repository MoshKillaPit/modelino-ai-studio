import os,sys,json
from pathlib import Path
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
root=Path(__file__).resolve().parents[2]/'work'
sys.path.insert(0,str(root/'hy'))
import torch
from PIL import Image,ImageOps
from similarity import mask_report
import numpy as np
torch.set_num_threads(5)
def cut(src):
 im=ImageOps.exif_transpose(Image.open(src)).convert('RGBA')
 if im.getextrema()[3][0]<50:return im
 import onnxruntime as rt
 a=np.asarray(im.convert('RGB').resize((320,320)),np.float32)/255
 a=((a-[.485,.456,.406])/[.229,.224,.225]).transpose(2,0,1)[None].astype('f')
 s=rt.InferenceSession(str(root/'u2netp.onnx'),providers=['CPUExecutionProvider'])
 m=s.run(None,{s.get_inputs()[0].name:a})[0][0,0]
 m=(m-m.min())/max(np.ptp(m),1e-6)
 if not .015<(m>.5).mean()<.95:raise ValueError('Не удалось выделить объект. Нужен PNG с прозрачным фоном.')
 im.putalpha(Image.fromarray((np.clip((m-.12)/.76,0,1)*255).astype('uint8')).resize(im.size,Image.Resampling.LANCZOS).point(lambda v:0 if v<15 else v))
 return im
pipeline=None
def vision(text,images):
 global pipeline
 from transformers import Qwen3VLForConditionalGeneration,AutoProcessor
 if pipeline is None:
  pipeline=(Qwen3VLForConditionalGeneration.from_pretrained(root/'vision',dtype=torch.bfloat16,device_map='cuda'),AutoProcessor.from_pretrained(root/'vision'))
 model,proc=pipeline
 parts=[]
 for file in images:
  im=file if isinstance(file,Image.Image) else Image.open(file).convert('RGB')
  im.thumbnail((512,512))
  parts.append(dict(type='image',image=im))
 parts.append(dict(type='text',text=text+' Return exactly one valid JSON object, no markdown.'))
 data=proc.apply_chat_template([dict(role='user',content=parts)],tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt').to('cuda')
 out=model.generate(**data,max_new_tokens=620,do_sample=False)
 s=proc.decode(out[0,data.input_ids.shape[1]:],skip_special_tokens=True)
 print(s,flush=True)
 return json.JSONDecoder().raw_decode(s[s.index('{'):])[0]
metrics='concept beauty originality detail silhouette proportions rear defect_free market clay'.split()
def direction(seed):
 # Complementary composition and surface cues are hints. Each idea is generated separately.
 import random
 rng=random.Random(seed)
 return ', '.join(rng.choice(options.split('|')) for options in [
  'a curved silhouette|a strong vertical composition|a low sweeping outline|a natural asymmetric pose|a balanced triangular silhouette|a compact spiral gesture|a dynamic diagonal gesture|a poised frontal stance',
  'bold contour ridges|layered carved relief|broad smooth planes with fine edge accents|flowing relief motifs|contrasting rough and polished forms|sculpted overlapping facets|wide ornamental bands',
  'emphasis on the top profile|a distinct rear silhouette|a clearly defined lower edge|a striking side profile|a strong central focal point'])
def fit_prompt(text,suffix,tokenizers):
 def fits(p):
  return all(len(t(p,truncation=False,verbose=False)['input_ids'])<=t.model_max_length for t in tokenizers)
 words=text.split()
 while words and not fits(' '.join(words)+suffix):words.pop()
 while words and words[-1].lower().strip(',.') in ('a','an','the','with','and','on','of','in','its','to'):words.pop()
 if not words:raise ValueError('Недостаточно места для описания объекта')
 return ' '.join(words).rstrip(' ,.;')+suffix
def run(op,d,c):
 global pipeline
 src=d/'source'
 src.mkdir(exist_ok=True,parents=True)
 k=c['level']
 seed=c['seed']
 gen=lambda i=0:torch.Generator(device='cuda').manual_seed(seed+i)
 def save(name,obj):(src/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')
 if op=='idea':
  torch.manual_seed(seed)
  v=vision('Design exactly ONE original 3D printable item in a series. Russian collection brief: '+c['theme']+' '+c.get('extra','')+' Style: '+c.get('style','')+' Avoid '+c.get('negative','')+' Previous designs to avoid: '+str(c.get('previous',[]))+' Design cues where compatible with the brief: '+direction(seed)+' . Write name_ru, name_en, description (2 natural Russian sentences for a shop), tags (Russian array), prompt (English 45 words: subject first, distinctive silhouette, pose, anatomy, relief details and solid base), price_rub (estimated integer).',[])
  if not v.get('prompt'):raise ValueError('Нет промпта')
  if c.get('batch_id')=='dragon-premium-50-v1':
   from dragon_art import apply
   apply(c,v)
  save('idea.json',v)
 elif op=='image':
  from diffusers import StableDiffusionXLPipeline
  if pipeline is None:
   pipeline=StableDiffusionXLPipeline.from_pretrained(str(root/'image'),variant='fp16',use_safetensors=True,torch_dtype=torch.float16,local_files_only=True,add_watermarker=False)
   if c.get('offload'):pipeline.enable_model_cpu_offload()
   else:pipeline.to('cuda')
   pipeline.vae.enable_tiling()
  for i in range(c['concepts']):
   f=src/f'c{i}.png'
   if f.exists():continue
   p='Single isolated sculpture, full object in frame, '+c['prompt']
   import re
   figure=bool(re.search(r'astronaut|cosmonaut|full[- ](?:body|height|length)|standing|humanoid|knight|warrior|космонавт|в полный рост',p+' '+c['theme'],re.I))
   dragon='dragon' in p.lower() or 'дракон' in c['theme'].lower()
   tall=figure and i%4!=3 and not dragon
   wide=dragon and i%4 in (1,3)
   if tall:p='Long shot, head to toe, both feet visible, clear border, '+p
   p=fit_prompt(p,', matte grey resin, three quarter view, white background, studio light, intricate high relief, sharp focus',[pipeline.tokenizer,pipeline.tokenizer_2])
   save(f'prompt-{i}.json',dict(prompt=p,seed=seed+i))
   im=pipeline(p,height=1216 if tall else 832 if wide else 1024,width=832 if tall else 1216 if wide else 1024,negative_prompt='cropped, multiple objects, split screen, turnaround, character sheet, duplicate, group, collage, text, logo, watermark, scenery, flat drawing, cut off, blurry, deformed, extra limbs, '+c.get('negative',''),num_inference_steps=[18,28,38,50][k],guidance_scale=6.5,generator=gen(i)).images[0]
   im.save(f)
 elif op=='choose':
  files=c.get('refs') or [src/f'c{i}.png' for i in range(c['concepts'])]
  reports=[]
  files=list(files)
  for i,f in enumerate(files):
   try:
    pic=cut(f)
    report=mask_report(pic)
    if report['major_parts']>1 and not c.get('refs'):
     from similarity import isolate_sheet
     single=isolate_sheet(pic)
     if single is not None:
      files[i]=src/f'isolated-{i}.png'
      single.save(files[i])
      report=dict(mask_report(single),isolated=True)
    reports.append(report)
   except ValueError:reports.append(dict(risk=True))
  save('mask-candidates.json',reports)
  ids=[i for i,r in enumerate(reports) if not r['risk']] or list(range(len(files)))
  v=vision('Choose the strongest complete isolated object for image-to-3D matching '+c['theme']+'. Avoid clipped head, base, watermarks and text. Return index (integer starting at 1) and reason in Russian.',[files[i] for i in ids]) if len(ids)>1 else {'index':1}
  if not 1<=int(v['index'])<=len(ids):raise ValueError(v)
  v['index']=ids[int(v['index'])-1]+1
  if not 1<=int(v['index'])<=len(files):raise ValueError(v)
  save('selection.json',v)
  Image.open(files[int(v['index'])-1]).save(d/'concept.png')
 elif op=='shape':
  from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
  if pipeline is None:
   folder=root/('mv/hunyuan3d-dit-v2-mv' if c.get('mv') else 'shape/hunyuan3d-dit-v2-mini')
   pipeline=Hunyuan3DDiTFlowMatchingPipeline.from_single_file(str(folder/'model.fp16.safetensors'),str(folder/'config.yaml'),use_safetensors=True)
  im=cut(d/'concept.png')
  im.save(src/'mask.png')
  save('mask-check.json',mask_report(im))
  if c.get('mv'):
   im={'front':im} if c.get('single_view_mv') else {name:cut(p) for name,p in zip(['front','left','back','right'],c['refs'])}
   for name,pic in im.items():pic.save(src/(name+'.png'))
  def collect(module,inputs,out):
   z=out['main'].detach().float().reshape(-1,out['main'].shape[-1]).mean(0)
   np.save(src/'visual.npy',(z/z.norm().clamp_min(1e-8)).cpu().numpy())
  hook=pipeline.conditioner.register_forward_hook(collect)
  try:
   mesh=pipeline(image=im,num_inference_steps=[20,32,50,60][k],generator=gen(),octree_resolution=[224,320,384,512][k],num_chunks=3000 if c.get('offload') else 8000,enable_pbar=False)[0]
  finally:hook.remove()
  mesh.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
  mesh.export(src/'raw.ply')
 elif op in ('critic','audit'):
  files=[d/name for name in ['concept.png','cover.jpg','side.jpg','back.jpg','clay.jpg','details.jpg'] if (d/name).exists()]
  contact=Image.new('RGB',(960,640),'#eeeeee')
  for i,f in enumerate(files):
   contact.paste(ImageOps.contain(Image.open(f).convert('RGB'),(320,320)),(320*(i%3),320*(i//3)))
  contact.save(src/'review-views.jpg',quality=95)
  views=', '.join(f.stem for f in files)
  text=('Review a collectible 3D printable design for a premium catalog. Subject: '+c['theme']+
        '. Images in order: '+views+'. Concept is a reference only if present. All other images show the same mesh. '
        'Evaluate the actual geometry across views. Ignore lighting colors. Penalize fused details, missing parts, incoherent shapes and poor anatomy. '
        'Give ten independent integer scores from 0 to 100 for '+', '.join(metrics)+
        ' in that order. Return ONLY {"ratings":[ten integers],"issues":"one concrete visible weakness in Russian"}.')
  if op=='audit':
   v=vision(text,files)
   v.update(protocol='multi-image-v2',views=views)
  else:
   files=[f for f in files if f.name!='details.jpg']
   contact=Image.new('RGB',(960,640),'#eeeeee')
   for i,f in enumerate(files):
    contact.paste(ImageOps.contain(Image.open(f).convert('RGB'),(320,320)),(320*(i%3),320*(i//3)))
   contact.save(src/'review-input.jpg',quality=95)
   text='Evaluate the printed sculpture design: '+c['theme']+'. '+('Top left is concept. Then cover, side, rear and clay.' if len(files)==5 else 'Cover, side, rear, clay.')+' Penalize broken anatomy, missing parts, fused features. For each of these criteria in order give an integer 0-100: '+', '.join(metrics)+'. Output ONLY {"ratings":[ten integers],"issues":"one short Russian sentence under 15 words"}. No comments or analysis.'
   v=vision(text,[contact])
  ratings=v.get('ratings',v.get('scores'))
  if isinstance(ratings,list) and len(ratings)==10:v.update(dict(zip(metrics,ratings)))
  if isinstance(ratings,dict):v.update(ratings)
  if not all(type(v.get(m))==int and 0<=v[m]<=100 for m in metrics):raise ValueError('Некорректная оценка Qwen')
  v['score']=round(sum(v[m] for m in metrics)/10,1)
  save('review-hd.json' if op=='audit' else 'review.json',v)
 else:raise ValueError(op)
if __name__=='__main__':
 with torch.inference_mode():
  for arg in sys.argv[2:]:
   path=Path(arg)
   print(sys.argv[1],path,flush=True)
   run(sys.argv[1],path,json.loads((path/'job.json').read_text('utf8')))
