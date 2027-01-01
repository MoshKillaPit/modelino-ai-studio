"""A cratered support modelled around the reconstructed boots and centre of mass."""
import trimesh as tm,numpy as np
def terrain(m,seed):
 floor=m.vertices[m.vertices[:,2]<4,:2]
 center=(floor.max(0)+floor.min(0))*.31+m.center_mass[:2]*.38
 radius=max(np.linalg.norm(floor-center,axis=1).max()+10,42)
 n,k=384,136
 a=np.arange(n)*np.pi*2/n
 r=np.arange(1,k+1)[:,None]*radius/k
 x=r*np.cos(a);y=r*np.sin(a)
 rng=np.random.default_rng(seed)
 z=np.full_like(x,7.)
 for f,amp in [(7,.38),(3,.24),(1.2,.11),(.63,.06)]:
  for _ in range(3):
   u=rng.uniform(0,6.28)
   z+=amp*np.cos((np.cos(u)*x+np.sin(u)*y)/f+rng.uniform(0,6.28))
 for i in range(36):
  u=i*2.39996+.2
  size=rng.uniform(2,5.5) if i>=6 else rng.uniform(5.5,8)
  radius_i=radius-(size*1.35+rng.uniform(0,3)) if i<9 else rng.uniform(10,radius-6)
  xx=radius_i*np.cos(u);yy=radius_i*np.sin(u)
  if np.linalg.norm(floor-center-[xx,yy],axis=1).min()<size*1.1:continue
  dist=np.hypot(x-xx,y-yy)/size
  z+=size*(.15*np.exp(-((dist-1)/.2)**2)-.33*np.maximum(0,1-dist**2)**2)
 z=7+(z-7)*np.minimum(1,r/5)*np.clip((radius-r)/4,0,1)
 rings=np.stack([x,y,z],axis=-1).reshape(-1,3)
 for rad,h in [(radius+.8,6),(radius+.8,4.7),(radius+.25,4.1),(radius+.25,3.3),(radius+1.6,2.4),(radius+1.6,.6),(radius+1,0)]:
  rings=np.vstack([rings,np.c_[rad*np.cos(a),rad*np.sin(a),np.full(n,h)]])
 top=len(rings);bottom=top+1
 v=np.vstack([rings,[0,0,7],[0,0,0]])
 ids=np.arange(top).reshape(-1,n)
 nxt=np.roll(ids,-1,axis=1)
 p,q=ids[:-1].ravel(),nxt[:-1].ravel()
 f=np.vstack([np.c_[p,p+n,q+n],np.c_[p,q+n,q],np.c_[np.full(n,top),ids[0],nxt[0]],np.c_[np.full(n,bottom),nxt[-1],ids[-1]]])
 foot=tm.Trimesh(v,f)
 foot.apply_translation([*center,0])
 m.apply_translation([0,0,3.7])
 out=m.union(foot,engine='manifold')
 out.apply_translation([-out.bounds[:,0].mean(),-out.bounds[:,1].mean(),0])
 if not out.is_volume or out.body_count!=1:raise ValueError('Неполное соединение с основанием')
 return out
