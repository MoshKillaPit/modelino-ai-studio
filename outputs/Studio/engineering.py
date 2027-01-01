"""Print diagnostics in mm. Physical tolerances and material behavior require a real test."""
import numpy as np,trimesh as tm
from scipy.spatial import ConvexHull,cKDTree
def plinth(m,settings):
 height=float(settings.get('height',5.0))
 inset=float(settings.get('overlap',1.8))
 v=m.vertices[m.vertices[:,2]<inset+1]
 if len(v)<3:raise ValueError('Недостаточная площадь контакта с основанием')
 center=(v[:,:2].max(0)+v[:,:2].min(0))/2
 radii=np.maximum(np.ptp(v[:,:2],axis=0)*.5,m.extents[:2]*.32)
 r=np.max(np.linalg.norm((v[:,:2]-center)/radii,axis=1))
 radii=radii*max(r,1)+3.
 # Turn a stepped profile with a broad bottom, a recessed rim and a bevel.
 profile=np.array([[0,0],[.966,0],[1,.62],[1,2.0],[.965,2.65],[.965,height-.55],[.947,height],[0,height],[0,0]])
 foot=tm.creation.revolve(profile,sections=192)
 foot.apply_scale([*radii,1])
 foot.apply_translation([*center,0])
 m.apply_translation([0,0,height-inset])
 combo=m.union(foot,engine='manifold')
 if not combo.is_volume or combo.body_count!=1:raise ValueError('Не удалось соединить пьедестал с поверхностью')
 return combo
def rays(m,n,seed):
 pts,ids=tm.sample.sample_surface(m,n,seed=seed)
 dirs=-m.face_normals[ids]
 hits,idx,tri=m.ray.intersects_location(pts+dirs*.001,dirs,multiple_hits=False)
 distances=np.linalg.norm(hits-pts[idx],axis=1)
 incidence=(m.face_normals[tri]*dirs[idx]).sum(axis=1)
 return distances,(hits+pts[idx])/2,incidence
def diagnose(m,wall):
 fast=tm.ray.has_embree
 dist,mid,dot=rays(m,30000 if fast else 800,14)
 thin=dist<wall
 return dict(probes=len(dist),short_rays=int(thin.sum()),opposed_thin=int((thin&(dot>.8)).sum()),shortest_mm=round(float(dist.min()),4) if len(dist) else None,locations=mid[thin].round(3).tolist()[:100])
def reinforce(m,wall):
 if not tm.ray.has_embree:raise ValueError('Для усиления требуется embreex')
 report=[]
 adj=tm.graph.edges_to_coo(m.edges,count=len(m.vertices)).tocsr().astype(float)
 adj=adj.multiply(1/np.maximum(np.asarray(adj.sum(axis=1)),1)).tocsr()
 for i in range(4):
  dist,mid,dot=rays(m,100000,14+23*i)
  # Exclude bottom contact and nearly tangent hits from local offsets.
  flaws=mid[(dist<wall*1.35)&(dot>.55)&(mid[:,2]>3)]
  report.append(len(flaws))
  if not len(flaws):break
  r=cKDTree(flaws).query(m.vertices,distance_upper_bound=4*wall)[0]
  w=np.maximum(0,1-(r/(4*wall))**2)**3
  # Dilate the local surface with smooth falloff. Never change the support plane.
  active=(w>0)&(m.vertices[:,2]>2)
  change=m.vertex_normals.copy()*(w*.36*wall)[:,None]
  for _ in range(10):change=(change+adj@change)*.5
  original=m.face_normals.copy()
  for j in range(22):
   candidate=m.copy()
   candidate.vertices[active]+=change[active]
   bad=(candidate.face_normals*original).sum(axis=1)<.25
   if not bad.any():break
   change[np.unique(m.faces[bad])]*=.35
   if j>10:change[np.unique(m.faces[bad])]=0
  if not candidate.is_volume or bad.any():break
  m=candidate
 return m,report
def margin(m,center):
 pts=m.vertices[m.vertices[:,2]<=m.bounds[0,2]+.05,:2]
 eq=ConvexHull(pts).equations
 return float(-(eq[:,:2]@center[:2]+eq[:,2]).max())
def phone_fit(m,c):
 angle,offset,stop=c['angled']
 w,depth=c['slot']
 width,length,thickness,mass,stand_mass=c['phone']
 if min(width,length,thickness,mass,stand_mass)<=0:raise ValueError('Проверьте габариты и массу телефона')
 rot=tm.transformations.rotation_matrix(-np.deg2rad(angle),[1,0,0])
 # The reference device sits on the floor of the groove, against its back.
 def device(z):
  body=tm.creation.box([width,thickness,length])
  body.apply_translation([0,-offset+w/2-thickness/2-.05,stop+length/2+z])
  body.apply_transform(rot)
  return body
 body=device(.05)
 sweep=tm.creation.box([width,thickness,length+depth+20])
 sweep.apply_translation([0,-offset+w/2-thickness/2-.05,stop+(length+depth+20)/2+.05])
 sweep.apply_transform(rot)
 collision=float(m.intersection(sweep,engine='manifold').volume)
 # Probe the shelf below the bottom edge and the back of the channel.
 local=m.copy()
 local.apply_transform(np.linalg.inv(rot))
 xs=np.linspace(-min(29,width*.4),min(29,width*.4),9)
 if c.get('cable'):xs=xs[np.abs(xs)>c['cable']/2+1]
 if len(xs)<4:raise ValueError('Недостаточная ширина опор по сторонам паза')
 origins=np.array([[x,-offset,stop+2] for x in xs])
 def measure(direction):
  pts,idx,_=local.ray.intersects_location(origins,np.tile(direction,(len(xs),1)),multiple_hits=False)
  return np.linalg.norm(pts-origins[idx],axis=1)
 shelf=measure([0,0,-1])
 left,right=measure([0,1,0]),measure([0,-1,0])
 support=len(shelf)==len(xs) and bool(np.max(np.abs(shelf-2))<.08)
 slot_ok=len(left)==len(right)==len(xs) and bool(np.max(np.abs(np.r_[left,right]-w/2))<.08)
 point=(body.center_mass*mass+m.center_mass*stand_mass)/(mass+stand_mass)
 stability=margin(m,point)
 gap=float(w-thickness)
 ok=bool(support and slot_ok and collision<.001 and gap>=.5 and stability>=3 and m.body_count==1 and m.is_volume)
 return dict(device_mm=[width,length,thickness],phone_g=mass,assumed_stand_g=stand_mass,clearance_mm=gap,swept_collision_mm3=round(collision,6),support=support,probes=len(xs),slot_ok=slot_ok,slot_measured_mm=round(float(np.median(left)+np.median(right)),3) if len(left) and len(right) else None,loaded_margin_mm=round(stability,2),passed=ok,physical_test=False)
