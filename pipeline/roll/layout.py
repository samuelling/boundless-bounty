"""Pack the crumple keyframes, lay out the stacks and the 365-piece wave, and write placeholder pages."""
import numpy as np, json, math, random, gzip
NX, NY, W, H = 96, 86, 0.28, 0.25
NS, NF = 12, 14
rng = random.Random(365); nrng = np.random.default_rng(365)

# ---------------------------------------------------------------- keyframes: [shape][frame][44][49][3], int16 in 1e-5 m
ii, jj = np.meshgrid(np.arange(NX + 1), np.arange(NY + 1))
flat = np.stack([(ii - NX / 2) * (W / NX), (jj - NY / 2) * (H / NY), np.zeros_like(ii, float)], -1)
frames = np.zeros((NS, NF, NY // 2 + 1, NX // 2 + 1, 3), np.float32)
R80 = []
for s in range(NS):
    f = np.fromfile(f'frames/s{s:02d}.f32', np.float32).reshape(NF - 1, NY + 1, NX + 1, 3)
    frames[s, 0] = flat[::2, ::2]
    frames[s, 1:] = f[:, ::2, ::2]
    R80.append(float(np.percentile(np.linalg.norm(f[-1].reshape(-1, 3), axis=1), 80)))
print('wad radii (80th pct)', np.round(R80, 3), 'max |coord|', float(np.abs(frames).max()))
q = np.clip(np.round(frames / 1e-5), -32767, 32767).astype('<i2')
with gzip.open('site/data/frames.bin.gz', 'wb') as fo: fo.write(q.tobytes())

# ---------------------------------------------------------------- the wave (y up, metres, life size)
N = 365
HMAX, XL, XC, XR, ZW = 1.18, -1.05, 0.50, 0.86, 0.66
def Hfull(x, z):
    if x < XL or x > XR or abs(z) > ZW: return 0.0
    if x <= XC: w = ((x - XL) / (XC - XL)) ** 1.45
    else: w = max(0.0, 1 - ((x - XC) / (XR - XC)) ** 1.7)
    zc = 0.10 * (x - XL) / (XC - XL)                       # the crest leans a little toward the back
    d = max(0.0, 1 - (abs(z + zc) / ZW) ** 2.3)
    return HMAX * w * d
AX, AZ = 0.25, 0.0                                         # the heap swells about this point
shape = [rng.randrange(NS) for _ in range(N)]
scale = [rng.uniform(0.92, 1.10) for _ in range(N)]
rad = np.array([R80[shape[k]] * scale[k] for k in range(N)])
OV = 0.80
P = np.zeros((N, 3))
def rest_y(x, z, r, n):
    y = 0.72 * r
    if n:
        d2 = (P[:n, 0] - x) ** 2 + (P[:n, 2] - z) ** 2
        R = (rad[:n] + r) * OV
        m = d2 < R * R
        if m.any(): y = max(y, float((P[:n, 1][m] + np.sqrt(R[m] ** 2 - d2[m])).max()))
    return y
for k in range(N):
    s = ((k + 1) / N) ** (1 / 3)
    best = None
    for _ in range(90):
        x = AX + (rng.uniform(XL, XR) - AX) * s; z = AZ + (rng.uniform(-ZW, ZW) - AZ) * s
        target = s * Hfull(AX + (x - AX) / s, AZ + (z - AZ) / s)
        if target <= 0.02: continue
        y = rest_y(x, z, rad[k], k)
        score = target - (y + rad[k]) + rng.uniform(0, 0.015)
        if best is None or score > best[0]: best = (score, x, y, z)
    P[k] = best[1:]
print('heap: height', round(float((P[:, 1] + rad).max()), 2), 'x', P[:, 0].min().round(2), P[:, 0].max().round(2), 'z', P[:, 2].min().round(2), P[:, 2].max().round(2))
# when each piece gets buried (for shading): the day the second later piece settles on top of it
cover = np.full(N, 9999.0)
for j in range(N):
    later = np.arange(j + 1, N)
    d = np.hypot(P[later, 0] - P[j, 0], P[later, 2] - P[j, 2])
    on = later[(d < 1.25 * rad[j]) & (P[later, 1] > P[j, 1] + 0.45 * rad[j])]
    if len(on) >= 2: cover[j] = float(on[1])
def rq():
    v = nrng.normal(size=4); v /= np.linalg.norm(v); return v
quat = np.array([rq() for _ in range(N)])
# pens: runs of blue and black
ink = []; cur = 1
while len(ink) < N:
    ink += [cur] * rng.randint(14, 34) if cur else [cur] * rng.randint(20, 48); cur = 1 - cur
ink = ink[:N]
rnd = lambda a, n: [round(float(v), n) for v in np.ravel(a)]
json.dump(dict(n=N, shapes=NS, frames=NF, gw=NX // 2 + 1, gh=NY // 2 + 1, sheet=[W, H], shape=shape, scale=rnd(scale, 3), rad=rnd(rad, 4),
               pile=rnd(P, 4), quat=rnd(quat, 4), cover=rnd(cover, 0), ink=ink), open('site/data/layout.json', 'w'), separators=(',', ':'))

# ---------------------------------------------------------------- placeholder pages (nonsense, to be replaced by the real text)
ON = ['', '', 'b', 'c', 'd', 'f', 'g', 'h', 'l', 'm', 'n', 'p', 'r', 's', 't', 'v', 'w', 'br', 'cl', 'dr', 'fl', 'gr', 'pl', 'sh', 'sl', 'st', 'th', 'tr', 'wh']
VO = ['a', 'e', 'i', 'o', 'u', 'a', 'e', 'o', 'ea', 'ou', 'ai', 'oo', 'ie']
CO = ['', '', '', 'n', 'r', 's', 't', 'l', 'm', 'nd', 'st', 'rn', 'ng', 'sh', 'th']
SMALL = ['a', 'o', 'un', 'the', 'ib', 'en', 'ot', 'af', 'wi', 'nor', 'esh']
def word():
    if rng.random() < 0.28: return rng.choice(SMALL)
    return ''.join(rng.choice(ON) + rng.choice(VO) + rng.choice(CO) for _ in range(rng.choices([1, 2, 3], [5, 4, 1])[0]))
def line(a, b):
    w = [word() for _ in range(rng.randint(a, b))]
    if rng.random() < 0.15: w[rng.randrange(len(w))] += rng.choice([',', ',', ';', ' —'])
    return ' '.join(w)
pages = []
for d in range(N):
    out = []
    if rng.random() < 0.55:                               # a poem: short lines, stanzas
        for _ in range(rng.randint(2, 4)):
            out += [line(2, 6) for _ in range(rng.randint(2, 5))] + ['']
    else:                                                 # a run-on paragraph or two
        for _ in range(rng.randint(1, 3)):
            out += [' '.join(line(5, 12) + rng.choice(['', '', '.', '...', ' and'])
                             for _ in range(rng.randint(3, 7))), '']
    pages.append('\n'.join(out).strip())
open('site/data/pages.txt', 'w').write('\n---\n'.join(pages) + '\n')
print('pages', len(pages), 'sample:\n' + pages[3][:240])
