"""Smooth only the neighbourhood of faces flagged by MeshLab. Keep the bed fixed."""
from pathlib import Path
import numpy as np,trimesh as tm
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
from catalog import read,save
def local(src,target,report):
 m=tm.load_mesh(src)
 pts=np.array(report['locations'])
 if not len(pts):raise ValueError('Нет точек для исправления')
 distance=cKDTree(pts).query(m.vertices,distance_upper_bound=1.6)[0]
 active=np.where((distance<1.6)&(m.vertices[:,2]>.5))[0]
 i,j=m.edges.T
 mask=np.isin(i,active)
 adj=coo_matrix((np.ones(mask.sum()),(np.searchsorted(active,i[mask]),j[mask])),shape=(len(active),len(m.vertices))).tocsr()
 weights=.65*np.clip((1.6-distance[active])/.95,0,1)[:,None]
 v=m.vertices.copy()
 counts=np.asarray(adj.sum(axis=1))
 for _ in range(14):v[active]+=weights*((adj@v)/counts-v[active])
 delta=np.linalg.norm(v[active]-m.vertices[active],axis=1)
 if not np.all(np.isfinite(delta)) or delta.max()>.6:raise ValueError('Слишком большое смещение поверхности')
 m.vertices=v
 if not m.is_volume:raise ValueError('Потеря объёма')
 m.export(target)
 return dict(vertices=len(active),max_delta_mm=float(delta.max()),before=report)
if __name__=='__main__':
 import sys
 d=Path(sys.argv[1])
 s=d/'source'
 save(s/'local.json',local(d/'model.stl',s/'local.stl',read(s/'intersections.json')))
