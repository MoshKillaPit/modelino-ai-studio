"""Densely sample a solid in Blender, then relax isolated, high-curvature artifacts."""
import bpy,sys
from pathlib import Path
src,target,spacing=sys.argv[-3:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.stl_import(filepath=src)
obj=bpy.context.object
obj.data.remesh_voxel_size=float(spacing)
obj.data.remesh_voxel_adaptivity=0.0
obj.data.use_remesh_preserve_volume=True
bpy.ops.object.voxel_remesh()
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.vertices_smooth(factor=.55,repeat=4)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.stl_export(filepath=target)
