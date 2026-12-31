import bpy
import math
import random
import os
from mathutils import Vector

random.seed(42)

ENGINE = os.environ.get("METEOR_ENGINE", "eevee")
TEST_FRAMES = os.environ.get("METEOR_TEST_FRAMES", "")
OUT_DIR = os.environ.get("METEOR_OUT", "/workspace/meteor/frames")
RES_X = int(os.environ.get("METEOR_RES_X", "960"))
RES_Y = int(os.environ.get("METEOR_RES_Y", "540"))
SAMPLES = int(os.environ.get("METEOR_SAMPLES", "8"))
CLOUDS = os.environ.get("METEOR_CLOUDS", "1") == "1"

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

if ENGINE == "cycles":
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.device = 'CPU'
else:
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


# ---------- mundo: estrelas (voronoi points) ----------
world = bpy.data.worlds.new("Espaco")
scene.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
wout = wn.nodes.new('ShaderNodeOutputWorld')
bg = wn.nodes.new('ShaderNodeBackground')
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


s1 = star_layer(42.0, 0.042, 1.0)
s2 = star_layer(110.0, 0.038, 0.45)
add = wn.nodes.new('ShaderNodeMixRGB')
add.blend_type = 'ADD'
add.inputs[0].default_value = 1.0
wn.links.new(s1.outputs['Color'], add.inputs[1])
wn.links.new(s2.outputs['Color'], add.inputs[2])
wn.links.new(add.outputs['Color'], bg.inputs['Color'])
wn.links.new(bg.outputs['Background'], wout.inputs['Surface'])

# ---------- Terra (ico sphere: sem costura) ----------
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=60, location=(0, 0, 0))
earth = bpy.context.object
earth.name = "Terra"
for p in earth.data.polygons:
    p.use_smooth = True

mat, nt, out = new_mat("SuperficieTerra")
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 0.8
tex = nt.nodes.new('ShaderNodeTexCoord')
n1 = nt.nodes.new('ShaderNodeTexNoise')
n1.inputs['Scale'].default_value = 3.2
n1.inputs['Detail'].default_value = 12.0
n1.inputs['Roughness'].default_value = 0.68
nt.links.new(tex.outputs['Generated'], n1.inputs['Vector'])
n1b = nt.nodes.new('ShaderNodeTexNoise')
n1b.inputs['Scale'].default_value = 14.0
n1b.inputs['Detail'].default_value = 6.0
nt.links.new(tex.outputs['Generated'], n1b.inputs['Vector'])
mixn = nt.nodes.new('ShaderNodeMixRGB')
mixn.blend_type = 'MIX'
mixn.inputs[0].default_value = 0.22
nt.links.new(n1.outputs['Fac'], mixn.inputs[1])
nt.links.new(n1b.outputs['Fac'], mixn.inputs[2])
continents = ramp(nt, [
    (0.0, (0.002, 0.008, 0.030, 1)),
    (0.44, (0.003, 0.014, 0.050, 1)),
    (0.50, (0.005, 0.028, 0.090, 1)),
    (0.535, (0.012, 0.055, 0.110, 1)),
    (0.555, (0.025, 0.065, 0.018, 1)),
    (0.62, (0.050, 0.095, 0.025, 1)),
    (0.70, (0.110, 0.085, 0.035, 1)),
    (0.82, (0.230, 0.180, 0.100, 1)),
    (1.0, (0.160, 0.140, 0.110, 1)),
])
nt.links.new(mixn.outputs['Color'], continents.inputs['Fac'])
# polos: neve apenas acima de ~66 graus
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
nt.links.new(tex.outputs['Generated'], sep.inputs['Vector'])
absn = nt.nodes.new('ShaderNodeMath')
absn.operation = 'ABSOLUTE'
nt.links.new(sep.outputs['Z'], absn.inputs[0])
sub = nt.nodes.new('ShaderNodeMath')
sub.operation = 'SUBTRACT'
sub.inputs[1].default_value = 0.5
nt.links.new(absn.outputs[0], sub.inputs[0])
mul = nt.nodes.new('ShaderNodeMath')
mul.operation = 'MULTIPLY'
mul.inputs[1].default_value = 2.0
nt.links.new(sub.outputs[0], mul.inputs[0])
pole_ramp = ramp(nt, [
    (0.0, (0, 0, 0, 1)),
    (0.86, (0, 0, 0, 1)),
    (0.95, (1, 1, 1, 1)),
    (1.0, (1, 1, 1, 1)),
])
nt.links.new(mul.outputs[0], pole_ramp.inputs['Fac'])
mix_pol = nt.nodes.new('ShaderNodeMixRGB')
mix_pol.inputs[2].default_value = (0.90, 0.93, 0.97, 1)
nt.links.new(pole_ramp.outputs['Color'], mix_pol.inputs[0])
nt.links.new(continents.outputs['Color'], mix_pol.inputs[1])
# nuvens procedurais no proprio shader (sem custo geometrico)
cn = nt.nodes.new('ShaderNodeTexNoise')
cn.inputs['Scale'].default_value = 5.5
cn.inputs['Detail'].default_value = 10.0
cn.inputs['Roughness'].default_value = 0.62
nt.links.new(tex.outputs['Generated'], cn.inputs['Vector'])
ccol = ramp(nt, [
    (0.0, (0, 0, 0, 1)),
    (0.50, (0, 0, 0, 1)),
    (0.60, (0.35, 0.35, 0.35, 1)),
    (0.72, (0.85, 0.85, 0.85, 1)),
    (1.0, (0.95, 0.95, 0.95, 1)),
])
nt.links.new(cn.outputs['Fac'], ccol.inputs['Fac'])
mix_cloud = nt.nodes.new('ShaderNodeMixRGB')
mix_cloud.inputs[2].default_value = (0.82, 0.85, 0.90, 1)
nt.links.new(ccol.outputs['Color'], mix_cloud.inputs[0])
nt.links.new(mix_pol.outputs['Color'], mix_cloud.inputs[1])
nt.links.new(mix_cloud.outputs['Color'], bsdf.inputs['Base Color'])
n2 = nt.nodes.new('ShaderNodeTexNoise')
n2.inputs['Scale'].default_value = 65.0
n2.inputs['Detail'].default_value = 5.0
nt.links.new(tex.outputs['Generated'], n2.inputs['Vector'])
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.10
nt.links.new(n2.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
earth.data.materials.append(mat)

# ---------- nuvens ----------
if CLOUDS:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=60.7, location=(0, 0, 0))
    cloud = bpy.context.object
    cloud.name = "Nuvens"
    for p in cloud.data.polygons:
        p.use_smooth = True
    m, nt, out = new_mat("NuvensMat")
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.95, 0.96, 0.98, 1)
    bsdf.inputs['Roughness'].default_value = 1.0
    tc = nt.nodes.new('ShaderNodeTexCoord')
    cn = nt.nodes.new('ShaderNodeTexNoise')
    cn.inputs['Scale'].default_value = 5.0
    cn.inputs['Detail'].default_value = 10.0
    cn.inputs['Roughness'].default_value = 0.65
    nt.links.new(tc.outputs['Generated'], cn.inputs['Vector'])
    ccol = ramp(nt, [
        (0.0, (0, 0, 0, 1)),
        (0.52, (0, 0, 0, 1)),
        (0.66, (0.55, 0.55, 0.55, 1)),
        (0.78, (1, 1, 1, 1)),
        (1.0, (1, 1, 1, 1)),
    ])
    nt.links.new(cn.outputs['Fac'], ccol.inputs['Fac'])
    mixs = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(ccol.outputs['Color'], mixs.inputs[0])
    nt.links.new(transp.outputs['BSDF'], mixs.inputs[1])
    nt.links.new(bsdf.outputs['BSDF'], mixs.inputs[2])
    nt.links.new(mixs.outputs['Shader'], out.inputs['Surface'])
    set_blended(m)
    cloud.data.materials.append(m)

# ---------- atmosfera ----------
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=62.5, location=(0, 0, 0))
atmo = bpy.context.object
atmo.name = "Atmosfera"
for p in atmo.data.polygons:
    p.use_smooth = True
mat_a, nt, out = new_mat("AtmosferaMat")
transp = nt.nodes.new('ShaderNodeBsdfTransparent')
emis = nt.nodes.new('ShaderNodeEmission')
emis.inputs['Color'].default_value = (0.25, 0.45, 1.0, 1)
emis.inputs['Strength'].default_value = 1.6
lw = nt.nodes.new('ShaderNodeLayerWeight')
lw.inputs['Blend'].default_value = 0.4
edge = ramp(nt, [
    (0.0, (0, 0, 0, 1)),
    (0.35, (0, 0, 0, 1)),
    (0.85, (0.30, 0.30, 0.30, 1)),
    (1.0, (1, 1, 1, 1)),
])
nt.links.new(lw.outputs['Facing'], edge.inputs['Fac'])
mixs = nt.nodes.new('ShaderNodeMixShader')
nt.links.new(edge.outputs['Color'], mixs.inputs[0])
nt.links.new(transp.outputs['BSDF'], mixs.inputs[1])
nt.links.new(emis.outputs['Emission'], mixs.inputs[2])
nt.links.new(mixs.outputs['Shader'], out.inputs['Surface'])
set_blended(mat_a)
atmo.data.materials.append(mat_a)

# ---------- Sol (sem shadow: performance) ----------
light_data = bpy.data.lights.new("Sol", type='SUN')
light_data.energy = 2.4
light_data.color = (1.0, 0.95, 0.85)
light_data.angle = 0.03
try:
    light_data.use_shadow = False
except Exception:
    pass
sun = bpy.data.objects.new("Sol", light_data)
scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(58), math.radians(-15), math.radians(-30))

# ---------- camera ----------
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 35
cam_data.clip_end = 4000
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
target = bpy.data.objects.new("AlvoCamera", None)
scene.collection.objects.link(target)
target.location = (0, 0, 12)
con = cam.constraints.new(type='TRACK_TO')
con.target = target
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
CAM_START = Vector((0, -300, 111))
CAM_END = Vector((0, -267, 99))
cam.location = CAM_START
cam.keyframe_insert(data_path="location", frame=F_START)
cam.location = CAM_END
cam.keyframe_insert(data_path="location", frame=F_IMPACT)

# ---------- trajetoria do meteoro ----------
from bpy_extras.object_utils import world_to_camera_view
Fwd = (target.location - CAM_START).normalized()
Right = Fwd.cross(Vector((0, 0, 1))).normalized()
Up = Right.cross(Fwd).normalized()
# impacto na parte superior do disco visivel
N_HIT = (Up * 0.80 - Fwd * 0.60).normalized()
P_HIT = N_HIT * 60.0

tan_h = cam_data.sensor_width / (2 * cam_data.lens)
tan_v = tan_h * RES_Y / RES_X


def ndc_to_world(nx, ny, depth, frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    x_cam = (nx * 2 - 1) * tan_h * depth
    y_cam = (ny * 2 - 1) * tan_v * depth
    return cam.matrix_world @ Vector((x_cam, y_cam, -depth))


def segment_clear(a, b, min_r=59.5):
    for i in range(1, 200):
        t = i / 200.0
        if (a + (b - a) * t).length < min_r:
            return False
    return True


# escolher ponto inicial visivel no canto superior direito, com linha reta livre ate o impacto
P_START = None
for depth, ndc in [(460, (0.94, 1.02)), (400, (0.92, 0.98)), (340, (0.88, 0.94)),
                   (300, (0.85, 0.90)), (260, (0.85, 0.90))]:
    cand = ndc_to_world(ndc[0], ndc[1], depth, F_START)
    if segment_clear(cand, P_HIT):
        P_START = cand
        print("TRAJECTORY_OK depth", depth, "ndc", ndc)
        break
if P_START is None:
    P_START = ndc_to_world(0.85, 0.90, 240.0, F_START)
    print("TRAJECTORY_WARNING: using fallback start")

D = (P_HIT - P_START).normalized()
DIST = (P_HIT - P_START).length
print("P_START:", tuple(round(v, 1) for v in P_START), "P_HIT:", tuple(round(v, 1) for v in P_HIT),
      "DIST:", round(DIST, 1), "CLEAR:", segment_clear(P_START, P_HIT))

# movimento ao longo da reta, accelerando (ease-in)
positions = {}
for f in range(F_START, F_IMPACT + 1):
    u = (f - F_START) / (F_IMPACT - F_START)
    s = u ** 1.7
    positions[f] = P_START + (P_HIT - P_START) * s
positions[F_IMPACT] = P_HIT.copy()

# rocha
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=2.2, location=positions[F_START])
rock = bpy.context.object
rock.name = "Meteoro"
for p in rock.data.polygons:
    p.use_smooth = True
tex_rock = bpy.data.textures.new("RochaNoise", type='CLOUDS')
tex_rock.noise_scale = 0.55
tex_rock.noise_depth = 2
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


# cauda de plasma (cones)
def make_tail(name, r1, r2, depth, col_near, col_far, alpha_near, alpha_far, strength_e):
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r1, radius2=r2, depth=depth,
                                    location=positions[F_START] - D * (depth / 2 - 1.0))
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
    mixs = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(cr.outputs['Color'], mixs.inputs[0])
    nt.links.new(transp.outputs['BSDF'], mixs.inputs[1])
    nt.links.new(cr.outputs['Color'], emis.inputs['Color'])
    nt.links.new(emis.outputs['Emission'], mixs.inputs[2])
    nt.links.new(mixs.outputs['Shader'], out.inputs['Surface'])
    set_blended(m)
    cone.data.materials.append(m)
    return cone


tail1 = make_tail("CaudaPlasma", 2.6, 0.25, 40, (1.0, 0.65, 0.20), (0.8, 0.15, 0.02), 0.95, 0.35, 4.0)
tail2 = make_tail("CaudaHalo", 4.5, 0.6, 56, (1.0, 0.35, 0.08), (0.5, 0.05, 0.01), 0.35, 0.12, 2.0)
tails = [(tail1, 40), (tail2, 56)]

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

earth.rotation_euler = (0, 0, 0)
earth.keyframe_insert(data_path="rotation_euler", frame=F_START)
earth.rotation_euler = (0, 0, math.radians(4))
earth.keyframe_insert(data_path="rotation_euler", frame=F_END)

# ---------- impacto ----------
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16, location=P_HIT + N_HIT * 2)
flash = bpy.context.object
flash.name = "Flash"
m, nt, out = new_mat("FlashMat")
emis = nt.nodes.new('ShaderNodeEmission')
emis.inputs['Color'].default_value = (1.0, 0.95, 0.80, 1)
emis.inputs['Strength'].default_value = 60.0
nt.links.new(emis.outputs['Emission'], out.inputs['Surface'])
flash.data.materials.append(m)
for f, s in [(F_IMPACT - 1, 0.001), (F_IMPACT, 6.0), (F_IMPACT + 1, 10.0),
             (F_IMPACT + 2, 6.0), (F_IMPACT + 3, 0.001)]:
    flash.scale = (s, s, s)
    flash.keyframe_insert(data_path="scale", frame=f)

ld = bpy.data.lights.new("LuzImpacto", type='POINT')
ld.color = (1.0, 0.7, 0.4)
ld.shadow_soft_size = 4.0
try:
    ld.use_shadow = False
except Exception:
    pass
lo = bpy.data.objects.new("LuzImpacto", ld)
scene.collection.objects.link(lo)
lo.location = P_HIT + N_HIT * 6
for f, e in [(F_IMPACT - 1, 0.0), (F_IMPACT, 2.0e7), (F_IMPACT + 1, 8.0e6),
             (F_IMPACT + 3, 2.0e6), (F_IMPACT + 8, 0.0)]:
    ld.energy = e
    ld.keyframe_insert(data_path="energy", frame=f)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1, location=P_HIT + N_HIT * 3)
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
    (0.0, (0.25, 0.02, 0.0, 1)),
    (0.45, (0.9, 0.18, 0.02, 1)),
    (0.70, (1.0, 0.55, 0.10, 1)),
    (1.0, (1.0, 0.85, 0.45, 1)),
])
nt.links.new(fn.outputs['Fac'], fcol.inputs['Fac'])
nt.links.new(fcol.outputs['Color'], emis.inputs['Color'])
emis.inputs['Strength'].default_value = 3.0
nt.links.new(emis.outputs['Emission'], out.inputs['Surface'])
fire.data.materials.append(m)
for f, s in [(F_IMPACT - 1, 0.001), (F_IMPACT, 1.5), (F_IMPACT + 8, 9.0),
             (F_IMPACT + 18, 13.0), (F_END, 15.0)]:
    fire.scale = (s, s, s)
    fire.keyframe_insert(data_path="scale", frame=f)

smoke_mat, nt, out = new_mat("FumacaMat")
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Base Color'].default_value = (0.16, 0.14, 0.12, 1)
bsdf.inputs['Roughness'].default_value = 1.0
bsdf.inputs['Alpha'].default_value = 0.55
bsdf.inputs['Emission Color'].default_value = (0.5, 0.15, 0.05, 1)
bsdf.inputs['Emission Strength'].default_value = 1.2
nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
set_blended(smoke_mat)
tangent1 = N_HIT.cross(Vector((0, 0, 1))).normalized()
if tangent1.length < 0.1:
    tangent1 = N_HIT.cross(Vector((0, 1, 0))).normalized()
tangent2 = N_HIT.cross(tangent1).normalized()
for i in range(10):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=P_HIT)
    puff = bpy.context.object
    puff.name = "Fumaca_%d" % i
    for p in puff.data.polygons:
        p.use_smooth = True
    off = tangent1 * random.uniform(-9, 9) + tangent2 * random.uniform(-9, 9) + N_HIT * random.uniform(1, 4)
    start = P_HIT + off
    end = start + N_HIT * random.uniform(6, 14) + off * 0.6
    s0 = random.uniform(0.4, 0.8)
    s1 = random.uniform(7, 13)
    for f, loc, s in [(F_IMPACT + 3, start, s0), (F_END, end, s1)]:
        puff.location = loc
        puff.scale = (s, s, s)
        puff.keyframe_insert(data_path="location", frame=f)
        puff.keyframe_insert(data_path="scale", frame=f)
    puff.data.materials.append(smoke_mat)

# tremor de camera
for f in range(F_IMPACT, F_IMPACT + 18):
    u = (f - F_IMPACT) / 18.0
    mag = 1.6 * (1 - u) ** 2
    cam.location = CAM_END + Vector((random.uniform(-mag, mag), random.uniform(-mag, mag) * 0.4,
                                     random.uniform(-mag, mag)))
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
