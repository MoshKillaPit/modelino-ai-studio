"""Audit an actual completed Ultra job, including selection and final exported geometry."""
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFont
from catalog import read,save
import hashlib,zipfile
def audit(d):
 s=d/'source'
 c=read(d/'job.json')
 m=read(d/'metadata.json')
 w=read(s/'winner.json')
 assert c['level']==3 and c['concepts']==8
 images=[s/f'c{i}.png' for i in range(8)]
 def sha(p):
  with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
 assert len(set(map(sha,images)))==8
 def validate(folder):
  tech=read(folder/'source/checks.json')
  review=read(folder/'source/review.json')
  assert sha(folder/'model.stl')==tech['sha256']
  assert round(sum(review['ratings'])/10,1)==review['score']
  assert len(review['ratings'])==10
  for stem in ('front','cover','clay','side','back','top','details','usage'):
   with Image.open(folder/(stem+'.jpg')) as im:im.verify()
  with zipfile.ZipFile(folder/'model.3mf') as a:assert a.testzip() is None
  assert (folder/'model.glb').read_bytes()[:4]==b'glTF'
  assert (folder/'preview.html').stat().st_size>(folder/'model.stl').stat().st_size
  return tech,review
 versions=[s/'version1',s/'version2']
 for v,entry in zip(versions,w['candidates']):
  t,r=validate(v)
  assert t['triangles']==entry['triangles'] and r['score']==entry['score']
  assert sha(v/'concept.png')==sha(d/'concept.png')
  assert read(v/'job.json')['seed']==entry['seed']
 assert len({sha(v/'source/raw.ply') for v in versions})==2
 idx=min(range(2),key=lambda i:(w['candidates'][i]['flags'],-w['candidates'][i]['score']))
 assert w['winner']==idx+1 and sha(versions[idx]/'source/raw.ply')==sha(s/'raw.ply')
 tech,review=validate(d)
 assert m['technical']['sha256']==tech['sha256'] and review==m['art']
 assert m['issues'] or (review['score']>=80 and m['technical']['slice']['passed'] and m['technical']['intersections']['passed'])
 report=dict(concepts=8,selection=read(s/'selection.json'),comparison=w,final_score=review['score'],issues=m['issues'],sha256=tech['sha256'],slicing=read(s/'slice.json'),intersections=read(s/'intersections.json'))
 save(d/'ultra-report.json',report)
 board_for(d)
 return report
def board_for(d):
 s=d/'source'
 w=read(s/'winner.json')
 images=sorted(s.glob('c?.png')) or [d/'concept.png']
 versions=[s/'version1',s/'version2']
 if not all((p/'clay.jpg').exists() for p in versions):return
 board=Image.new('RGB',(1280,1390),'#171722')
 draw=ImageDraw.Draw(board)
 font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',22)
 draw.text((10,8),'ULTRA     /     КОНЦЕПТЫ И РЕКОНСТРУКЦИИ',font=font,fill='#D0C6FF')
 for i,p in enumerate(images):
  with Image.open(p) as im:board.paste(ImageOps.pad(im.convert('RGB'),(318,318)),(320*(i%4),44+320*(i//4)))
 for i,p in enumerate(versions+[d]):
  title=(w['candidates'][i]['engine'] if i<2 else 'Итоговый STL')+'    /    '+str(read(p/'source/review.json')['score'])
  draw.text((10+i*426,694),title,font=font,fill='#D0C6FF')
  for j,name in enumerate(['clay.jpg','back.jpg']):
   with Image.open(p/name) as im:board.paste(ImageOps.contain(im.convert('RGB'),(326,326)),(50+426*i,730+j*330))
 board.save(d/'Ultra.jpg',quality=94)
if __name__=='__main__':
 import sys
 print(audit(Path(sys.argv[1])))
