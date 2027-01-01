"""Engineering coupon. Separate from the AI catalog. A three-knuckle hinge with removable pin."""
from pathlib import Path
import numpy as np
import trimesh as tm
from catalog import save,read
import uuid
def test(root,length=36,diameter=4,clearance=.3,wall=2,angle=120,step=5):
 if not (15<=length<=150 and 1<=diameter<=12 and .05<=clearance<=1.2 and 1<=wall<=6 and 0<=angle<=180 and 1<=step<=15):
  raise ValueError('Недопустимый размер шарнира')
 r=diameter/2
 bore=r+clearance
 outer=bore+wall
 height=(length-2*clearance)/3
 def box(lo,hi):
  obj=tm.creation.box(np.subtract(hi,lo))
  obj.apply_translation(np.add(hi,lo)*.5)
  return obj
 def barrel(radius,z,h):
  m=tm.creation.cylinder(radius=radius,height=h,sections=96)
  m.apply_translation([0,0,z+h/2])
  return m
 def leaf(sign,indices):
  edge=outer+clearance
  item=box([edge,-wall/2,0],[edge+16,wall/2,length])
  for i in indices:
   z=i*(height+clearance)
   connector=box([bore+wall*.35,-wall/2,z],[edge+2,wall/2,z+height])
   item=tm.boolean.union([item,connector,barrel(outer,z,height)],engine='manifold')
  item=item.difference(barrel(bore,-1,length+2),engine='manifold')
  if sign<0:item.apply_transform(tm.transformations.rotation_matrix(np.pi,[0,0,1]))
  return item
 a,b,pin=leaf(-1,[0,2]),leaf(1,[1]),barrel(r,-1,length+2)
 dest=Path(root)/('Hinge_'+uuid.uuid4().hex[:8])
 dest.mkdir(parents=True)
 for name,m in [('fixed',a),('moving',b),('pin',pin)]:
  if not m.is_volume or m.body_count!=1:raise ValueError('Ошибка геометрии шарнира')
  m.export(dest/(name+'.stl'))
 a,b,pin=[tm.load_mesh(dest/(name+'.stl')) for name in ('fixed','moving','pin')]
 def collision(m,n):return max(0.,float(m.intersection(n,engine='manifold').volume))
 pin_collision=max(collision(pin,a),collision(pin,b))
 def sample(degrees):
  moving=b.copy()
  moving.apply_transform(tm.transformations.rotation_matrix(np.deg2rad(degrees),[0,0,1]))
  return round(collision(a,moving),6)
 samples={deg:sample(deg) for deg in sorted(set(range(0,angle+1,step))|{angle})}
 first=next((k for k,v in samples.items() if v>.001),None)
 result=dict(length_mm=length,pin_mm=diameter,radial_gap_mm=clearance,axial_gap_mm=clearance,wall_mm=wall,requested_degrees=angle,step_degrees=step,intersection_mm3=samples,first_collision_deg=first,pin_collision_mm3=pin_collision,passed=first is None and pin_collision<=.001,physical_test=False)
 save(dest/'motion.json',result)
 (dest/'README.txt').write_text('Тестовый шарнир. Миллиметры. Детали в координатах сборки, печатать по отдельности. Ось Z. Палец без фиксаторов. Проверены только дискретные углы. Требуется пробная печать и проверка люфта, прочности и реального движения.','utf8')
 return dest,result
