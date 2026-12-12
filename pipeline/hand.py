"""Procedural cursive-looking scribble: lines of joined loops and humps, as stroke polylines in sheet UV space.
Not real words - a stand-in for handwriting. Returns list of strokes; each stroke = (N,2) array in [0,1]^2 (u along the
28 cm side, v along the 25 cm side)."""
import numpy as np, math, random

W, H = 0.28, 0.25


def _letter(rng, x, base, xh, slant):
    """One pseudo-letter: returns points (in metres on the sheet) and the advance."""
    kind = rng.choices(['hump', 'loop', 'asc', 'desc', 'o', 'i', 'e'], [3, 2, 1.6, 1.2, 2, 1.5, 2.5])[0]
    w = xh * rng.uniform(0.55, 0.95)
    pts = []
    def add(tx, ty):
        pts.append((x + tx * w + slant * ty * xh, base + ty * xh))
    if kind == 'hump':               # n / m / u shapes
        n = rng.choice([1, 1, 2])
        up = rng.random() < 0.6
        for k in range(n):
            for t in np.linspace(0, 1, 7):
                yy = math.sin(t * math.pi)
                add((k + t) / n, yy * 0.9 if up else 0.9 - yy * 0.9)
    elif kind == 'loop' or kind == 'asc':    # l / b / h / f : tall loop
        hgt = rng.uniform(1.7, 2.3) if kind == 'asc' else rng.uniform(1.2, 1.7)
        for t in np.linspace(0, 1, 12):
            a = t * 2 * math.pi
            add(0.35 + 0.28 * math.sin(a) + 0.4 * t, hgt * 0.5 * (1 - math.cos(a)))
    elif kind == 'desc':             # g / y / j : loop below the line
        for t in np.linspace(0, 1, 6):
            add(0.5 * t, 0.8 * math.sin(t * math.pi))
        for t in np.linspace(0, 1, 11):
            a = t * 2 * math.pi
            add(0.5 - 0.3 * math.sin(a) + 0.5 * t, -0.65 * (1 - math.cos(a)))
    elif kind == 'o':
        for t in np.linspace(0, 1.15, 12):
            a = t * 2 * math.pi + math.pi / 2
            add(0.5 + 0.42 * math.cos(a) + 0.15 * t, 0.45 + 0.45 * math.sin(a))
    elif kind == 'i':
        for t in np.linspace(0, 1, 5):
            add(0.5 * t, 0.85 * math.sin(t * math.pi * 0.5))
        for t in np.linspace(0, 1, 4):
            add(0.5 + 0.3 * t, 0.85 * (1 - t))
        w *= 0.7
    else:                            # e : small loop
        for t in np.linspace(0, 1, 10):
            a = t * 2 * math.pi
            add(0.3 + 0.3 * math.sin(a) + 0.5 * t, 0.42 * (1 - math.cos(a)))
    return pts, w * rng.uniform(1.0, 1.25)


def sheet_strokes(seed, n_lines=None):
    rng = random.Random(seed)
    strokes = []
    xh = rng.uniform(0.0042, 0.0058)             # x-height in metres
    n_lines = n_lines or rng.randint(9, 13)
    pitch = (H - 0.035) / n_lines
    slant = rng.uniform(0.15, 0.4)
    tilt = rng.uniform(-0.03, 0.03)
    for li in range(n_lines):
        base0 = H - 0.022 - li * pitch
        x = 0.018 + rng.uniform(0, 0.012) + (0.03 if rng.random() < 0.15 else 0)
        # poem-like: ragged line lengths
        x_end = W - 0.02 - rng.uniform(0, 0.12) * (1 if rng.random() < 0.75 else 2.0)
        if rng.random() < 0.08:
            continue                              # stanza break
        while x < x_end:
            nlet = rng.randint(1, 8)
            word = []
            for _ in range(nlet):
                base = base0 + tilt * x + rng.gauss(0, xh * 0.05)
                pts, adv = _letter(rng, x, base, xh, slant)
                word.extend(pts)
                x += adv
                if x > x_end + 0.01:
                    break
            if len(word) > 3:
                a = np.array(word)
                a += np.random.default_rng(seed * 977 + len(strokes)).normal(0, xh * 0.035, a.shape)
                strokes.append(a)
                if rng.random() < 0.25:           # t-cross / i-dot fleck
                    cx = a[:, 0].mean() + rng.uniform(-1, 1) * xh
                    cy = base0 + tilt * x + xh * rng.uniform(1.3, 1.9)
                    strokes.append(np.array([[cx - xh * 0.5, cy], [cx + xh * 0.5, cy + xh * 0.1]]))
            x += xh * rng.uniform(0.9, 1.6)
    # occasional crossed-out word / underline
    if rng.random() < 0.5 and strokes:
        s = strokes[rng.randrange(len(strokes))]
        y = s[:, 1].mean()
        strokes.append(np.array([[s[:, 0].min(), y], [s[:, 0].max(), y + xh * 0.2]]))
    out = []
    for s in strokes:
        s = s.copy(); s[:, 0] /= W; s[:, 1] /= H
        if (s.min() > 0.01) and (s.max() < 0.99):
            out.append(s.astype(np.float32))
    return out


def draw_texture(strokes, color, size=1536, path=None):
    """RGBA ink texture (premultiplied-free), drawn with cairo."""
    import cairocffi as cairo
    wpx, hpx = size, int(size * H / W)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, wpx, hpx)
    cr = cairo.Context(surf)
    cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgba(color[0], color[1], color[2], 1.0)
    for pass_w, pass_a in ((0.0026, 0.22), (0.0011, 1.0)):       # soft bleed, then the line
        cr.set_line_width(pass_w / W * wpx)
        cr.set_source_rgba(color[0], color[1], color[2], pass_a)
        for s in strokes:
            cr.move_to(s[0, 0] * wpx, (1 - s[0, 1]) * hpx)
            for p in s[1:]:
                cr.line_to(p[0] * wpx, (1 - p[1]) * hpx)
            cr.stroke()
    buf = np.frombuffer(surf.get_data(), np.uint8).reshape(hpx, wpx, 4).copy()   # BGRA premultiplied
    a = buf[:, :, 3:4].astype(np.float32) / 255
    rgba = np.zeros((hpx, wpx, 4), np.uint8)
    rgba[:, :, 0] = int(color[0] * 255); rgba[:, :, 1] = int(color[1] * 255); rgba[:, :, 2] = int(color[2] * 255)
    rgba[:, :, 3] = buf[:, :, 3]
    if path:
        import cv2
        cv2.imwrite(path, cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
    return rgba


if __name__ == "__main__":
    import cv2
    s = sheet_strokes(3)
    print(len(s), sum(len(x) for x in s))
    im = draw_texture(s, (0.05, 0.12, 0.55))
    bg = np.full(im.shape[:2] + (3,), 245, np.uint8)
    a = im[:, :, 3:4] / 255.0
    out = (bg * (1 - a) + im[:, :, 2::-1] * a).astype(np.uint8)
    cv2.imwrite("handtest.jpg", cv2.resize(out, (900, int(900 * H / W)), interpolation=cv2.INTER_AREA))
