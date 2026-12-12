"""Turn the Blender heap (same wads, same layout, same strokes) into gaussian splats.
Output heap_splats.npz in Blender coordinates (metres, Z up), heap base at z=0:
pos, scale, quat(xyzw), rgb (display), alpha, kind (0 paper, 1 ink)."""
import numpy as np, pickle

NX, NY = 96, 86
pile = np.load('pile.npz')
strokes = pickle.load(open('tex/strokes.pkl', 'rb'))
RIM = float(pile['rim'])

# Nahant afternoon (from the shadows in the family scan): sun low from +x,+z in scan coords.
# scan (x, y, z) <- blender (x, z, -y)  =>  blender L = (Lx, -Lz, Ly)
L_scan = np.array([0.646, 0.407, 0.646]); L_scan /= np.linalg.norm(L_scan)
L = np.array([L_scan[0], -L_scan[2], L_scan[1]])
SUN = np.array([1.0, 0.84, 0.64]) * 1.10
SKY = np.array([0.66, 0.66, 0.70]) * 0.62
PAPER = np.array([0.90, 0.90, 0.88])
INK = {0: np.array([0.030, 0.055, 0.40]), 1: np.array([0.025, 0.025, 0.035])}


def to_srgb(x):
    x = np.clip(x, 0, None)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def mat_to_quat(R):
    """R: (n,3,3) rotation matrices (columns = local axes) -> (n,4) xyzw."""
    m00, m11, m22 = R[:, 0, 0], R[:, 1, 1], R[:, 2, 2]
    tr = m00 + m11 + m22
    q = np.zeros((len(R), 4))
    w = np.sqrt(np.clip(1 + tr, 1e-12, None)) / 2
    q[:, 3] = w
    q[:, 0] = (R[:, 2, 1] - R[:, 1, 2]) / (4 * w)
    q[:, 1] = (R[:, 0, 2] - R[:, 2, 0]) / (4 * w)
    q[:, 2] = (R[:, 1, 0] - R[:, 0, 1]) / (4 * w)
    bad = tr < 0.2                       # numerically safer branch for small traces
    if bad.any():
        Rb = R[bad]
        out = np.zeros((len(Rb), 4))
        for k, M in enumerate(Rb):
            i = np.argmax([M[0, 0], M[1, 1], M[2, 2]]); j = (i + 1) % 3; kk = (i + 2) % 3
            s = np.sqrt(max(1e-12, 1 + M[i, i] - M[j, j] - M[kk, kk])) * 2
            v = np.zeros(4)
            v[i] = 0.25 * s
            v[3] = (M[kk, j] - M[j, kk]) / s
            v[j] = (M[j, i] + M[i, j]) / s
            v[kk] = (M[kk, i] + M[i, kk]) / s
            out[k] = v
        q[bad] = out
    return q / np.linalg.norm(q, axis=1, keepdims=True)


def frame(t, n):
    n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    t = t - (t * n).sum(1, keepdims=True) * n
    t = t / (np.linalg.norm(t, axis=1, keepdims=True) + 1e-12)
    b = np.cross(n, t)
    return np.stack([t, b, n], 2)          # columns


centers = pile['loc'].copy(); centers[:, 2] -= RIM - 0.045
scales = pile['scale']; rots = pile['rot']; idx = pile['idx']; inks = pile['ink']
wad_cache = {i: np.fromfile(f'wads/wad_{i:02d}.f32', np.float32).reshape(NY + 1, NX + 1, 3) for i in set(idx.tolist())}
R80 = {i: float(np.percentile(np.linalg.norm(c.reshape(-1, 3), axis=1), 80)) for i, c in wad_cache.items()}
sph_r = np.array([R80[i] * s * 0.72 for i, s in zip(idx, scales)])


def shadow(P, self_k):
    """fraction of sunlight reaching points P (n,3): soft sphere occlusion by the other wads + ground."""
    lit = np.ones(len(P))
    for k, (c, r) in enumerate(zip(centers, sph_r)):
        if k == self_k:
            continue
        oc = c - P
        t = oc @ L
        d2 = (oc * oc).sum(1) - t * t
        hit = (t > 0) & (d2 < r * r)
        soft = np.clip((np.sqrt(np.maximum(d2, 0)) / r - 0.55) / 0.45, 0, 1)
        lit = np.minimum(lit, np.where(hit, 0.30 + 0.70 * soft, 1.0))
    return lit


def crowd(P, self_k):
    """crude ambient occlusion from neighbouring wads (more neighbours above -> darker)."""
    occ = np.zeros(len(P))
    for k, (c, r) in enumerate(zip(centers, sph_r)):
        if k == self_k:
            continue
        v = c - P
        d = np.linalg.norm(v, axis=1) + 1e-6
        up = np.clip(0.35 + 0.65 * v[:, 2] / d, 0, 1)
        occ += up * np.clip((r * 2.4 - d) / (r * 2.4), 0, 1)
    return np.clip(1 - 0.20 * occ, 0.55, 1)


out = {k: [] for k in ('pos', 'scale', 'quat', 'rgb', 'alpha', 'kind')}
for k in range(len(centers)):
    i = int(idx[k]); s = float(scales[k]); Rw = rots[k]; ink_kind = int(inks[k])
    G = wad_cache[i] * s
    Gw = G @ Rw.T + centers[k]
    # ------------------------------------------------ paper: one flat gaussian per quad
    p00, p10, p01, p11 = Gw[:-1, :-1], Gw[:-1, 1:], Gw[1:, :-1], Gw[1:, 1:]
    C = ((p00 + p10 + p01 + p11) / 4).reshape(-1, 3)
    du = ((p10 - p00 + p11 - p01) / 2).reshape(-1, 3)
    dv = ((p01 - p00 + p11 - p10) / 2).reshape(-1, 3)
    n = np.cross(du, dv)
    out_dir = C - centers[k]
    n = np.where(((n * out_dir).sum(1) < 0)[:, None], -n, n)        # outward-facing side
    Rm = frame(du, n)
    su = np.linalg.norm(du, axis=1) * 0.62; sv = np.linalg.norm(dv, axis=1) * 0.62
    # in-plane second axis is b (perpendicular to du); size it from dv's perpendicular component
    nn = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    sv = np.maximum(sv * 0.85, np.abs((dv * Rm[:, :, 1]).sum(1)) * 0.62)
    sc_ = np.stack([su, sv, np.minimum(su, sv) * 0.05], 1)
    rad = np.linalg.norm(C - centers[k], axis=1) / (R80[i] * s)
    ao = np.clip(0.45 + 0.55 * rad ** 1.4, 0.45, 1.0) * crowd(C, k)
    ndl = (nn * L).sum(1)
    diff = np.where(ndl > 0, 0.15 + 0.85 * ndl, 0.15 - ndl * 0.30)                       # thin paper: some light through
    sh = shadow(C, k)
    light = SKY[None] * ao[:, None] * 1.0 + SUN[None] * (sh * diff * np.clip(ao * 1.4, 0, 1))[:, None]
    rgb = to_srgb(PAPER[None] * light)
    out['pos'].append(C); out['scale'].append(sc_); out['quat'].append(mat_to_quat(Rm))
    out['rgb'].append(rgb); out['alpha'].append(np.full(len(C), 0.97)); out['kind'].append(np.zeros(len(C), np.uint8))
    paper_light = dict(zip(['ao', 'sh', 'diff'], [ao, sh, diff]))
    # ------------------------------------------------ ink: thin gaussians laid along each pen line
    segs_uv = []
    for st in strokes[i]:
        d = np.diff(st, axis=0) * [0.28, 0.25]
        L_ = np.concatenate([[0], np.cumsum(np.linalg.norm(d, axis=1))])
        if L_[-1] < 1e-4:
            continue
        m = max(2, int(L_[-1] / 0.0012) + 1)
        t = np.linspace(0, L_[-1], m)
        u = np.interp(t, L_, st[:, 0]); v = np.interp(t, L_, st[:, 1])
        segs_uv.append(np.stack([u, v], 1))
    if not segs_uv:
        continue
    A = np.concatenate([s_[:-1] for s_ in segs_uv]); B = np.concatenate([s_[1:] for s_ in segs_uv])
    M = (A + B) / 2

    def lift(uv):
        x = uv[:, 0] * NX; y = uv[:, 1] * NY
        i0 = np.clip(np.floor(x).astype(int), 0, NX - 1); j0 = np.clip(np.floor(y).astype(int), 0, NY - 1)
        fx = (x - i0)[:, None]; fy = (y - j0)[:, None]
        return (Gw[j0, i0] * (1 - fx) * (1 - fy) + Gw[j0, i0 + 1] * fx * (1 - fy) +
                Gw[j0 + 1, i0] * (1 - fx) * fy + Gw[j0 + 1, i0 + 1] * fx * fy), j0 * NX + i0
    PA, _ = lift(A); PB, _ = lift(B); PM, qi = lift(M)
    t = PB - PA
    nq = n[qi]
    Rm = frame(t, nq)
    PM = PM + Rm[:, :, 2] * 0.00045 * s                              # sit just on the outward face
    seg_len = np.linalg.norm(t, axis=1)
    sc_ = np.stack([np.maximum(seg_len * 0.55, 0.0004), np.full(len(PM), 0.00042 * s), np.full(len(PM), 0.00004)], 1)
    lt = SKY[None] * paper_light['ao'][qi, None] + SUN[None] * (paper_light['sh'][qi] * paper_light['diff'][qi] *
                                                                 np.clip(paper_light['ao'][qi] * 1.4, 0, 1))[:, None]
    rgb = to_srgb(INK[ink_kind][None] * lt * 1.6)
    out['pos'].append(PM); out['scale'].append(sc_); out['quat'].append(mat_to_quat(Rm))
    out['rgb'].append(rgb); out['alpha'].append(np.full(len(PM), 0.92)); out['kind'].append(np.ones(len(PM), np.uint8))
    print(k, 'paper', len(C), 'ink', len(PM), flush=True)

res = {k: np.concatenate(v).astype(np.float32 if k != 'kind' else np.uint8) for k, v in out.items()}
print({k: v.shape for k, v in res.items()}, 'z range', res['pos'][:, 2].min(), res['pos'][:, 2].max())
np.savez('heap_splats.npz', **res)
