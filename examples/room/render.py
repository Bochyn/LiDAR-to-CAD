"""Optional Blender source for the fictional reference photographs in photos/."""
import json
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

here = Path(__file__).resolve().parent
out = Path(sys.argv[sys.argv.index("--") + 1])
out.mkdir(exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.render.resolution_x = scene.render.resolution_y = 840
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 91
scene.render.use_stamp = False
scene.world = bpy.data.worlds.new("Sky")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value = (.78, .9, 1, 1)
bg.inputs[1].default_value = 2.8
scene.view_settings.exposure = .35
rng = random.Random(58)
materials = {}


def material(color):
    if color not in materials:
        m = bpy.data.materials.new(str(color))
        m.diffuse_color = (*color, 1)
        m.use_nodes = True
        node = m.node_tree.nodes.get('Principled BSDF')
        node.inputs['Base Color'].default_value = (*color, 1)
        node.inputs['Roughness'].default_value = .58
        materials[color] = m
    return materials[color]


def block(bounds, color, bevel=1.5):
    lo, hi = Vector(bounds[:3]), Vector(bounds[3:])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(lo + hi) / 2000)
    obj = bpy.context.object
    obj.dimensions = (hi - lo) / 1000
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material(color))
    if bevel:
        edge = obj.modifiers.new('Soft corners', 'BEVEL')
        edge.width, edge.segments = bevel / 1000, 3


def disc(p, r, color, side=False):
    rot = (0, 1.5708, 0) if side else (1.5708, 0, 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r/1000, depth=.0006,
                                       location=Vector(p)/1000, rotation=rot)
    bpy.context.object.data.materials.append(material(color))


def light(pos, target, power, size):
    bpy.ops.object.light_add(type='AREA', location=pos)
    obj = bpy.context.object
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z', 'Y').to_euler()
    obj.data.energy, obj.data.shape, obj.data.size = power, 'DISK', size


white, cream = (.91, .896, .85), (.77, .70, .61)
oak, black, blue = (.41, .213, .089), (.017, .021, .026), (.055, .112, .155)
block([-100,-100,2600,4900,3500,2700],white)
block([-100,0,0,0,3400,2600],(.27,.355,.32))
block([4800,0,0,4900,3400,2600],cream)
for bounds in ([0,3400,0,2400,3500,2600],[4000,3400,0,4800,3500,2600],
               [2400,3400,0,4000,3500,920],[2400,3400,2200,4000,3500,2600]):
    block(bounds,cream)
for bounds in ([0,-100,0,600,0,2600],[1500,-100,0,4800,0,2600],
               [600,-100,2100,1500,0,2600]):
    block(bounds,(.62,.31,.16))
for bounds in ([0,3386,0,4800,3400,94],[0,0,0,14,3400,94],
               [0,0,0,535,14,94],[1565,0,0,4800,14,94]):
    block(bounds,white)
for i in range(24):
    start = -(i%3)*400
    for j in range(5):
        x = start + j*1200
        tint = rng.uniform(.72,1.3)
        block([x,i*150,-40,x+1199,(i+1)*150-1,0],tuple(v*tint for v in oak),.55)
block([600,-47,0,1500,-5,2100],blue,3)
block([662,-5,75,1438,1,2025],(.062,.127,.17))
disc([1380,4,1030],28,black)
block([1370,4,1020,1390,57,1040],black)
block([1240,50,1020,1390,68,1040],black,5)
block([2700,2650,700,3900,3250,740],oak,5)
for x in [2740,3830]:
    for y in [2690,3180]:
        block([x,y,0,x+30,y+30,700],black)
block([3420,2880,740,3680,3090,772],blue)
block([3440,2860,772,3690,3080,794],cream)
block([3430,2870,794,3680,3090,820],(.29,.108,.061))
for d in json.loads((here / 'details.json').read_text())['items']:
    for b in d['parts']:
        block(b, {'S01':oak,'W01':blue}.get(d['id'],white),2)
for x in [1903,1977]:
    for y, r, c in [(3382,24,cream),(3381,21,white)]:
        disc([x,y,300],r,c)
    for dx in [-9.5,9.5]:
        disc([x+dx,3380,300],2.65,black)
for x,r,c in [(17,24,cream),(18,21,white)]:
    disc([x,1360,300],r,c,True)
for y in [1350.5,1369.5]:
    disc([19,y,300],2.65,black,True)

light((3.2,3.54,1.75),(1.2,0,.7),115,1.32)
light((2.3,1.6,2.52),(2.3,1.6,0),70,2)
light((1.1,1.6,1.45),(3.1,3.4,1.25),38,1.5)
bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
views = {'window':((2.34,.65,1.76),37),'sill':((2.306,2.805,1.126),55),
         'outlet':((2.399,2.17,.805),45),'pair':((2.016,3.055,.377),62),
         'door':((1.78,2.92,1.39),38),'switch':((1.586,.569,1.306),50),
         'west':((.846,1.017,.59),55)}
for item in json.loads((here/'details.json').read_text())['items']:
    for photo in item['photos']:
        filename = photo["file"]
        pos, lens = views[Path(filename).stem]
        cam.location, cam.data.lens = pos, lens
        cam.rotation_euler = (Vector(item['at_mm'])/1000 - Vector(pos)).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(out / filename)
        bpy.ops.render.render(write_still=True)
