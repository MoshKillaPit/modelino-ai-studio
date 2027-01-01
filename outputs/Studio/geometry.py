import trimesh as tm,numpy as np,hashlib,sqlite3,json,sys,base64
from pathlib import Path
from scipy.spatial import ConvexHull
app=Path(__file__).resolve().parent
base=app.parents[1]/'work'
def fingerprint(m):
 p=m.sample(16000,seed=23)
 x=np.linalg.norm(p[:8000]-p[8000:],axis=1)
 return np.quantile(x,np.linspace(.02,.98,49))/np.mean(x)
def checkdup(path,m,save=False):
 sha=hashlib.sha256(path.read_bytes()).hexdigest()
 desc=fingerprint(m)
 with sqlite3.connect(base/'prints.db',timeout=30) as db:
  db.execute('create table if not exists prints(sha text primary key, vec blob,file text)')
  matches=[(a,float(np.mean(abs(desc-np.frombuffer(b))))) for a,b,f in db.execute('select * from prints') if f!=str(path)]
  match=min(matches,key=lambda r:r[1],default=(None,1))
  if save:db.execute('insert or replace into prints values(?,?,?)',(sha,desc.tobytes(),str(path)))
 return dict(sha256=sha,nearest=match[0],distance=match[1],duplicate=any(h==sha for h,_ in matches) or match[1]<.006)
def load(p):
 m=tm.load(str(p),force='mesh',process=True)
 m.process(validate=True)
 if not len(m.faces):raise ValueError('Пустая сетка')
 return m
def scan(folder):
 for f in Path(folder).rglob('*'):
  if f.suffix.lower()=='.stl':
   try:checkdup(f,load(f),True)
   except Exception as e:print(f,e)
def process(d,c):
 from engineering import plinth,reinforce,diagnose,phone_fit
 src=d/'source'
 m=load(src/'raw.ply')
 n=len(m.faces)
 parts=m.split(only_watertight=False)
 largest=max(parts,key=lambda x:x.area)
 rejected=sum(1 for x in parts if x.area>largest.area*.01)-1
 m=largest.copy()
 del parts
 tm.repair.fill_holes(m)
 m.fix_normals()
 if c.get('yaw'):m.apply_transform(tm.transformations.rotation_matrix(np.deg2rad(c['yaw']),[0,0,1]))
 m.apply_scale(min(c['size']/m.extents.max(),min(np.array(c['limits'])/m.extents)))
 m.apply_translation([-m.bounds[:,0].mean(),-m.bounds[:,1].mean(),-m.bounds[0,2]])
 if c.get('flat'):
  m=m.slice_plane([0,0,min(.6,m.extents[2]*.01)],[0,0,1],cap=True)
  m.apply_translation([0,0,-m.bounds[0,2]])
  m.apply_scale(min(c['size']/m.extents.max(),min(np.array(c['limits'])/m.extents)))
 repairs=[]
 if c.get('plinth'):
  if c.get('lunar'):
   from lunar import terrain
   seed=json.loads((src/'winner.json').read_text('utf8'))['seed'] if (src/'winner.json').exists() else c['seed']
   m=terrain(m,seed)
  else:m=plinth(m,c['plinth'])
  m.apply_scale(min(c['size']/m.extents.max(),min(np.array(c['limits'])/m.extents)))
 rebuilt=c.get('voxel') and (src/'resurfaced.stl').exists()
 if c.get('reinforce') and not rebuilt:m,repairs=reinforce(m,c['wall'])
 if c.get('slot'):
  w,depth=c['slot']
  slot_floor=m.extents[2]-depth
  if depth>=m.extents[2] or w>=m.extents[1]:raise ValueError('Паз больше модели')
  tool=tm.creation.box([m.extents[0]+2,w,depth+1])
  tool.apply_translation([0,0,m.extents[2]-depth/2+.5])
  if c.get('angled'):
   angle,offset,stop=c['angled']
   if c.get('rail'):
    # Reinforce the seat and retaining lip before cutting a continuous channel.
    from shapely.geometry import Polygon
    a,b=offset-w/2,offset+w/2
    profile=Polygon([(a-13,stop-7),(b+2,stop-7),(b+4,stop-5),(b+4,stop+depth-1),(b+3,stop+depth),(b,stop+depth),(b,stop),(a,stop),(a-13,stop+3)])
    rail=tm.creation.extrude_polygon(profile,height=68,engine='earcut')
    rail.apply_transform([[0,0,-1,34],[-1,0,0,0],[0,1,0,0],[0,0,0,1]])
    rail.apply_transform(tm.transformations.rotation_matrix(-np.deg2rad(angle),[1,0,0]))
    m=m.union(rail,engine='manifold')
   tool=tm.creation.box([m.extents[0]+2,w,200])
   tool.apply_translation([0,-offset,100+stop])
   tool.apply_transform(tm.transformations.rotation_matrix(-np.deg2rad(angle),[1,0,0]))
  prev=m.volume
  m=m.difference(tool,engine='manifold')
  if prev-m.volume<1:raise ValueError('Паз не пересёк модель')
  if c.get('cable') and c.get('angled'):
   cut=tm.creation.box([c['cable'],w+14,depth+21])
   cut.apply_translation([0,-offset-4,stop+depth/2])
   cut.apply_transform(tm.transformations.rotation_matrix(-np.deg2rad(angle),[1,0,0]))
   m=m.difference(cut,engine='manifold')
 if rebuilt:
  m=load(src/'resurfaced.stl')
  m=m.slice_plane([0,0,.2],[0,0,1],cap=True)
  m.apply_translation([0,0,-m.bounds[0,2]])
  m.apply_scale(min(c['size']/m.extents.max(),min(np.array(c['limits'])/m.extents)))
 if (src/'local.json').exists():m=load(src/'local.stl')
 if c.get('faces') and len(m.faces)>c['faces']:
  m=m.simplify_quadric_decimation(face_count=c['faces'])
 from manufacturing import drill,measure,orientations,straight_slot
 if c.get('hole'):m=drill(m,c['hole'])
 m.process(validate=True)
 m.fix_normals()
 if c.get('voxel') and m.body_count>1:
  solids=sorted(m.split(only_watertight=False),key=lambda obj:abs(obj.volume),reverse=True)
  if sum(abs(o.volume) for o in solids[1:])<.001:m=solids[0]
 if rebuilt and c.get('reinforce') and not c.get('slot') and not c.get('hole') and not (src/'local.json').exists():
  # Voxel remeshing can thin tips again. Probe in the same precision as the exported STL.
  m=tm.load_mesh(tm.util.wrap_as_stream(m.export(file_type='stl')),file_type='stl')
  m.process(validate=True)
  before=diagnose(m,c['wall'])
  # A rounded lip left by voxel conversion can be thinner than one extrusion.
  # Back the lip with a low foot, only under an already broad, flat pedestal.
  floor_hits=[p for p in before['locations'] if p[2]<c['wall']*.5]
  if c.get('flat') and len(floor_hits)>=5 and m.extents[2]>20*c['wall']:
   from shapely.geometry import MultiPoint
   h=c['wall']*1.3
   profile=MultiPoint(m.vertices[m.vertices[:,2]<h,:2]).convex_hull
   if profile.area>.35*np.prod(m.extents[:2]):
    foot=tm.creation.extrude_polygon(profile.buffer(c['wall']*1.5),height=h+.12,engine='earcut')
    foot.apply_translation([0,0,-.12])
    combined=m.union(foot,engine='manifold')
    if combined.is_volume and combined.body_count==1:
     m=combined
     m.apply_translation([0,0,-m.bounds[0,2]])
     m.apply_scale(min(c['size']/m.extents.max(),min(np.array(c['limits'])/m.extents)))
     (src/'sole.json').write_text(json.dumps(dict(foot_mm=h,near_floor=len(floor_hits))))
     before=diagnose(m,c['wall'])
  if before['opposed_thin']:
   m,repairs=reinforce(m,c['wall'])
   (src/'post-remesh.json').write_text(json.dumps(dict(before=before,passes=repairs)))
 stl=d/'model.stl'
 m.export(stl)
 m=load(stl)
 m.export(d/'model.3mf')
 gl=m.copy()
 gl.apply_transform(tm.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
 gl.apply_scale(.001)
 gl.export(d/'model.glb')
 info=checkdup(stl,m)
 info['orientation']=orientations(m,c['limits'])
 if c.get('hole'):info['hole']=measure(m,c['hole'])
 info['wall_audit']=diagnose(m,c['wall'])
 info['reinforcement_passes']=repairs
 if c.get('phone') and c.get('angled'):info['fit']=phone_fit(m,c)
 elif c.get('slot') and not c.get('angled'):info['fit']=straight_slot(m,c['slot'],slot_floor)
 stable=False
 contact=m.vertices[m.vertices[:,2]<m.bounds[0,2]+.15,:2]
 try:
  eq=ConvexHull(contact).equations
  stable=bool(np.all(eq[:,:2]@m.center_mass[:2]+eq[:,2]<=0))
 except Exception:pass
 pts,ids=tm.sample.sample_surface(m,800,seed=14)
 dirs=-m.face_normals[ids]
 hits,idx,_=m.ray.intersects_location(pts+dirs*.001,dirs,multiple_hits=False)
 distances=np.linalg.norm(hits-pts[idx],axis=1)
 minwall=float(np.min(distances)) if len(distances) else None
 over=(m.face_normals[:,2]<-.707)&(m.triangles_center[:,2]>.3)
 info.update(triangles=len(m.faces),input_triangles=n,mm=m.extents.round(3).tolist(),volume_mm3=round(float(m.volume),2),watertight=bool(m.is_watertight),solid=bool(m.is_volume),bodies=int(m.body_count),significant_detached=rejected,stable_estimate=stable,min_sample_mm=minwall,thin_samples=int((distances<c['wall']).sum()),samples=len(distances),overhang_area_pct=round(float(100*m.area_faces[over].sum()/m.area),2))
 (src/'checks.json').write_text(json.dumps(info,indent=2))
 html=(app/'viewer.html').read_text('utf8').replace('DATA64',base64.b64encode(stl.read_bytes()).decode()).replace('DIMENSIONS',' × '.join(map(str,info['mm'])))
 (d/'preview.html').write_text(html,'utf8')
 if (src/'resurfaced.stl').exists():(src/'repaired.json').write_text(json.dumps(info))
 if (src/'local.json').exists():(src/'relaxed.json').write_text(json.dumps(info))
if __name__=='__main__':
 p=Path(sys.argv[2])
 if sys.argv[1]=='scan':scan(p)
 elif sys.argv[1]=='index':checkdup(p,load(p),True)
 else:process(p,json.loads((p/'job.json').read_text('utf8')))
