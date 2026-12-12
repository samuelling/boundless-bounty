"""Build the Blender scene: crumpled, written-on paper towels heaped in a kraft bag against the found painting.
usage: python3 build.py <out.blend> <render.png|-> [samples] [res_x]
Writes pile.npz (wad transforms) for the splat stage."""
import bpy, bmesh, sys, os, math, random
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
out_blend, out_png = sys.argv[1], sys.argv[2]
samples = int(sys.argv[3]) if len(sys.argv) > 3 else 64
res_x = int(sys.argv[4]) if len(sys.argv) > 4 else 900
NX, NY = 96, 86
N_UNIQUE = 12
rng = random.Random(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection


def link(ob):
    col.objects.link(ob); return ob


def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def set_in(node, names, value):
    for nm in names:
        if nm in node.inputs:
            node.inputs[nm].default_value = value; return True
    return False


# ---------------------------------------------------------------- paper material
def paper_material(name, ink_img, ink_rgb):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = principled(mat); outn = next(n for n in N if n.type == 'OUTPUT_MATERIAL')
    uv = N.new('ShaderNodeTexCoord')
    img = N.new('ShaderNodeTexImage'); img.image = ink_img; img.extension = 'CLIP'
    L.new(uv.outputs['UV'], img.inputs['Vector'])
    # quilted emboss of the towel (two scales) -> bump, and it also breaks the ink up a little
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 0.89, 1.0)
    L.new(uv.outputs['UV'], mp.inputs['Vector'])
    vor = N.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 62.0
    L.new(mp.outputs['Vector'], vor.inputs['Vector'])
    noi = N.new('ShaderNodeTexNoise'); noi.inputs['Scale'].default_value = 260.0
    L.new(mp.outputs['Vector'], noi.inputs['Vector'])
    add = N.new('ShaderNodeMath'); add.operation = 'ADD'
    L.new(vor.outputs['Distance'], add.inputs[0])
    sc_n = N.new('ShaderNodeMath'); sc_n.operation = 'MULTIPLY'; sc_n.inputs[1].default_value = 0.35
    L.new(noi.outputs[0], sc_n.inputs[0]); L.new(sc_n.outputs[0], add.inputs[1])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.55; bump.inputs['Distance'].default_value = 0.0006
    L.new(add.outputs[0], bump.inputs['Height'])
    # ink: mask * (0.7..1 from emboss)
    ramp = N.new('ShaderNodeMapRange'); ramp.inputs['From Min'].default_value = 0.0; ramp.inputs['From Max'].default_value = 0.5
    ramp.inputs['To Min'].default_value = 1.0; ramp.inputs['To Max'].default_value = 0.62
    L.new(vor.outputs['Distance'], ramp.inputs['Value'])
    fac = N.new('ShaderNodeMath'); fac.operation = 'MULTIPLY'
    L.new(img.outputs['Color'], fac.inputs[0]); L.new(ramp.outputs[0], fac.inputs[1])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    sock(mix,'A_Color').default_value = (0.90, 0.90, 0.885, 1); sock(mix,'B_Color').default_value = (*ink_rgb, 1)
    L.new(fac.outputs[0], mix.inputs['Factor'])
    L.new(sock(mix,'Result_Color',True), bsdf.inputs['Base Color'])
    L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    set_in(bsdf, ['Roughness'], 0.92)
    set_in(bsdf, ['Specular IOR Level', 'Specular'], 0.15)
    set_in(bsdf, ['Sheen Weight', 'Sheen'], 0.25)
    # thin towel lets light through
    tr = N.new('ShaderNodeBsdfTranslucent'); L.new(sock(mix,'Result_Color',True), tr.inputs['Color']); L.new(bump.outputs['Normal'], tr.inputs['Normal'])
    ms = N.new('ShaderNodeMixShader'); ms.inputs[0].default_value = 0.22
    L.new(bsdf.outputs[0], ms.inputs[1]); L.new(tr.outputs[0], ms.inputs[2]); L.new(ms.outputs[0], outn.inputs['Surface'])
    return mat


def sock(node, ident, out=False):
    coll = node.outputs if out else node.inputs
    for k in coll:
        if k.identifier == ident:
            return k
    raise KeyError(ident)


def flat_material(name, rgb, rough=0.8):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    b = principled(mat); set_in(b, ['Base Color'], (*rgb, 1)); set_in(b, ['Roughness'], rough)
    set_in(b, ['Specular IOR Level', 'Specular'], 0.2)
    return mat


BLUE = (0.035, 0.07, 0.42); BLACK = (0.03, 0.03, 0.045)
ink_imgs = []
for i in range(N_UNIQUE):
    im = bpy.data.images.load(os.path.join(HERE, 'tex', f'ink_{i:02d}.png')); im.colorspace_settings.name = 'Non-Color'
    ink_imgs.append(im)
mats = {}
def get_paper_mat(i, ink):
    k = (i, ink)
    if k not in mats:
        mats[k] = paper_material(f"towel_{i:02d}_{'blue' if ink == 0 else 'black'}", ink_imgs[i], BLUE if ink == 0 else BLACK)
    return mats[k]


# ---------------------------------------------------------------- wad meshes
faces = np.array([(j * (NX + 1) + i, j * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i)
                  for j in range(NY) for i in range(NX)], np.int32)
uu, vv = np.meshgrid(np.linspace(0, 1, NX + 1), np.linspace(0, 1, NY + 1))
uvs = np.stack([uu.ravel(), vv.ravel()], 1).astype(np.float32)
wad_meshes, wad_r = [], []
for i in range(N_UNIQUE):
    co = np.fromfile(os.path.join(HERE, 'wads', f'wad_{i:02d}.f32'), np.float32).reshape(-1, 3)
    me = bpy.data.meshes.new(f"wad_{i:02d}")
    me.vertices.add(len(co)); me.vertices.foreach_set("co", co.ravel())
    me.loops.add(faces.size); me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces)); me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(faces), 4, np.int32))
    me.update(calc_edges=True); me.validate()
    uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", uvs[faces.ravel()].ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.materials.append(get_paper_mat(i, 0))
    wad_meshes.append(me); wad_r.append(float(np.percentile(np.linalg.norm(co, axis=1), 80)))

# ---------------------------------------------------------------- layout (metres, Z up, camera looks toward +Y)
RIM = 0.40                                   # bag rim height
BAG_X, BAG_Y = 0.20, 0.15                    # bag half-extents
PAINT_ANG = math.radians(-24)                # painting turned about Z so its face shows
PAINT_LEAN = math.radians(7)
paint_n = Vector((-math.cos(PAINT_ANG), -math.sin(PAINT_ANG) * -1, 0)); paint_n.normalize()
paint_n = Vector((-math.cos(PAINT_ANG), math.sin(PAINT_ANG), math.sin(PAINT_LEAN))); paint_n.normalize()   # faces -X, a bit toward camera, slightly up
paint_p = Vector((0.245, 0.0, RIM))          # a point on the painted face


def heap_top(x, y):
    """height of the heap surface: climbs from the bag's left rim up the painting, like a wave rearing."""
    t = (x + BAG_X + 0.04) / (2 * BAG_X + 0.04)
    t = max(0.0, min(1.15, t))
    return RIM + 0.03 + 0.50 * t ** 1.35 - 0.9 * (max(0.0, abs(y) - 0.05)) ** 1.5 * 2.0


# jittered close packing under the heap surface
pts = []
sp = 0.118
for iz in range(9):
    z = RIM - 0.045 + iz * sp * 0.80
    for iy in range(-2, 3):
        for ix in range(-3, 5):
            x = ix * sp + (0.5 * sp if (iy + iz) % 2 else 0) + rng.uniform(-.012, .012)
            y = iy * sp * 0.9 + (0.3 * sp if iz % 2 else 0) + rng.uniform(-.012, .012)
            zz = z + rng.uniform(-.012, .012)
            if abs(y) > BAG_Y + 0.035 or x < -BAG_X - 0.07: continue
            if zz > heap_top(x, y) - 0.035: continue
            if (Vector((x, y, zz)) - paint_p).dot(paint_n) < 0.04: continue
            pts.append([x, y, zz])
pts = np.array(pts)
idx = [rng.randrange(N_UNIQUE) for _ in pts]
scl = np.array([rng.uniform(0.88, 1.16) for _ in pts])
rad = np.array([wad_r[i] for i in idx]) * scl
pn = np.array(paint_n); pp = np.array(paint_p)
for it in range(60):                                         # relax overlaps
    d = pts[:, None, :] - pts[None, :, :]
    dist = np.linalg.norm(d, axis=2) + 1e-9
    want = (rad[:, None] + rad[None, :]) * 0.86
    push = np.clip(want - dist, 0, None); np.fill_diagonal(push, 0)
    pts += (d / dist[:, :, None] * push[:, :, None]).sum(1) * 0.25
    pts[:, 2] -= 0.004                                       # settle
    s = (pts - pp) @ pn - rad * 0.75                         # stay off the painting
    pts -= np.minimum(s, 0)[:, None] * pn
    pts[:, 2] = np.maximum(pts[:, 2], RIM - 0.05 + 0 * rad)
    pts[:, 1] = np.clip(pts[:, 1], -BAG_Y - 0.03, BAG_Y + 0.03)
    pts[:, 0] = np.maximum(pts[:, 0], -BAG_X - 0.06)
print("wads:", len(pts))

pile = dict(loc=[], rot=[], scale=[], idx=[], ink=[])
wad_objs = []
for k, (p, i, s) in enumerate(zip(pts, idx, scl)):
    # blue ink up and to the left, black down by the painting's lower edge (as in the photo)
    black_score = (p[0] * 2.2 - (p[2] - RIM) * 2.6 + 0.25) + rng.gauss(0, 0.18)
    ink = 1 if black_score > 0.12 else 0
    ob = link(bpy.data.objects.new(f"towel_{k:02d}", wad_meshes[i]))
    e = Euler((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
    ob.location = p.tolist(); ob.rotation_euler = e; ob.scale = (s, s, s)
    ob.material_slots[0].link = 'OBJECT'; ob.material_slots[0].material = get_paper_mat(i, ink)
    sub = ob.modifiers.new("Subdivision", 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    wad_objs.append(ob)
    pile['loc'].append(p.tolist()); pile['rot'].append(np.array(e.to_matrix()).tolist()); pile['scale'].append(s); pile['idx'].append(i); pile['ink'].append(ink)
np.savez(os.path.join(HERE, 'pile.npz'), paint_n=pn, paint_p=pp, rim=RIM, **{k: np.array(v) for k, v in pile.items()})

# ---------------------------------------------------------------- painting (found on a Marblehead sidewalk)
PW, PH, PT = 0.62, 0.78, 0.022
pim = bpy.data.images.load(os.path.join(HERE, 'tex', 'painting.jpg'))
pm = bpy.data.materials.new("painting"); pm.use_nodes = True
b = principled(pm); t = pm.node_tree.nodes.new('ShaderNodeTexImage'); t.image = pim
pm.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color'])
nz = pm.node_tree.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 90
bp = pm.node_tree.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.6; bp.inputs['Distance'].default_value = 0.002
pm.node_tree.links.new(nz.outputs[0], bp.inputs['Height']); pm.node_tree.links.new(bp.outputs['Normal'], b.inputs['Normal'])
set_in(b, ['Roughness'], 0.55)
canvas_mat = flat_material("raw_canvas", (0.72, 0.68, 0.60), 0.95)

bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
# local frame: face in the local YZ plane at x=0 looking down -X; thickness goes +X
v = [bm.verts.new((0, -PW / 2, 0)), bm.verts.new((0, PW / 2, 0)), bm.verts.new((0, PW / 2, PH)), bm.verts.new((0, -PW / 2, PH))]
f = bm.faces.new(v[::-1])
for l, uvc in zip(f.loops, [(1, 1), (0, 1), (0, 0), (1, 0)][::1]):
    l[uvl].uv = uvc
w = [bm.verts.new((PT, -PW / 2, 0)), bm.verts.new((PT, PW / 2, 0)), bm.verts.new((PT, PW / 2, PH)), bm.verts.new((PT, -PW / 2, PH))]
side_faces = [bm.faces.new((v[i], v[(i + 1) % 4], w[(i + 1) % 4], w[i])) for i in range(4)] + [bm.faces.new(w)]
me = bpy.data.meshes.new("painting"); bm.to_mesh(me); bm.free()
me.materials.append(pm); me.materials.append(canvas_mat)
for p in me.polygons[1:]: p.material_index = 1
paint = link(bpy.data.objects.new("found_painting", me))
# orient: local -X -> paint_n ; local Z up-ish
zax = Vector((0, 0, 1)); xax = -paint_n; yax = zax.cross(xax).normalized(); zax = xax.cross(yax).normalized()
M = Matrix((xax, yax, zax)).transposed().to_4x4()
# rotate in its own plane a little (it sits askew, on a corner)
M = M @ Matrix.Rotation(math.radians(9), 4, 'X')
paint.matrix_world = Matrix.Translation(paint_p + Vector((0, 0.05, -0.13)) - paint_n * 0.0) @ M
paint_world = np.array(paint.matrix_world)

# ---------------------------------------------------------------- kraft bag + towel roll + room
def box_open(name, hx, hy, z0, z1, mat, noise_amp=0.006, seg=10):
    bm = bmesh.new()
    ring = []
    per = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    path = []
    for a in range(4):
        x0, y0 = per[a]; x1, y1 = per[(a + 1) % 4]
        for s in range(seg):
            t = s / seg; path.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    rows = 9
    grid = []
    for r in range(rows + 1):
        z = z0 + (z1 - z0) * r / rows
        row = []
        for (x, y) in path:
            n = math.sin(x * 37 + r * 1.3) * math.cos(y * 29 + z * 9) * noise_amp + rng.uniform(-1, 1) * noise_amp * 0.4
            bulge = 0.012 * math.sin(math.pi * r / rows)
            row.append(bm.verts.new((x * (1 + bulge / hx) + n, y * (1 + bulge / hy) + n, z + (rng.uniform(-.006, .006) if r == rows else 0))))
        grid.append(row)
    m = len(path)
    for r in range(rows):
        for k in range(m):
            bm.faces.new((grid[r][k], grid[r][(k + 1) % m], grid[r + 1][(k + 1) % m], grid[r + 1][k]))
    bm.faces.new(grid[0])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(mat)
    ob = link(bpy.data.objects.new(name, me))
    so = ob.modifiers.new("Solidify", 'SOLIDIFY'); so.thickness = 0.0015
    return ob

kraft = bpy.data.materials.new("kraft_bag"); kraft.use_nodes = True
kb = principled(kraft); set_in(kb, ['Roughness'], 0.8)
kn = kraft.node_tree.nodes.new('ShaderNodeTexNoise'); kn.inputs['Scale'].default_value = 14; kn.inputs['Detail'].default_value = 6
kr = kraft.node_tree.nodes.new('ShaderNodeMix'); kr.data_type = 'RGBA'
sock(kr,'A_Color').default_value = (0.32, 0.17, 0.07, 1); sock(kr,'B_Color').default_value = (0.45, 0.27, 0.12, 1)
kraft.node_tree.links.new(kn.outputs[0], kr.inputs['Factor']); kraft.node_tree.links.new(sock(kr,'Result_Color',True), kb.inputs['Base Color'])
kbm = kraft.node_tree.nodes.new('ShaderNodeBump'); kbm.inputs['Strength'].default_value = 0.4; kbm.inputs['Distance'].default_value = 0.004
kraft.node_tree.links.new(kn.outputs[0], kbm.inputs['Height']); kraft.node_tree.links.new(kbm.outputs['Normal'], kb.inputs['Normal'])
bag = box_open("kraft_bag", BAG_X + 0.01, BAG_Y + 0.01, 0.0, RIM, kraft)

roll_mat = bpy.data.materials.new("towel_roll"); roll_mat.use_nodes = True
rb = principled(roll_mat); set_in(rb, ['Base Color'], (0.9, 0.9, 0.885, 1)); set_in(rb, ['Roughness'], 0.95)
rw = roll_mat.node_tree.nodes.new('ShaderNodeTexWave'); rw.wave_type = 'RINGS'; rw.rings_direction = 'Z'
rw.inputs['Scale'].default_value = 190; rw.inputs['Distortion'].default_value = 1.2
rtc = roll_mat.node_tree.nodes.new('ShaderNodeTexCoord'); roll_mat.node_tree.links.new(rtc.outputs['Object'], rw.inputs['Vector'])
rbm = roll_mat.node_tree.nodes.new('ShaderNodeBump'); rbm.inputs['Strength'].default_value = 0.9; rbm.inputs['Distance'].default_value = 0.002
roll_mat.node_tree.links.new(rw.outputs['Fac' if 'Fac' in rw.outputs else 0], rbm.inputs['Height']); roll_mat.node_tree.links.new(rbm.outputs['Normal'], rb.inputs['Normal'])
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.068, depth=0.27, location=(-0.15, -0.10, RIM - 0.10))
roll = bpy.context.active_object; roll.name = "towel_roll"; roll.rotation_euler = (math.radians(96), 0, math.radians(14))
roll.data.materials.append(roll_mat)
for p in roll.data.polygons: p.use_smooth = len(p.vertices) == 4

wall = flat_material("orange_wall", (0.80, 0.42, 0.14), 0.9)
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 1.6, 0.8), rotation=(math.radians(90), 0, 0)); bpy.context.active_object.data.materials.append(wall); bpy.context.active_object.name = "wall"
floor = flat_material("floor", (0.30, 0.20, 0.12), 0.7)
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0)); bpy.context.active_object.data.materials.append(floor); bpy.context.active_object.name = "floor"

# ---------------------------------------------------------------- light + camera
def area(name, loc, target, energy, size, color):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = energy; l.size = size; l.color = color
    o = link(bpy.data.objects.new(name, l)); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("window_key", (-1.3, -1.1, 1.5), (0, 0, 0.6), 160, 1.4, (1.0, 0.97, 0.93))
area("window_back", (-0.5, 1.2, 1.4), (0.1, 0, 0.7), 45, 0.8, (1.0, 1.0, 1.0))
area("room_fill", (1.2, -1.4, 0.4), (0, 0, 0.6), 22, 1.5, (1.0, 0.72, 0.45))
world = bpy.data.worlds.new("room"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.36, 0.2, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.3

cam = bpy.data.cameras.new("camera"); cam.lens = 26; cam.sensor_width = 36; cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 36
cob = link(bpy.data.objects.new("camera", cam)); cob.location = (-0.30, -0.74, 0.66)
cob.rotation_euler = (Vector((0.03, 0, 0.62)) - cob.location).to_track_quat('-Z', 'Y').to_euler()
cam.dof.use_dof = True; cam.dof.focus_distance = 0.80; cam.dof.aperture_fstop = 5.6
sc.camera = cob

sc.render.engine = 'CYCLES'
sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6
sc.cycles.diffuse_bounces = 3; sc.cycles.transmission_bounces = 3
sc.render.resolution_x = res_x; sc.render.resolution_y = int(res_x * 4 / 3); sc.render.resolution_percentage = 100
sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
sc.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else sc.view_settings.view_transform
sc.render.image_settings.file_format = 'PNG'
try:
    sc.view_settings.look = 'AgX - Punchy'
except Exception:
    pass

if out_png != '-':
    sc.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
if out_blend != '-':
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
