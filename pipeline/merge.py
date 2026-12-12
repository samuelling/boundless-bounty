"""Merge: Nahant family scan (untouched frame) + cropped Nahant outcrop + the paper heap (Blender sculpt as splats).
All in the family scan's frame (x right, y up, z back; metres). Writes merged arrays + placement json."""
import numpy as np, json, math, sys

P = dict(
    heap_scale=3.0, heap_yaw=-12.0, heap_at=[-1.55, 0.0, -5.9],
    rock_yaw=-52.5, rock_ref=[-0.4, 0.0, -0.5], rock_at=[0.55, 0.0, -6.75], rock_lift=1.45,
    emma=[-0.9, 0.0, -2.45], witness_eye=[-0.95, 1.5, 0.35], witness_look=[-0.95, 1.05, -4.0],
)
if len(sys.argv) > 1:
    P.update(json.loads(sys.argv[1]))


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
keep = fam['alpha'] > 0.02
fam = {k: (v[keep] if isinstance(v, np.ndarray) and v.ndim and len(v) == len(keep) else v) for k, v in fam.items()}


def ground_at(x, z, r=0.6):
    p = fam['pos']
    m = (np.abs(p[:, 0] - x) < r) & (np.abs(p[:, 2] - z) < r) & (fam['alpha'] > 0.3)
    return float(np.percentile(p[m, 1], 20)) if m.sum() > 50 else 0.0


# ------------------------------------------------------------------ outcrop
oc = dict(np.load('outcrop.npz'))
p = oc['pos']
m = ((p[:, 0] > -2.4) & (p[:, 0] < 1.6) & (p[:, 2] > -3.2) & (p[:, 2] < 1.8) & (p[:, 1] > -2.2) & (p[:, 1] < 0.32)
     & (oc['alpha'] > 0.08) & (oc['scale'].max(1) < 0.10))
# drop the sea/sky haze: bluish, low-saturation-high-value splats far below the rock top
rgb = oc['rgb']; blu = (rgb[:, 2] > rgb[:, 0] + 0.12) & (oc['scale'].max(1) > 0.02)
m &= ~blu
oc = {k: (v[m] if isinstance(v, np.ndarray) and v.ndim and len(v) == len(m) else v) for k, v in oc.items()}
R = yaw_m(P['rock_yaw'])
g_rock = ground_at(P['rock_at'][0], P['rock_at'][2])
oc['pos'] = (oc['pos'] - np.array(P['rock_ref'])) @ R.T + np.array(P['rock_at']) + [0, g_rock + P['rock_lift'], 0]
oc['quat'] = qmul(np.tile(yaw_q(P['rock_yaw']), (len(oc['pos']), 1)), oc['quat'])
oc['sh'] = np.full_like(oc['sh'], 128)            # view-dependent colour not rotated: neutralise

# ------------------------------------------------------------------ heap (Blender Z-up -> scan Y-up)
h = dict(np.load('heap_splats.npz'))
s = P['heap_scale']
pos = np.stack([h['pos'][:, 0], h['pos'][:, 2], -h['pos'][:, 1]], 1)
qB = np.array([-math.sin(math.pi / 4), 0, 0, math.cos(math.pi / 4)])
quat = qmul(np.tile(qB, (len(pos), 1)), h['quat'])
R = yaw_m(P['heap_yaw'])
g_heap = ground_at(P['heap_at'][0], P['heap_at'][2])
pos = (pos * s) @ R.T + np.array(P['heap_at']) + [0, g_heap - 0.04, 0]
quat = qmul(np.tile(yaw_q(P['heap_yaw']), (len(pos), 1)), quat)
heap = dict(pos=pos, scale=h['scale'] * s, quat=quat, rgb=h['rgb'], alpha=h['alpha'],
            sh=np.full((len(pos), 15, 3), 128, np.uint8), kind=h['kind'])

# layer ids: 0 family, 1 emma (family splats near her), 2 outcrop, 3 paper, 4 ink
E = np.array(P['emma'])
fp = fam['pos']
emma = (np.hypot(fp[:, 0] - E[0], fp[:, 2] - E[2]) < 0.62) & (fp[:, 1] > ground_at(E[0], E[2]) + 0.04) & (fp[:, 1] < 2.1)
layer = np.concatenate([np.where(emma, 1, 0), np.full(len(oc['pos']), 2), np.where(heap['kind'] == 1, 4, 3)]).astype(np.uint8)
M = {}
for k in ('pos', 'scale', 'quat', 'rgb', 'alpha', 'sh'):
    M[k] = np.concatenate([fam[k], oc[k], heap[k]]).astype(np.uint8 if k == 'sh' else np.float32)
M['layer'] = layer
P['ground_emma'] = ground_at(E[0], E[2]); P['ground_heap'] = g_heap; P['ground_rock'] = g_rock
np.savez('merged.npz', **M)
json.dump(P, open('placement.json', 'w'), indent=1)
print('family', len(fam['pos']), 'emma', int(emma.sum()), 'outcrop', len(oc['pos']), 'heap', len(heap['pos']), 'total', len(layer))
print('grounds', P['ground_emma'], g_heap, g_rock)
