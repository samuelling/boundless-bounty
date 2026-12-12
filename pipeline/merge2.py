"""Merge v2: family scan + real outcrop + seed heap (Blender sculpt) + a paper mountain that takes the outcrop's
form, enlarged. Everything in the family scan's frame (x right, y up, z back; metres).
Per-splat meta: layer (0 family, 1 her, 2 outcrop, 3 paper, 4 ink, 5 filler) and wad id (0 = seed heap, 1.. = mountain wads).
Wad table: centre xyz + birth (0..1 on the growth clock)."""
import numpy as np, json, math, sys, cv2, random
import heap2splat as hs

P = dict(
    heap_scale=3.5, heap_yaw=-8.0, heap_at=[0.0, 0.0, -5.9],
    rock_yaw=-52.5, rock_ref=[-0.4, 0.0, -0.5], rock_at=[1.75, 0.0, -7.3], rock_lift=1.45,
    emma=[-0.9, 0.0, -2.45], witness_eye=[-0.95, 1.5, 0.35],
    mtn_scale=4.2, mtn_vert=1.3, mtn_at=[3.6, 0.0, -15.2], mtn_wads=324, seed=5,
)
if len(sys.argv) > 1:
    P.update(json.loads(sys.argv[1]))
rng = random.Random(P['seed']); nrng = np.random.default_rng(P['seed'])


def qmul(a, b):
    ax, ay, az, aw = a.T; bx, by, bz, bw = b.T
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], 1)


def yaw_q(deg):
    a = math.radians(deg) / 2
    return np.array([0, math.sin(a), 0, math.cos(a)])


def yaw_m(deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


fam = dict(np.load('family.npz'))
keep = fam['alpha'] > 0.05
fam = {k: (v[keep] if isinstance(v, np.ndarray) and v.ndim and len(v) == len(keep) else v) for k, v in fam.items()}
# The scan paints its sky on blobs only a few metres out. Push anything that is sky (high up, or sky-blue and soft)
# out along its sight line from the capture spot, so it becomes a distant dome and the mountain has room.
S_CAP = np.array([-0.3, 1.4, 0.5])
_v = fam['pos'] - S_CAP; _r = np.linalg.norm(_v, axis=1) + 1e-6
_el = np.degrees(np.arcsin(_v[:, 1] / _r)); _rgb = fam['rgb']; _sc = fam['scale'].max(1)
_blue = (_rgb[:, 2] > _rgb[:, 0] + 0.08) & (_rgb[:, 2] > 0.45)
sky = (fam['pos'][:, 1] > 2.6) | (_blue & (_sc > 0.04) & (_el > -4)) | ((_r > 28) & (_el > -2.5)) | ((_r > 45))
_k = np.where(sky, np.maximum(1.0, 320.0 / _r), 1.0)
fam['pos'] = (S_CAP + _v * _k[:, None]).astype(np.float32)
fam['scale'] = (fam['scale'] * _k[:, None]).astype(np.float32)
print('sky splats pushed out:', int(sky.sum()), 'of which nearer than 12 m:', int((sky & (_r < 12)).sum()))


def ground_at(x, z, r=0.6):
    p = fam['pos']
    m = (np.abs(p[:, 0] - x) < r) & (np.abs(p[:, 2] - z) < r) & (fam['alpha'] > 0.3)
    return float(np.percentile(p[m, 1], 20)) if m.sum() > 50 else None


# ------------------------------------------------------------------ real outcrop (as scanned, life size)
oc_all = dict(np.load('outcrop.npz'))
p = oc_all['pos']
X0, X1, Z0, Z1 = -2.4, 1.6, -3.2, 1.8
m = ((p[:, 0] > X0) & (p[:, 0] < X1) & (p[:, 2] > Z0) & (p[:, 2] < Z1) & (p[:, 1] > -1.6) & (p[:, 1] < 0.32)
     & (oc_all['alpha'] > 0.25) & (oc_all['scale'].max(1) < 0.10))
rgb = oc_all['rgb']; m &= ~((rgb[:, 2] > rgb[:, 0] + 0.12) & (oc_all['scale'].max(1) > 0.02))
oc = {k: (v[m] if isinstance(v, np.ndarray) and v.ndim and len(v) == len(m) else v) for k, v in oc_all.items()}
scan_pos, scan_rgb, scan_a = oc['pos'].copy(), oc['rgb'].copy(), oc['alpha'].copy()
Rr = yaw_m(P['rock_yaw'])
g_rock = ground_at(P['rock_at'][0], P['rock_at'][2]) or 0.0
oc['pos'] = (oc['pos'] - np.array(P['rock_ref'])) @ Rr.T + np.array(P['rock_at']) + [0, g_rock + P['rock_lift'], 0]
oc['quat'] = qmul(np.tile(yaw_q(P['rock_yaw']), (len(oc['pos']), 1)), oc['quat'])

# ------------------------------------------------------------------ seed heap (Blender Z-up -> scan Y-up)
h = dict(np.load('heap_splats.npz'))
s = P['heap_scale']
pos = np.stack([h['pos'][:, 0], h['pos'][:, 2], -h['pos'][:, 1]], 1)
qB = np.array([-math.sin(math.pi / 4), 0, 0, math.cos(math.pi / 4)])
quat = qmul(np.tile(qB, (len(pos), 1)), h['quat'])
Rh = yaw_m(P['heap_yaw'])
g_heap = ground_at(P['heap_at'][0], P['heap_at'][2]) or 0.0
pivot = np.array(P['heap_at']) + [0, g_heap - 0.04, 0]
pos = (pos * s) @ Rh.T + pivot
quat = qmul(np.tile(yaw_q(P['heap_yaw']), (len(pos), 1)), quat)
seed = dict(pos=pos, scale=h['scale'] * s, quat=quat, rgb=h['rgb'], alpha=h['alpha'], kind=h['kind'])

# ------------------------------------------------------------------ mountain: the outcrop's form, enlarged
CELL = 0.08
nx, nz = int((X1 - X0) / CELL), int((Z1 - Z0) / CELL)
ix = np.clip(((scan_pos[:, 0] - X0) / CELL).astype(int), 0, nx - 1); iz = np.clip(((scan_pos[:, 2] - Z0) / CELL).astype(int), 0, nz - 1)
top = np.full((nz, nx), -9.0, np.float32); col = np.zeros((nz, nx, 3), np.float32); cnt = np.zeros((nz, nx), np.float32)
solid = scan_a > 0.4
np.maximum.at(top, (iz[solid], ix[solid]), scan_pos[solid, 1])
np.add.at(col, (iz[solid], ix[solid]), scan_rgb[solid]); np.add.at(cnt, (iz[solid], ix[solid]), 1)
have = top > -8
hgt = np.where(have, top + P['rock_lift'], 0).astype(np.float32)
w = cv2.GaussianBlur(have.astype(np.float32), (0, 0), 2.0) + 1e-4
hgt = cv2.GaussianBlur(hgt, (0, 0), 2.0) / np.maximum(w, 0.25)          # fills holes, fades at the scan's ragged edge
col = cv2.GaussianBlur(col, (0, 0), 3.0) / (cv2.GaussianBlur(cnt, (0, 0), 3.0)[:, :, None] + 1e-4)
zz, xx = np.mgrid[0:nz, 0:nx]
edge = np.minimum.reduce([xx, nx - 1 - xx, zz, nz - 1 - zz]) * CELL
hgt *= np.clip(edge / 0.5, 0, 1)
hgt = np.clip(hgt, 0, None)
Ms, Mv = P['mtn_scale'], P['mtn_vert']
g_mtn = ground_at(P['mtn_at'][0], P['mtn_at'][2], 3.0)
if g_mtn is None: g_mtn = g_heap
MC = np.array([P['mtn_at'][0], g_mtn, P['mtn_at'][2]])


def scan_to_world(x, z, hh):
    v = np.stack([x - P['rock_ref'][0], np.zeros_like(x), z - P['rock_ref'][2]], -1) * Ms
    wv = v @ Rr.T
    wv[..., 1] = hh * Ms * Mv
    return wv + MC


gx = X0 + (xx + 0.5) * CELL; gz = Z0 + (zz + 0.5) * CELL
surf = scan_to_world(gx, gz, hgt)                                   # (nz, nx, 3)
# surface normals (world)
dx = np.gradient(surf, axis=1); dz = np.gradient(surf, axis=0)
nrm = np.cross(dz, dx); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True) + 1e-9
nrm = np.where(nrm[..., 1:2] < 0, -nrm, nrm)
ok = hgt * Ms * Mv > 0.35
cand = np.argwhere(ok)
print('mountain: footprint cells', ok.sum(), 'peak', float(hgt.max() * Ms * Mv), 'm; extent x', surf[ok][:, 0].min(), surf[ok][:, 0].max(),
      'z', surf[ok][:, 2].min(), surf[ok][:, 2].max())

# Poisson-disc wads on the surface: exactly mtn_wads of them (365 pieces in all with the seed heap's 41)
order = nrng.permutation(len(cand))
wad_r80 = 0.070
sw_all = np.array([rng.uniform(9.0, 15.0) for _ in range(len(cand))])


def place(gap):
    centers, wscale, cells = [], [], []
    for o in order:
        j, i = cand[o]
        sw = sw_all[o] * (0.8 if hgt[j, i] * Ms * Mv < 1.2 else 1.0)
        r = wad_r80 * sw
        c = surf[j, i] - nrm[j, i] * r * 0.25
        if centers:
            C = np.array(centers); R = wad_r80 * np.array(wscale)
            if (np.linalg.norm(C - c, axis=1) < (R + r) * 0.5 * gap).any():
                continue
        centers.append(c); wscale.append(sw); cells.append((j, i))
    return centers, wscale, cells


lo, hi = 0.9, 2.2
for _ in range(14):
    mid = (lo + hi) / 2
    n_ = len(place(mid)[0])
    if n_ >= P['mtn_wads']: lo = mid
    else: hi = mid
centers, wscale, cells = place(lo)
drop = nrng.choice(len(centers), len(centers) - P['mtn_wads'], replace=False)
keepw = np.setdiff1d(np.arange(len(centers)), drop)
centers = np.array(centers)[keepw]; wscale = np.array(wscale)[keepw]; cells = [cells[k] for k in keepw]
nW = len(centers)
dist = np.linalg.norm(centers - (pivot + [0.5, 0.8, -0.5]), axis=1)
dist = np.linalg.norm(centers - pivot, axis=1)
# joining order: farthest-point sampling, so at every stage the pieces so far are spread evenly over the whole form
ordr = [int(dist.argmin())]; dmin = np.linalg.norm(centers - centers[ordr[0]], axis=1)
for _ in range(nW - 1):
    k = int(dmin.argmax()); ordr.append(k); dmin = np.minimum(dmin, np.linalg.norm(centers - centers[k], axis=1))
ordr = np.array(ordr); centers, wscale, dist = centers[ordr], wscale[ordr], dist[ordr]; cells = [cells[k] for k in ordr]
birth = (np.arange(nW) + 0.5) / nW                 # rank on the growth clock; the clock itself runs exponentially
print('mountain wads', nW, 'gap', round(lo, 3), 'max dist from seed', float(dist.max()))


def rand_rot():
    q = nrng.normal(size=4); q /= np.linalg.norm(q); x, y, z, w_ = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w_ * z), 2 * (x * z + w_ * y)],
                     [2 * (x * y + w_ * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w_ * x)],
                     [2 * (x * z - w_ * y), 2 * (y * z + w_ * x), 1 - 2 * (x * x + y * y)]])


rots = np.array([rand_rot() for _ in range(nW)])
widx = np.array([rng.randrange(12) for _ in range(nW)])
winks = (nrng.uniform(size=nW) < 0.4).astype(int)
# paper takes on a little of the granite's colour the further the mountain grows
gcol = np.array([col[j, i] for j, i in cells]).clip(0.05, 1) ** 2.2
gcol = gcol / (gcol.mean(1, keepdims=True) + 1e-6) * 0.62
amt = (0.10 + 0.38 * np.clip(dist / dist.max(), 0, 1))[:, None]
albedo = hs.PAPER[None] * (1 - amt) + gcol * amt
dec = np.where(birth < 0.22, 2, 3)
L_scan = np.array([0.646, 0.407, 0.646])
mt = hs.make_splats(centers, wscale, rots, widx, winks, L_scan, up=1, dec=dec, ink_step=np.where(dec == 2, 3.0, 5.0), albedo=albedo, verbose=True)
# filler: soft shadow-coloured mass under the shell so sky doesn't show through the gaps
fj, fi = np.mgrid[0:nz:4, 0:nx:4]
fj, fi = fj.ravel(), fi.ravel(); fo = ok[fj, fi] & (hgt[fj, fi] * Ms * Mv > 1.0)
fp = surf[fj[fo], fi[fo]] - nrm[fj[fo], fi[fo]] * 0.9; fp[:, 1] = np.maximum(fp[:, 1] - 0.3, g_mtn + 0.3)
fw = np.linalg.norm(fp[:, None, :] - centers[None], axis=2).argmin(1)
nF = len(fp)
fill = dict(pos=fp, scale=np.tile([0.75, 0.55, 0.75], (nF, 1)), quat=np.tile([0, 0, 0, 1.0], (nF, 1)),
            rgb=np.tile([0.47, 0.46, 0.45], (nF, 1)), alpha=np.full(nF, 0.93))
print('mountain splats', len(mt['pos']), 'filler', nF)
# core: a solid body just under the shell of pieces, so the form is never hollow. It swells with the form (layer 6).
inner = cv2.erode(ok.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
cj, ci = np.nonzero(inner)
top_y = surf[cj, ci, 1] - 1.15
cp, cn = [], []
for j, i, ty in zip(cj, ci, top_y):
    y = g_mtn + 0.15
    while y < ty:
        cp.append([surf[j, i, 0], y, surf[j, i, 2]]); cn.append(nrm[j, i]); y += 0.42
    if ty > g_mtn + 0.15:
        cp.append([surf[j, i, 0], ty, surf[j, i, 2]]); cn.append(nrm[j, i])
cp = np.array(cp); cn = np.array(cn); nC = len(cp)
shade = 0.46 + 0.26 * np.clip(cn @ (L_scan / np.linalg.norm(L_scan)), 0, 1) + nrng.uniform(-0.05, 0.05, nC)
core = dict(pos=cp, scale=np.tile([0.30, 0.27, 0.30], (nC, 1)), quat=np.tile([0, 0, 0, 1.0], (nC, 1)),
            rgb=shade[:, None] * np.array([1.0, 0.985, 0.96])[None], alpha=np.full(nC, 0.96))
print('core splats', nC)


# ------------------------------------------------------------------ assemble
E = np.array(P['emma']); fp_ = fam['pos']
gE = ground_at(E[0], E[2]) or 0.0
emma = (np.hypot(fp_[:, 0] - E[0], fp_[:, 2] - E[2]) < 0.62) & (fp_[:, 1] > gE + 0.04) & (fp_[:, 1] < 2.1)
parts = [fam, oc, seed, mt, core]
M = {k: np.concatenate([q[k] for q in parts]).astype(np.float32) for k in ('pos', 'scale', 'quat', 'rgb', 'alpha')}
layer = np.concatenate([np.where(emma, 1, 0), np.full(len(oc['pos']), 2), np.where(seed['kind'] == 1, 4, 3),
                        np.where(mt['kind'] == 1, 4, 3), np.full(nC, 6)]).astype(np.uint16)
wad = np.concatenate([np.zeros(len(fam['pos']) + len(oc['pos']) + len(seed['pos'])), mt['wad'] + 1, np.zeros(nC)]).astype(np.uint16)
assert wad.max() < 1024
M['meta'] = (layer << 10) | wad
wt = np.zeros((nW + 1, 4), np.float32); wt[0, :3] = pivot; wt[1:, :3] = centers; wt[1:, 3] = birth
M['wads'] = wt
np.savez('merged2.npz', **M)
P.update(pivot=pivot.tolist(), ground_emma=gE, mtn_center=MC.tolist(), mtn_peak=float(hgt.max() * Ms * Mv),
         mtn_reach=float(dist.max()), n_wads=int(nW), rmax=float(dist.max()))
json.dump(P, open('placement2.json', 'w'), indent=1)
print('family', len(fam['pos']), 'outcrop', len(oc['pos']), 'seed', len(seed['pos']), 'mountain', len(mt['pos']), 'total', len(layer))
