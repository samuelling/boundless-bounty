"""Minimal .spz (Niantic gaussian splat, v2/v3) reader/writer. Coordinates stay in the file's RUB frame (y up)."""
import gzip, struct, numpy as np

SH_C0 = 0.28209479177387814


def load(path):
    raw = gzip.open(path, 'rb').read()
    magic, ver, n, shdeg, frac, flags, _ = struct.unpack("<IIIBBBB", raw[:16])
    assert magic == 0x5053474e and ver in (2, 3), (hex(magic), ver)
    b = np.frombuffer(raw, np.uint8, offset=16)
    o = 0
    p = b[o:o + n * 9].reshape(n, 3, 3).astype(np.int32); o += n * 9
    fixed = p[:, :, 0] | (p[:, :, 1] << 8) | (p[:, :, 2] << 16)
    fixed = np.where(fixed & 0x800000, fixed - 0x1000000, fixed)
    pos = fixed.astype(np.float32) / (1 << frac)
    alpha = b[o:o + n].astype(np.float32) / 255.0; o += n
    col = b[o:o + n * 3].reshape(n, 3).astype(np.float32); o += n * 3
    rgb = 0.5 + SH_C0 * (col / 255.0 - 0.5) / 0.15
    scale = np.exp(b[o:o + n * 3].reshape(n, 3).astype(np.float32) / 16.0 - 10.0); o += n * 3
    if ver == 3:
        r = b[o:o + n * 4].reshape(n, 4).astype(np.uint32); o += n * 4
        comp = r[:, 0] | (r[:, 1] << 8) | (r[:, 2] << 16) | (r[:, 3] << 24)
        largest = (comp >> 30).astype(np.int64)
        q = np.zeros((n, 4), np.float32)
        idx = np.arange(n)
        c = comp.copy()
        for i in (3, 2, 1, 0):
            use = largest != i
            mag = (c & 511).astype(np.float32); neg = (c >> 9) & 1
            v = np.sqrt(0.5) * mag / 511.0
            v = np.where(neg == 1, -v, v)
            q[use, i] = v[use]
            c = np.where(use, c >> 10, c)
        q[idx, largest] = np.sqrt(np.clip(1.0 - (q ** 2).sum(1), 0, 1))
    else:
        r = b[o:o + n * 3].reshape(n, 3).astype(np.float32); o += n * 3
        xyz = r / 127.5 - 1.0
        w = np.sqrt(np.clip(1.0 - (xyz ** 2).sum(1), 0, 1))
        q = np.concatenate([xyz, w[:, None]], 1).astype(np.float32)
    shn = {0: 0, 1: 3, 2: 8, 3: 15}[shdeg]
    sh = b[o:o + n * shn * 3].reshape(n, shn, 3).copy() if shn else None
    return dict(pos=pos, alpha=alpha, rgb=rgb, scale=scale, quat=q, sh=sh, shdeg=shdeg, frac=frac, flags=flags)


def save(path, pos, alpha, rgb, scale, quat, sh=None, shdeg=0, frac=12, flags=1):
    """quat is xyzw. sh is uint8 (n, k, 3) already in spz encoding (128 = zero) or None."""
    n = len(pos)
    hdr = struct.pack("<IIIBBBB", 0x5053474e, 3, n, shdeg, frac, flags, 0)
    fixed = np.round(pos.astype(np.float64) * (1 << frac)).astype(np.int64)
    fixed = np.clip(fixed, -(1 << 23), (1 << 23) - 1) & 0xFFFFFF
    p = np.stack([fixed & 255, (fixed >> 8) & 255, (fixed >> 16) & 255], -1).astype(np.uint8).reshape(n, 9)
    a = np.clip(np.round(alpha * 255), 0, 255).astype(np.uint8)
    c = np.clip(np.round((((rgb - 0.5) / SH_C0) * 0.15 + 0.5) * 255), 0, 255).astype(np.uint8)
    s = np.clip(np.round((np.log(np.maximum(scale, 1e-9)) + 10.0) * 16.0), 0, 255).astype(np.uint8)
    q = quat / np.linalg.norm(quat, axis=1, keepdims=True)
    largest = np.abs(q).argmax(1)
    idx = np.arange(n)
    q = np.where(q[idx, largest][:, None] < 0, -q, q)
    comp = largest.astype(np.uint64)
    for i in range(4):
        use = largest != i
        mag = np.clip(np.round(np.abs(q[:, i]) / np.sqrt(0.5) * 511), 0, 511).astype(np.uint64)
        neg = (q[:, i] < 0).astype(np.uint64)
        comp = np.where(use, (comp << np.uint64(10)) | (neg << np.uint64(9)) | mag, comp)
    comp = comp.astype(np.uint32)
    r = np.stack([comp & 255, (comp >> 8) & 255, (comp >> 16) & 255, (comp >> 24) & 255], -1).astype(np.uint8)
    parts = [hdr, p.tobytes(), a.tobytes(), c.tobytes(), s.tobytes(), r.tobytes()]
    if shdeg:
        parts.append(sh.astype(np.uint8).tobytes())
    with gzip.open(path, 'wb', compresslevel=6) as f:
        f.write(b"".join(parts))
