import sys
from pathlib import Path
import numpy as np,trimesh as tm,pymeshlab as ml
from catalog import save,read
def check(d):
 m=tm.load_mesh(d/'model.stl')
 scene=ml.MeshSet()
 scene.add_mesh(ml.Mesh(vertex_matrix=np.asarray(m.vertices,dtype=np.float64),face_matrix=np.asarray(m.faces,dtype=np.int32)),'STL')
 scene.compute_selection_by_self_intersections_per_face()
 sel=scene.current_mesh().face_selection_array()
 count=int(sel.sum())
 result=dict(affected_faces=count,locations=m.triangles_center[sel][:24].round(3).tolist(),engine='PyMeshLab',passed=count==0)
 save(d/'source/intersections.json',result)
 if (d/'source/repaired.json').exists():save(d/'source/final-intersections.json',result)
 if (d/'source/relaxed.json').exists():save(d/'source/local-intersections.json',result)
 print(d,count,flush=True)
if __name__=='__main__':
 for arg in sys.argv[1:]:check(Path(arg).resolve())
