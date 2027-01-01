"""Print orientation suggestions and explicit mounting hole booleans. Units in mm."""
import numpy as np
import trimesh as tm
from scipy.spatial import ConvexHull
def orientations(m,limits):
 results=[]
 normals=m.face_normals
 centers=m.triangles_center
 areas=m.area_faces
 for axis,sign,label,turn in [(2,1,'-Z','Исходная'),(2,-1,'+Z','X 180°'),(0,1,'-X','Y −90°'),(0,-1,'+X','Y 90°'),(1,1,'-Y','X 90°'),(1,-1,'+Y','X −90°')]:
  plane=m.bounds[int(sign<0),axis]
  z=(centers[:,axis]-plane)*sign
  down=normals[:,axis]*sign<-.70710678
  contact=float(areas[down & (z<=.15)].sum())
  overhang=float(areas[down & (z>.3)].sum())
  footprint=m.vertices[(m.vertices[:,axis]-plane)*sign<=.15]
  axes=[i for i in range(3) if i!=axis]
  margin=None
  try:
   eq=ConvexHull(footprint[:,axes]).equations
   margin=float(-np.max(eq[:,:2]@m.center_mass[axes]+eq[:,2]))
  except (ValueError,RuntimeError):pass
  spans=m.extents.copy()
  spans[axis],spans[2]=spans[2],spans[axis]
  valid=bool(np.all(spans<=np.asarray(limits)+.001) and margin is not None and margin>=1 and contact>=1)
  results.append(dict(bed=label,rotation=turn,feasible=valid,contact_mm2=round(contact,2),overhang_mm2=round(overhang,2),margin_mm=None if margin is None else round(margin,2),height_mm=round(float(spans[2]),2)))
 valid=[r for r in results if r['feasible']]
 best=min(valid,key=lambda r:(r['overhang_mm2'],-r['contact_mm2'],r['height_mm'])) if valid else None
 return dict(recommendation=best,options=results)
def straight_slot(m,slot,floor):
 width,depth=slot
 origins=np.zeros((9,3))
 origins[:,0]=np.linspace(-.2,.2,9)*m.extents[0]
 origins[:,2]=floor+depth/2
 def check(direction,expected):
  pts,idx,_=m.ray.intersects_location(origins,np.tile(direction,(len(origins),1)),multiple_hits=False)
  distances=np.linalg.norm(pts-origins[idx],axis=1)
  return bool(len(idx)==len(origins) and np.max(np.abs(distances-expected))<.05)
 side=check([0,1,0],width/2) and check([0,-1,0],width/2)
 bottom=check([0,0,-1],depth/2)
 return dict(width_mm=width,depth_mm=depth,slot_ok=side,support=bottom,probes=9,passed=side and bottom,physical_test=False)
def drill(m,spec):
 x,y,d,allowance=spec
 if d<=0 or allowance<0:raise ValueError('Проверьте диаметр и диаметральный зазор')
 tool=tm.creation.cylinder(radius=(d+allowance)/2,height=m.extents[2]+2,sections=128)
 tool.apply_translation([x,y,m.bounds[:,2].mean()])
 out=m.difference(tool,engine='manifold')
 if not out.is_volume or out.body_count!=1 or m.volume-out.volume<.01:raise ValueError('Отверстие не пересекло тело или разделило деталь')
 return out
def measure(m,spec):
 x,y,d,gap=spec
 angles=np.linspace(0,2*np.pi,32,endpoint=False)
 directions=np.c_[np.cos(angles),np.sin(angles),np.zeros(len(angles))]
 origins=np.tile([x,y,0.],(len(angles),1))
 # Find an axial section through material on the wall of the bore.
 test=origins+directions*((d+gap)/2+.05)
 test[:,2]=m.bounds[0,2]-1
 hits,indices,_=m.ray.intersects_location(test,np.tile([0.,0.,1.],(len(test),1)),multiple_hits=True)
 levels=[np.sort(hits[indices==i,2]) for i in range(len(test))]
 if all(len(h)>=2 for h in levels):
  z=max(h[0] for h in levels)+.1
  origins[:,2]=z
  p,idx,_=m.ray.intersects_location(origins,directions,multiple_hits=False)
  if len(idx)==len(test):
   diameters=2*np.linalg.norm(p-origins[idx],axis=1)
   return dict(requested_mm=d+gap,measured_min_mm=round(float(diameters.min()),4),measured_max_mm=round(float(diameters.max()),4),section_z_mm=round(float(z),4),passed=bool(np.max(np.abs(diameters-d-gap))<.05))
 return dict(requested_mm=d+gap,passed=False)
