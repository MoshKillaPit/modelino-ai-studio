"""Small independent positive and negative geometric control cases, never added to library."""
from manufacturing import *
from hinge import test
from engine import base
from similarity import mask_report
from PIL import Image,ImageDraw
m=tm.creation.box([30,20,6])
spec=[0,0,4,.2]
v=drill(m,spec)
assert measure(v,spec)['passed'] and not measure(v,[0,0,4,.5])['passed']
assert orientations(v,[50]*3)['recommendation']['bed']=='-Z'
assert orientations(v,[1]*3)['recommendation'] is None
tool=tm.creation.box([32,5,4])
tool.apply_translation([0,0,2])
slotted=m.difference(tool,engine='manifold')
assert straight_slot(slotted,[5,3],0)['passed']
assert not straight_slot(slotted,[6,3],0)['passed']
for angle in (120,180):
 dest,out=test(base/'tests',angle=angle)
 assert out['passed']==(angle==120)
 print('hinge',angle,out['first_collision_deg'])
a=Image.new('RGBA',(256,256))
draw=ImageDraw.Draw(a)
draw.ellipse((20,20,115,180),fill='white')
assert not mask_report(a)['risk']
draw.ellipse((145,30,225,230),fill='white')
assert mask_report(a)['risk']
print('PASS orientation, bore, slot, hinge and mask controls')
