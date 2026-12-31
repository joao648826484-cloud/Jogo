import bpy
import math
import random
import os
from mathutils import Vector

random.seed(11)

TEST_FRAMES = os.environ.get("METEOR_TEST_FRAMES", "")
OUT_DIR = os.environ.get("METEOR_OUT", "/workspace/meteor/frames_rua")
RES_X = int(os.environ.get("METEOR_RES_X", "960"))
RES_Y = int(os.environ.get("METEOR_RES_Y", "540"))
SAMPLES = int(os.environ.get("METEOR_SAMPLES", "4"))

FPS = 24
F_START = 1
F_IMPACT = 120
F_END = 168

os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start = F_START
scene.frame_end = F_END
scene.render.resolution_x = RES_X
scene.render.resolution_y = RES_Y
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(OUT_DIR, "f_")
scene.render.film_transparent = False
scene.render.engine = 'BLENDER_EEVEE_NEXT'
try:
    scene.eevee.taa_render_samples = SAMPLES
except Exception:
    pass


def set_blended(mat):
    for attr, val in [("surface_render_method", 'BLENDED'), ("blend_method", 'BLEND'),
                      ("show_transparent_back", False)]:
        try:
            setattr(mat, attr, val)
        except Exception:
            pass


def new_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return mat, nt, out


def ramp(nt, stops):
    node = nt.nodes.new('ShaderNodeValToRGB')
    cr = node.color_ramp
    while len(cr.elements) > 2:
        cr.elements.remove(cr.elements[-1])
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = stops[0][1]
    cr.elements[1].position = stops[-1][0]
    cr.elements[1].color = stops[-1][1]
    for pos, col in stops[1:-1]:
        el = cr.elements.new(pos)
        el.color = col
    return node


def simple_mat(name, color, rough=0.9, emission=None, em_strength=0.0):
    m, nt, out = new_mat(name)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Roughness'].default_value = rough
    if emission:
        bsdf.inputs['Emission Color'].default_value = emission
        bsdf.inputs['Emission Strength'].default_value = em_strength
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


# ---------- ceu noturno com estrelas ----------
world = bpy.data.worlds.new("Noite")
scene.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
wout = wn.nodes.new('ShaderNodeOutputWorld')
bg = wn.nodes.new('ShaderNodeBackground')
bg.inputs['Color'].default_value = (0.003, 0.005, 0.014, 1)
bg.inputs['Strength'].default_value = 1.0


def star_layer(scale, radius, brightness):
    vor = wn.nodes.new('ShaderNodeTexVoronoi')
    vor.voronoi_dimensions = '3D'
    vor.feature = 'F1'
    vor.inputs['Scale'].default_value = scale
    cr = ramp(wn, [
        (0.0, (brightness, brightness, brightness * 1.05, 1)),
        (radius * 0.6, (brightness, brightness, brightness * 1.05, 1)),
        (radius, (0, 0, 0, 1)),
        (1.0, (0, 0, 0, 1)),
    ])
    wn.links.new(vor.outputs['Distance'], cr.inputs['Fac'])
    return cr


# estrelas so acima do horizonte: mascara pelo Z da direcao
tcw = wn.nodes.new('ShaderNodeTexCoord')
sepw = wn.nodes.new('ShaderNodeSeparateXYZ')
wn.links.new(tcw.outputs['Generated'], sepw.inputs['Vector'])
s1 = star_layer(42.0, 0.042, 0.9)
s2 = star_layer(110.0, 0.038, 0.4)
add = wn.nodes.new('ShaderNodeMixRGB')
add.blend_type = 'ADD'
add.inputs[0].default_value = 1.0
wn.links.new(s1.outputs['Color'], add.inputs[1])
wn.links.new(s2.outputs['Color'], add.inputs[2])
# mascara: estrelas so com direcao z > 0.05
mask = ramp(wn, [(0.0, (0, 0, 0, 1)), (0.52, (0, 0, 0, 1)), (0.60, (1, 1, 1, 1)), (1.0, (1, 1, 1, 1))])
wn.links.new(sepw.outputs['Z'], mask.inputs['Fac'])
mult = wn.nodes.new('ShaderNodeMixRGB')
mult.blend_type = 'MULTIPLY'
mult.inputs[0].default_value = 1.0
wn.links.new(add.outputs['Color'], mult.inputs[1])
wn.links.new(mask.outputs['Color'], mult.inputs[2])
# adiciona cor base do ceu
based = wn.nodes.new('ShaderNodeMixRGB')
based.blend_type = 'ADD'
based.inputs[0].default_value = 1.0
based.inputs[1].default_value = (0.003, 0.005, 0.014, 1)
wn.links.new(mult.outputs['Color'], based.inputs[2])
wn.links.new(based.outputs['Color'], bg.inputs['Color'])
wn.links.new(bg.outputs['Background'], wout.inputs['Surface'])

# ---------- asfalto da rua ----------
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 95, 0))
road = bpy.context.object
road.name = "Rua"
road.scale = (12, 250, 1)
m, nt, out = new_mat("Asfalto")
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 0.88
tc = nt.nodes.new('ShaderNodeTexCoord')
noise = nt.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 45.0
noise.inputs['Detail'].default_value = 6.0
nt.links.new(tc.outputs['Generated'], noise.inputs['Vector'])
acol = ramp(nt, [
    (0.0, (0.020, 0.020, 0.022, 1)),
    (0.5, (0.035, 0.035, 0.038, 1)),
    (1.0, (0.055, 0.055, 0.058, 1)),
])
nt.links.new(noise.outputs['Fac'], acol.inputs['Fac'])
# faixas: duas brancas laterais e amarela central, via Generated X
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
# Generated x de 0..1 ao longo da largura de 12m; faixas a x=0.18,0.82 (brancas) e 0.5 (amarela)
def stripe(center, width):
    sub = nt.nodes.new('ShaderNodeMath')
    sub.operation = 'SUBTRACT'
    sub.inputs[1].default_value = center
    nt.links.new(sep.outputs['X'], sub.inputs[0])
    ab = nt.nodes.new('ShaderNodeMath')
    ab.operation = 'ABSOLUTE'
    nt.links.new(sub.outputs[0], ab.inputs[0])
    lt = nt.nodes.new('ShaderNodeMath')
    lt.operation = 'LESS_THAN'
    lt.inputs[1].default_value = width
    nt.links.new(ab.outputs[0], lt.inputs[0])
    return lt
s1 = stripe(0.22, 0.012)
s2 = stripe(0.78, 0.012)
s3 = stripe(0.50, 0.010)
max12 = nt.nodes.new('ShaderNodeMath')
max12.operation = 'MAXIMUM'
nt.links.new(s1.outputs[0], max12.inputs[0])
nt.links.new(s2.outputs[0], max12.inputs[1])
maxf = nt.nodes.new('ShaderNodeMath')
maxf.operation = 'MAXIMUM'
nt.links.new(max12.outputs[0], maxf.inputs[0])
nt.links.new(s3.outputs[0], maxf.inputs[1])
mixf = nt.nodes.new('ShaderNodeMixRGB')
mixf.inputs[2].default_value = (0.65, 0.62, 0.50, 1)
nt.links.new(maxf.outputs[0], mixf.inputs[0])
nt.links.new(acol.outputs['Color'], mixf.inputs[1])
nt.links.new(mixf.outputs['Color'], bsdf.inputs['Base Color'])
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.15
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
road.data.materials.append(m)

# ---------- calcadas ----------
walk_mat = simple_mat("Calcada", (0.14, 0.14, 0.135, 1), 0.95)
for side in (-1, 1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 7.5, 95, 0.075))
    w = bpy.context.object
    w.name = "Calcada"
    w.scale = (3, 250, 0.15)
    w.data.materials.append(walk_mat)

# ---------- predios com janelas ----------
lit_verts, lit_faces = [], []
dark_verts, dark_faces = [], []
building_mat = simple_mat("Predio", (0.045, 0.048, 0.055, 1), 0.92)
BLDG_X = 9.0
y = -20.0
buildings = []
while y < 210:
    depth_y = random.uniform(10, 17)
    height = random.uniform(9, 34)
    for side in (-1, 1):
        h = height * random.uniform(0.75, 1.25)
        x_center = side * (BLDG_X + 6.0)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x_center, y + depth_y / 2, h / 2))
        b = bpy.context.object
        b.name = "Predio"
        b.scale = (12, depth_y, h)
        b.data.materials.append(building_mat)
        # janelas na face da rua (x = side*BLDG_X)
        x_face = side * BLDG_X
        cols = max(1, int(depth_y // 2.3))
        rows = max(1, int((h - 3) // 2.9))
        for c in range(cols):
            for r in range(rows):
                y0 = y + 1.15 + c * 2.3
                z0 = 2.2 + r * 2.9
                if z0 + 1.5 > h - 0.5:
                    continue
                x = x_face - side * 0.03
                quad = [(x, y0, z0), (x, y0 + 1.1, z0), (x, y0 + 1.1, z0 + 1.5), (x, y0, z0 + 1.5)]
                if random.random() < 0.38:
                    base = len(lit_verts)
                    lit_verts.extend(quad)
                    lit_faces.append((base, base + 1, base + 2, base + 3))
                else:
                    base = len(dark_verts)
                    dark_verts.extend(quad)
                    dark_faces.append((base, base + 1, base + 2, base + 3))
    y += depth_y + random.uniform(0.5, 2.0)
    buildings.append(y)

mesh_lit = bpy.data.meshes.new("JanelasAcesas")
mesh_lit.from_pydata(lit_verts, [], lit_faces)
mesh_lit.update()
obj_lit = bpy.data.objects.new("JanelasAcesas", mesh_lit)
scene.collection.objects.link(obj_lit)
mat_lit = simple_mat("JanelaAcesa", (0.9, 0.75, 0.45, 1), 0.6, emission=(1.0, 0.62, 0.28, 1), em_strength=1.1)
obj_lit.data.materials.append(mat_lit)

mesh_dark = bpy.data.meshes.new("JanelasApagadas")
mesh_dark.from_pydata(dark_verts, [], dark_faces)
mesh_dark.update()
obj_dark = bpy.data.objects.new("JanelasApagadas", mesh_dark)
scene.collection.objects.link(obj_dark)
mat_dark = simple_mat("JanelaApagada", (0.015, 0.02, 0.03, 1), 0.25)
obj_dark.data.materials.append(mat_dark)

# ---------- postes de luz ----------
pole_mat = simple_mat("Poste", (0.03, 0.03, 0.035, 1), 0.7)
lamp_mat = simple_mat("Lampada", (1, 0.8, 0.5, 1), 0.4, emission=(1.0, 0.65, 0.30, 1), em_strength=6.0)
for i, ly in enumerate(range(0, 200, 28)):
    for side in (-1, 1):
        x = side * 6.6
        bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=7, location=(x, ly, 3.5))
        pole = bpy.context.object
        pole.data.materials.append(pole_mat)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.28, location=(x - side * 0.5, ly, 7.0))
        lamp = bpy.context.object
        lamp.data.materials.append(lamp_mat)
        if i % 2 == 0 and side == 1 or (i % 2 == 1 and side == -1):
            ld = bpy.data.lights.new("LuzRua", type='POINT')
            ld.energy = 900
            ld.color = (1.0, 0.62, 0.28)
            ld.shadow_soft_size = 0.6
            try:
                ld.use_shadow = False
            except Exception:
                pass
            lo = bpy.data.objects.new("LuzRua", ld)
            scene.collection.objects.link(lo)
            lo.location = (x - side * 0.5, ly, 6.6)

# ---------- carros estacionados ----------
car_colors = [(0.25, 0.03, 0.03, 1), (0.03, 0.05, 0.20, 1), (0.10, 0.10, 0.11, 1),
              (0.20, 0.20, 0.22, 1), (0.05, 0.12, 0.06, 1)]
for i, cy in enumerate([8, 24, 47, 71, 96, 128, 155]):
    side = -1 if i % 2 == 0 else 1
    x = side * 4.6
    body_mat = simple_mat("Carro_%d" % i, car_colors[i % len(car_colors)], 0.35)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, cy, 0.65))
    body = bpy.context.object
    body.scale = (1.9, 4.3, 0.9)
    body.data.materials.append(body_mat)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, cy - 0.2, 1.35))
    cab = bpy.context.object
    cab.scale = (1.7, 2.2, 0.65)
    glass_mat = simple_mat("Vidro_%d" % i, (0.02, 0.03, 0.04, 1), 0.15)
    cab.data.materials.append(glass_mat)

# ---------- luar (direcional fraco) ----------
ld = bpy.data.lights.new("Luar", type='SUN')
ld.energy = 0.12
ld.color = (0.55, 0.65, 1.0)
try:
    ld.use_shadow = False
except Exception:
    pass
moon = bpy.data.objects.new("Luar", ld)
scene.collection.objects.link(moon)
moon.rotation_euler = (math.radians(65), math.radians(10), math.radians(20))

# ---------- camera ----------
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 28
cam_data.clip_end = 3000
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
target = bpy.data.objects.new("AlvoCamera", None)
scene.collection.objects.link(target)
target.location = (0, 40, 7)
con = cam.constraints.new(type='TRACK_TO')
con.target = target
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
CAM_BASE = Vector((0, -14, 2.8))
cam.location = CAM_BASE

# ---------- trajetoria do meteoro ----------
tan_h = cam_data.sensor_width / (2 * cam_data.lens)
tan_v = tan_h * RES_Y / RES_X


def ndc_to_world(nx, ny, depth, frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    x_cam = (nx * 2 - 1) * tan_h * depth
    y_cam = (ny * 2 - 1) * tan_v * depth
    return cam.matrix_world @ Vector((x_cam, y_cam, -depth))


P_HIT = Vector((0.8, 26, 0.25))
P_START = ndc_to_world(0.53, 1.06, 300.0, F_START)
D = (P_HIT - P_START).normalized()
print("P_START:", tuple(round(v, 1) for v in P_START), "P_HIT:", tuple(P_HIT),
      "DIST:", round((P_HIT - P_START).length, 1))

positions = {}
for f in range(F_START, F_IMPACT + 1):
    u = (f - F_START) / (F_IMPACT - F_START)
    s = u ** 1.7
    positions[f] = P_START + (P_HIT - P_START) * s
positions[F_IMPACT] = P_HIT.copy()

# rocha
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.6, location=positions[F_START])
rock = bpy.context.object
rock.name = "Meteoro"
for p in rock.data.polygons:
    p.use_smooth = True
tex_rock = bpy.data.textures.new("RochaNoise", type='CLOUDS')
tex_rock.noise_scale = 0.55
disp = rock.modifiers.new("Desloc", 'DISPLACE')
disp.texture = tex_rock
disp.strength = 0.55

mat_r, nt, out = new_mat("RochaQuente")
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Base Color'].default_value = (0.08, 0.06, 0.05, 1)
bsdf.inputs['Roughness'].default_value = 0.95
bsdf.inputs['Emission Color'].default_value = (1.0, 0.32, 0.05, 1)
geo = nt.nodes.new('ShaderNodeNewGeometry')
dot = nt.nodes.new('ShaderNodeVectorMath')
dot.operation = 'DOT_PRODUCT'
dot.inputs[1].default_value = D
nt.links.new(geo.outputs['True Normal'], dot.inputs[0])
heat = ramp(nt, [
    (0.0, (0, 0, 0, 1)),
    (0.15, (0.05, 0.05, 0.05, 1)),
    (0.65, (1, 1, 1, 1)),
    (1.0, (1, 1, 1, 1)),
])
nt.links.new(dot.outputs['Value'], heat.inputs['Fac'])
strength = nt.nodes.new('ShaderNodeMath')
strength.operation = 'MULTIPLY'
strength.inputs[1].default_value = 9.0
nt.links.new(heat.outputs['Color'], strength.inputs[0])
nt.links.new(strength.outputs[0], bsdf.inputs['Emission Strength'])
nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
rock.data.materials.append(mat_r)


def make_tail(name, r1, r2, depth, col_near, col_far, alpha_near, alpha_far, strength_e):
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r1, radius2=r2, depth=depth,
                                    location=positions[F_START] - D * (depth / 2 - 2.0))
    cone = bpy.context.object
    cone.name = name
    cone.rotation_mode = 'QUATERNION'
    cone.rotation_quaternion = (-D).to_track_quat('Z', 'Y')
    m, nt, out = new_mat(name + "Mat")
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    emis = nt.nodes.new('ShaderNodeEmission')
    emis.inputs['Strength'].default_value = strength_e
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    cr = ramp(nt, [
        (0.0, (col_near[0], col_near[1], col_near[2], alpha_near)),
        (0.25, (col_near[0], col_near[1], col_near[2], alpha_near * 0.55)),
        (0.65, (col_far[0], col_far[1], col_far[2], alpha_far)),
        (1.0, (col_far[0], col_far[1], col_far[2], 0.0)),
    ])
    nt.links.new(sep.outputs['Z'], cr.inputs['Fac'])
    # ruido para quebrar a forma geometrica da cauda
    cn = nt.nodes.new('ShaderNodeTexNoise')
    cn.inputs['Scale'].default_value = 7.0
    cn.inputs['Detail'].default_value = 5.0
    nt.links.new(tc.outputs['Generated'], cn.inputs['Vector'])
    nmix = nt.nodes.new('ShaderNodeMixRGB')
    nmix.blend_type = 'MULTIPLY'
    nmix.inputs[0].default_value = 1.0
    nt.links.new(cr.outputs['Color'], nmix.inputs[1])
    nt.links.new(cn.outputs['Color'], nmix.inputs[2])
    mixs = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(nmix.outputs['Color'], mixs.inputs[0])
    nt.links.new(transp.outputs['BSDF'], mixs.inputs[1])
    nt.links.new(cr.outputs['Color'], emis.inputs['Color'])
    nt.links.new(emis.outputs['Emission'], mixs.inputs[2])
    nt.links.new(mixs.outputs['Shader'], out.inputs['Surface'])
    set_blended(m)
    cone.data.materials.append(m)
    return cone


tail1 = make_tail("CaudaPlasma", 2.0, 0.2, 30, (1.0, 0.65, 0.20), (0.8, 0.15, 0.02), 0.60, 0.25, 3.0)
tail2 = make_tail("CaudaHalo", 3.4, 0.5, 42, (1.0, 0.35, 0.08), (0.5, 0.05, 0.01), 0.22, 0.08, 1.6)
tails = [(tail1, 30), (tail2, 42)]

for f in range(F_START, F_IMPACT + 1):
    p = positions[f]
    rock.location = p
    rock.keyframe_insert(data_path="location", frame=f)
    for cone, depth in tails:
        cone.location = p - D * (depth / 2 - 2.0)
        cone.keyframe_insert(data_path="location", frame=f)
for obj in [rock, tail1, tail2]:
    obj.scale = (1, 1, 1)
    obj.keyframe_insert(data_path="scale", frame=F_IMPACT - 1)
    obj.scale = (0.001, 0.001, 0.001)
    obj.keyframe_insert(data_path="scale", frame=F_IMPACT)

# ---------- impacto na rua ----------
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16, location=P_HIT + Vector((0, 0, 1.5)))
flash = bpy.context.object
flash.name = "Flash"
m, nt, out = new_mat("FlashMat")
emis = nt.nodes.new('ShaderNodeEmission')
emis.inputs['Color'].default_value = (1.0, 0.95, 0.80, 1)
emis.inputs['Strength'].default_value = 60.0
nt.links.new(emis.outputs['Emission'], out.inputs['Surface'])
flash.data.materials.append(m)
for f, s in [(F_IMPACT - 1, 0.001), (F_IMPACT, 4.0), (F_IMPACT + 1, 7.0),
             (F_IMPACT + 2, 4.0), (F_IMPACT + 3, 0.001)]:
    flash.scale = (s, s, s)
    flash.keyframe_insert(data_path="scale", frame=f)

# luz do impacto: pico e depois fogo continuo com flicker
ld = bpy.data.lights.new("LuzImpacto", type='POINT')
ld.color = (1.0, 0.62, 0.30)
ld.shadow_soft_size = 2.0
try:
    ld.use_shadow = False
except Exception:
    pass
lo = bpy.data.objects.new("LuzImpacto", ld)
scene.collection.objects.link(lo)
lo.location = P_HIT + Vector((0, 0, 3))
energy_keys = [(F_IMPACT - 1, 0.0), (F_IMPACT, 1.2e5), (F_IMPACT + 1, 7.0e4),
               (F_IMPACT + 3, 3.5e4), (F_IMPACT + 8, 2.2e4)]
for f in range(F_IMPACT + 8, F_END + 1, 3):
    energy_keys.append((f, random.uniform(1.5e4, 2.8e4)))
for f, e in energy_keys:
    ld.energy = e
    ld.keyframe_insert(data_path="energy", frame=f)

# bola de fogo
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1, location=P_HIT + Vector((0, 0, 1.8)))
fire = bpy.context.object
fire.name = "BolaDeFogo"
for p in fire.data.polygons:
    p.use_smooth = True
tex_fire = bpy.data.textures.new("FogoNoise", type='CLOUDS')
tex_fire.noise_scale = 0.45
disp = fire.modifiers.new("Desloc", 'DISPLACE')
disp.texture = tex_fire
disp.strength = 0.65
m, nt, out = new_mat("FogoMat")
emis = nt.nodes.new('ShaderNodeEmission')
fn = nt.nodes.new('ShaderNodeTexNoise')
fn.inputs['Scale'].default_value = 6.0
fn.inputs['Detail'].default_value = 6.0
tc = nt.nodes.new('ShaderNodeTexCoord')
nt.links.new(tc.outputs['Generated'], fn.inputs['Vector'])
fcol = ramp(nt, [
    (0.0, (0.35, 0.02, 0.0, 1)),
    (0.45, (0.95, 0.15, 0.01, 1)),
    (0.70, (1.0, 0.45, 0.05, 1)),
    (1.0, (1.0, 0.75, 0.30, 1)),
])
nt.links.new(fn.outputs['Fac'], fcol.inputs['Fac'])
nt.links.new(fcol.outputs['Color'], emis.inputs['Color'])
emis.inputs['Strength'].default_value = 1.2
nt.links.new(emis.outputs['Emission'], out.inputs['Surface'])
fire.data.materials.append(m)
for f, s in [(F_IMPACT - 1, 0.001), (F_IMPACT, 1.2), (F_IMPACT + 8, 5.0),
             (F_IMPACT + 18, 6.5), (F_END, 7.5)]:
    fire.scale = (s, s, s)
    fire.keyframe_insert(data_path="scale", frame=f)

# fumaca
smoke_mat, nt, out = new_mat("FumacaMat")
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Base Color'].default_value = (0.16, 0.14, 0.12, 1)
bsdf.inputs['Roughness'].default_value = 1.0
bsdf.inputs['Alpha'].default_value = 0.5
bsdf.inputs['Emission Color'].default_value = (0.5, 0.15, 0.05, 1)
bsdf.inputs['Emission Strength'].default_value = 1.0
nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
set_blended(smoke_mat)
for i in range(12):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=P_HIT)
    puff = bpy.context.object
    puff.name = "Fumaca_%d" % i
    for p in puff.data.polygons:
        p.use_smooth = True
    ang = random.uniform(0, math.tau)
    rad = random.uniform(0.5, 4.0)
    off = Vector((math.cos(ang) * rad, math.sin(ang) * rad, random.uniform(0.5, 2.0)))
    start = P_HIT + off
    end = start + Vector((off.x * 0.8, off.y * 0.8, random.uniform(5, 11)))
    s0 = random.uniform(0.3, 0.6)
    s1 = random.uniform(2.5, 5.0)
    for f, loc, s in [(F_IMPACT + 3, start, s0), (F_END, end, s1)]:
        puff.location = loc
        puff.scale = (s, s, s)
        puff.keyframe_insert(data_path="location", frame=f)
        puff.keyframe_insert(data_path="scale", frame=f)
    puff.data.materials.append(smoke_mat)

# tremor de camera
for f in range(F_IMPACT, F_IMPACT + 20):
    u = (f - F_IMPACT) / 20.0
    mag = 0.22 * (1 - u) ** 2
    cam.location = CAM_BASE + Vector((random.uniform(-mag, mag), random.uniform(-mag, mag),
                                      random.uniform(-mag, mag) * 0.6))
    cam.keyframe_insert(data_path="location", frame=f)

# ---------- compositor: glow ----------
scene.use_nodes = True
nt = scene.node_tree
nt.nodes.clear()
rl = nt.nodes.new('CompositorNodeRLayers')
glare = nt.nodes.new('CompositorNodeGlare')
glare.glare_type = 'FOG_GLOW'
glare.quality = 'HIGH'
glare.threshold = 1.1
glare.size = 8
comp = nt.nodes.new('CompositorNodeComposite')
nt.links.new(rl.outputs['Image'], glare.inputs['Image'])
nt.links.new(glare.outputs['Image'], comp.inputs['Image'])

# ---------- render ----------
if TEST_FRAMES:
    for f in [int(x) for x in TEST_FRAMES.split(",")]:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(OUT_DIR, "test_%04d.png" % f)
        bpy.ops.render.render(write_still=True)
        print("TEST_RENDER_DONE", f)
else:
    bpy.ops.render.render(animation=True)
    print("ANIMATION_DONE")
