"""Pack the crumple keyframes, give each day its wad shape, size and pen, and write placeholder pages.
Where the wads end up is not decided here: the page throws them and lets physics settle the pile."""
import numpy as np, json, math, random, gzip
NX, NY, W, H = 96, 86, 0.28, 0.25
NS, NF = 12, 19
rng = random.Random(365); nrng = np.random.default_rng(365)

# ---------------------------------------------------------------- keyframes: [shape][frame][44][49][3], int16 in 1e-5 m
ii, jj = np.meshgrid(np.arange(NX + 1), np.arange(NY + 1))
flat = np.stack([(ii - NX / 2) * (W / NX), (jj - NY / 2) * (H / NY), np.zeros_like(ii, float)], -1)
frames = np.zeros((NS, NF, NY // 2 + 1, NX // 2 + 1, 3), np.float32)
R80 = []
for s in range(NS):
    f = np.fromfile(f'frames2/s{s:02d}.f32', np.float32).reshape(NF - 1, NY + 1, NX + 1, 3)
    frames[s, 0] = flat[::2, ::2]
    frames[s, 1:] = f[:, ::2, ::2]
    R80.append(float(np.percentile(np.linalg.norm(f[-1].reshape(-1, 3), axis=1), 80)))
print('wad radii (80th pct)', np.round(R80, 3), 'max |coord|', float(np.abs(frames).max()))
q = np.clip(np.round(frames / 1e-5), -32767, 32767).astype('<i2')
with gzip.open('site/data/frames.bin.gz', 'wb') as fo: fo.write(q.tobytes())

N = 365
shape = [rng.randrange(NS) for _ in range(N)]
scale = [rng.uniform(0.92, 1.10) for _ in range(N)]
rad = np.array([R80[shape[k]] * scale[k] for k in range(N)])      # the ball each wad is, to the physics
# pens: runs of blue and black
ink = []; cur = 1
while len(ink) < N:
    ink += [cur] * rng.randint(14, 34) if cur else [cur] * rng.randint(20, 48); cur = 1 - cur
ink = ink[:N]
rnd = lambda a, n: [round(float(v), n) for v in np.ravel(a)]
json.dump(dict(n=N, shapes=NS, frames=NF, gw=NX // 2 + 1, gh=NY // 2 + 1, sheet=[W, H], shape=shape, scale=rnd(scale, 3), rad=rnd(rad, 4),
               ink=ink), open('site/data/layout.json', 'w'), separators=(',', ':'))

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
