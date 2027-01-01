import bpy,sys,math,json
from mathutils import Vector
from pathlib import Path
out=Path(sys.argv[-3])
size,spp=map(int,sys.argv[-2:])
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.samples=spp
s.cycles.use_denoising=True
s.cycles.max_bounces=4
s.render.resolution_x=s.render.resolution_y=size
s.render.resolution_percentage=100
s.render.image_settings.file_format='JPEG'
s.render.image_settings.quality=95
try:
 pref=bpy.context.preferences.addons['cycles'].preferences
 pref.compute_device_type='OPTIX'
 pref.get_devices()
 if any(x.type=='OPTIX' for x in pref.devices):
  for x in pref.devices:x.use=x.type=='OPTIX'
  s.cycles.device='GPU'
except Exception as e:print(e)
s.world=bpy.data.worlds.new('Studio')
s.world.color=(.14,.15,.18)
job=out/'job.json'
settings=json.loads(job.read_text('utf8')) if job.exists() else {}
if settings.get('hdr') and Path(settings['hdr']).suffix.lower() in ('.hdr','.exr'):
 s.world.use_nodes=True
 nodes=s.world.node_tree
 tex=nodes.nodes.new('ShaderNodeTexEnvironment')
 tex.image=bpy.data.images.load(settings['hdr'])
 nodes.links.new(tex.outputs['Color'],nodes.nodes.get('Background').inputs['Color'])
 nodes.nodes.get('Background').inputs['Strength'].default_value=.32
s.view_settings.exposure=-.65
s.view_settings.look='AgX - Medium High Contrast'
bpy.ops.wm.stl_import(filepath=str(out/'model.stl'))
o=bpy.context.object
o.scale=(2/max(o.dimensions),)*3
bpy.context.view_layer.update()
center=sum([o.matrix_world@Vector(p) for p in o.bound_box],Vector())/8
o.location.x-=center.x
o.location.y-=center.y
o.location.z+=o.dimensions.z/2-center.z
target=Vector((0,0,o.dimensions.z/2))
def material(obj,color,metal):
 m=bpy.data.materials.new('Modelino')
 m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF').inputs
 p['Base Color'].default_value=(*color,1)
 p['Roughness'].default_value=.38
 p['Metallic'].default_value=metal
 obj.data.materials.append(m)
 return p
finishes={'violet':((.31,.24,.48),.26),'bronze':((.46,.24,.105),.62),'porcelain':((.72,.72,.68),.06),'titanium':((.37,.46,.54),.48)}
finish=settings.get('finish','titanium' if settings.get('lunar') else 'violet')
mat=material(o,*finishes[finish])
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.002))
ground=material(bpy.context.object,(.42,.42,.49),0)
floor=bpy.context.object
def aim(obj,t=target):obj.rotation_euler=(t-obj.location).to_track_quat('-Z','Y').to_euler()
for pos,power,radius,color in [((-3,-4,5),510,3,(1,.9,.82)),((4,-1,3),245,4,(.68,.78,1)),((0,3,4),620,2,(.9,.86,1))]:
 bpy.ops.object.light_add(type='AREA',location=pos)
 l=bpy.context.object
 l.data.energy=power
 l.data.shape='DISK'
 l.data.size=radius
 l.data.color=color
 aim(l)
bpy.ops.object.camera_add()
cam=s.camera=bpy.context.object
cam.data.type='ORTHO'
if '--views' in sys.argv:
 floor.hide_render=True
 s.render.film_transparent=True
 s.render.image_settings.file_format='PNG'
 s.render.image_settings.color_mode='RGBA'
 mat['Base Color'].default_value=(.51,.49,.47,1)
 mat['Metallic'].default_value=0
 cam.data.ortho_scale=max(o.dimensions)*1.16
 for i,a in enumerate((0,-90,180,90),1):
  angle=math.radians(a)
  cam.location=target+Vector((math.sin(angle),-math.cos(angle),0))*7
  aim(cam)
  s.render.filepath=str(out/f'{i}.png')
  bpy.ops.render.render(write_still=True)
 sys.exit(0)
import numpy as np
points=np.empty(3*len(o.data.vertices),dtype=np.float32)
o.data.vertices.foreach_get('co',points)
points=points.reshape(-1,3)
for name,a,h in [('cover',-24,.32),('front',0,.08),('side',90,.08),('back',180,.12),('details',25,.32),('clay',-24,.32),('top',0,8)]:
 if '--usage' in sys.argv:break
 if name=='clay':
  ground['Base Color'].default_value=(.12,.12,.15,1)
  mat['Base Color'].default_value=(.39,.36,.33,1)
  mat['Metallic'].default_value=0
 rad=math.radians(a)
 cam.location=target+Vector((math.sin(rad),-math.cos(rad),h)).normalized()*7
 aim(cam)
 bpy.context.view_layer.update()
 matrix=np.asarray(cam.matrix_world.inverted()@o.matrix_world,dtype=np.float32)
 xy=points@matrix[:2,:3].T+matrix[:2,3]
 lo,hi=xy.min(0),xy.max(0)
 shift=(lo+hi)*.5
 cam.location+=cam.matrix_world.to_quaternion()@Vector((float(shift[0]),float(shift[1]),0))
 cam.data.ortho_scale=float(max(hi-lo))*(.57 if name=='details' else 1.12)
 s.render.filepath=str(out/(name+'.jpg'))
 bpy.ops.render.render(write_still=True)
# A separate context shot, never substituted for a geometry view.
mat['Base Color'].default_value=(.24,.17,.39,1)
mat['Metallic'].default_value=.18
ground['Base Color'].default_value=(.25,.18,.13,1)
def rounded(pos,dims,color,r,angle=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
 prop=bpy.context.object
 prop.dimensions=dims
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 prop.rotation_euler.x=angle
 bevel=prop.modifiers.new('Edges','BEVEL')
 bevel.width=r
 bevel.segments=5
 material(prop,color,.08)
 return prop
unit=o.scale.x
if settings.get('phone') and settings.get('angled'):
 angle,offset,stop=settings['angled']
 width,length,thickness=settings['phone'][:3]
 depth=-offset+settings['slot'][0]/2-thickness/2-.05
 rot=-math.radians(angle)
 from mathutils import Matrix
 R=Matrix.Rotation(rot,3,'X')
 pose=o.location+R@Vector((0,depth,stop+length/2+.05))*unit
 rounded(pose,Vector((width,thickness,length))*unit,(.025,.028,.04),unit*3.5,rot)
 rounded(pose+R@Vector((0,-thickness/2,0))*unit,Vector((width-6,.4,length-8))*unit,(.055,.15,.21),unit*.18,rot)
 target=target.lerp(pose,.5)
 cam.data.ortho_scale=max(length*unit*1.96,4.4)
else:
 # Companion books on the same desk for scale. Dimensions in millimetres.
 for z,col in [(9,(.14,.21,.23)),(28,(.46,.21,.105))]:
  pos=Vector((o.dimensions.x/2+84*unit,.95,z*unit))
  rounded(pos,Vector((148,207,18))*unit,col,unit)
  rounded(pos+Vector((-1,-1,0))*unit,Vector((146,208,14))*unit,(.81,.73,.60),unit*.45)
 cam.data.ortho_scale=3.7
 target.x+=.26
cam.location=target+Vector((.56,-1,.45)).normalized()*7
aim(cam)
s.render.filepath=str(out/'usage.jpg')
bpy.ops.render.render(write_still=True)
