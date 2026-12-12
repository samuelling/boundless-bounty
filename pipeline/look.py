import numpy as np, subprocess, cv2, sys
def render(rec, eye, tgt, up, out, W=640, H=520, fov=50, bg=(0.6,0.7,0.8)):
    rec.astype(np.float32).tofile('/tmp/_v.bin')
    subprocess.run(['./splatrender','/tmp/_v.bin','/tmp/_v.ppm',str(W),str(H),str(fov),*map(str,eye),*map(str,tgt),*map(str,up),*map(str,bg)],check=True)
    im = cv2.imread('/tmp/_v.ppm'); 
    if out: cv2.imwrite(out, im)
    return im
def rec_of(d):
    return np.concatenate([d['pos'],d['scale'],d['quat'],np.clip(d['rgb'],0,1),d['alpha'][:,None]],1).astype(np.float32)
