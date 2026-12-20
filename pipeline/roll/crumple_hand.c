// Crumple a sheet the way a hand does: grab the middle, gather it into the fist, knead it from a few
// directions, let go. Position-based cloth with self-collision; writes centred keyframes.
// usage: crumple_hand NX NY W H seed rfinal out.f32
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
static unsigned long long s_;
static float rnd(void){ s_ = s_ * 6364136223846793005ULL + 1442695040888963407ULL; return (float)((s_ >> 33) & 0xFFFFFF) / 16777216.0f; }
static float vnoise(float x, float y, int seed){
  int xi = (int)floorf(x), yi = (int)floorf(y); float fx = x - xi, fy = y - yi;
  float v[4]; for (int k = 0; k < 4; k++){ unsigned h = (unsigned)(xi + (k & 1)) * 374761393u + (unsigned)(yi + (k >> 1)) * 668265263u + (unsigned)seed * 2246822519u;
    h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; v[k] = (h & 0xFFFF) / 32768.0f - 1.0f; }
  fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
  return (v[0] * (1 - fx) + v[1] * fx) * (1 - fy) + (v[2] * (1 - fx) + v[3] * fx) * fy; }
static float sstep(float a, float b, float x){ float t = (x - a) / (b - a); t = t < 0 ? 0 : t > 1 ? 1 : t; return t * t * (3 - 2 * t); }
int main(int argc, char **argv){
  int NX = atoi(argv[1]), NY = atoi(argv[2]); float W = atof(argv[3]), H = atof(argv[4]); int seed = atoi(argv[5]); float RF = atof(argv[6]);
  s_ = 88172645463325252ULL + (unsigned long long)seed * 7919ULL; for (int i = 0; i < 8; i++) rnd();
  int nx = NX + 1, ny = NY + 1, n = nx * ny; float h = W / NX, hy = H / NY;
  float *p = malloc(sizeof(float) * n * 3), *q = malloc(sizeof(float) * n * 3), *v = calloc(n * 3, sizeof(float)), *wg = malloc(sizeof(float) * n);
  // where the hand takes hold: near the middle, never dead centre
  float gx = (rnd() - .5f) * 0.07f, gy = (rnd() - .5f) * 0.06f;
  for (int j = 0; j < ny; j++) for (int i = 0; i < nx; i++){ float x = (i - NX * .5f) * h, y = (j - NY * .5f) * hy;
    float z = 0.004f * vnoise(x * 30, y * 30, seed) + 0.002f * vnoise(x * 90, y * 90, seed + 9);      // a towel is never quite flat
    float *o = p + (j * nx + i) * 3; o[0] = x; o[1] = y; o[2] = z;
    float d = sqrtf((x - gx) * (x - gx) + (y - gy) * (y - gy)); wg[j * nx + i] = d < 0.04f ? 1 - d / 0.04f : 0; }
  int maxc = n * 8, nc = 0; int *ca_ = malloc(sizeof(int) * maxc), *cb_ = malloc(sizeof(int) * maxc); float *cl = malloc(sizeof(float) * maxc), *ck = malloc(sizeof(float) * maxc);
  #define ADD(a,b,L,K) { ca_[nc]=a; cb_[nc]=b; cl[nc]=L; ck[nc]=K; nc++; }
  for (int j = 0; j < ny; j++) for (int i = 0; i < nx; i++){ int a = j * nx + i;
    if (i + 1 < nx) ADD(a, a + 1, h, 1.0f)
    if (j + 1 < ny) ADD(a, a + nx, hy, 1.0f)
    if (i + 1 < nx && j + 1 < ny){ ADD(a, a + nx + 1, sqrtf(h*h+hy*hy), 0.6f) ADD(a + 1, a + nx, sqrtf(h*h+hy*hy), 0.6f) }
    if (i + 2 < nx) ADD(a, a + 2, 2 * h, 0.035f)
    if (j + 2 < ny) ADD(a, a + 2 * nx, 2 * hy, 0.035f) }
  float rad = 0.62f * h, cell = 2 * rad; int HS = 1 << 18; int *head = malloc(sizeof(int) * HS), *next = malloc(sizeof(int) * n);
  // the fist's own axes (so the squeezes aren't lined up with the sheet)
  float a1 = rnd() * 6.283f, a2 = rnd() * 6.283f, a3 = rnd() * 6.283f;
  float c1 = cosf(a1), s1 = sinf(a1), c2 = cosf(a2), s2 = sinf(a2), c3 = cosf(a3), s3 = sinf(a3);
  float M[3][3] = {{c1*c2, c1*s2*s3 - s1*c3, c1*s2*c3 + s1*s3}, {s1*c2, s1*s2*s3 + c1*c3, s1*s2*c3 - c1*s3}, {-s2, c2*s3, c2*c3}};
  float ph0 = rnd() * 6.283f, squeezes = 2.5f + rnd();
  int steps = 540, GRAB = 120, KNEAD = 420;
  static const int dump[] = {20, 40, 60, 80, 100, 120, 150, 180, 210, 240, 270, 300, 330, 360, 390, 420, 470, 539}; int nd = 18, di = 0;
  FILE *fo = fopen(argv[7], "wb");
  float cen[3] = {gx, gy, 0};
  for (int s = 0; s < steps; s++){
    memcpy(q, p, sizeof(float) * n * 3);
    for (int i = 0; i < n * 3; i++){ v[i] *= 0.90f; p[i] += v[i]; }
    float pull = -0.085f * sstep(0, GRAB, s);                      // the grabbed patch is drawn back into the palm
    float kn = sstep(GRAB * 0.8f, KNEAD, s);                       // the fist closes
    float rb = 0.27f - 0.10f * sstep(0, GRAB, s) + (RF - 0.17f) * kn;   // fingers come in around the sheet, then close
    float th = ph0 + 6.2832f * squeezes * (float)(s - GRAB) / (KNEAD - GRAB), amp = 0.42f * sstep(GRAB * 0.8f, GRAB * 1.5f, s) * (1 - sstep(KNEAD - 20, KNEAD + 40, s));
    float rr[3] = {rb * (1 + amp * cosf(th)), rb * (1 + amp * cosf(th + 2.094f)), rb * (1 + amp * cosf(th + 4.189f))};
    float rel = s > KNEAD ? 1 + 0.17f * sstep(KNEAD, steps, s) : 1; for (int k = 0; k < 3; k++) rr[k] *= rel;
    // in the grab the fingers close around the sheet's plane first (it gathers like a cone), so keep the palm axis roomy
    float cone = 1 - sstep(GRAB * 0.5f, GRAB * 1.6f, s);
    float tgt[3] = {gx, gy, pull};
    if (s > GRAB){ float c[3] = {0,0,0}; for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) c[k] += p[i*3+k] / n; for (int k = 0; k < 3; k++) cen[k] += 0.05f * (c[k] - cen[k]); }
    else { cen[0] = gx; cen[1] = gy; cen[2] = pull * 0.5f; }
    for (int it = 0; it < 10; it++){
      for (int c = 0; c < nc; c++){ float *a = p + ca_[c] * 3, *b = p + cb_[c] * 3; float dx = b[0]-a[0], dy = b[1]-a[1], dz = b[2]-a[2];
        float d = sqrtf(dx*dx+dy*dy+dz*dz) + 1e-9f; float L = cl[c];
        if (ck[c] < 0.1f && d > L) continue;
        float f = 0.5f * ck[c] * (d - L) / d; a[0] += dx*f; a[1] += dy*f; a[2] += dz*f; b[0] -= dx*f; b[1] -= dy*f; b[2] -= dz*f; }
      if (s < KNEAD) for (int i = 0; i < n; i++) if (wg[i] > 0){ float *a = p + i * 3, w = 0.30f * wg[i] * (1 - 0.7f * kn); for (int k = 0; k < 3; k++) a[k] += (tgt[k] - a[k]) * w; }
      for (int i = 0; i < n; i++){ float *a = p + i * 3; float d[3] = {a[0]-cen[0], a[1]-cen[1], a[2]-cen[2]};
        float l[3]; for (int k = 0; k < 3; k++) l[k] = M[0][k]*d[0] + M[1][k]*d[1] + M[2][k]*d[2];      // into the fist's frame
        float e[3] = {rr[0], rr[1], rr[2]};
        if (cone > 0){ // blend toward a squat ellipsoid about the sheet normal while gathering
          float x = d[0] / (rb * (1 - 0.25f * cone)), y = d[1] / (rb * (1 - 0.25f * cone)), z = d[2] / (rb * (1 + 0.9f * cone)); float r = sqrtf(x*x+y*y+z*z);
          if (r > 1){ float f = 1 / r; a[0] = cen[0] + d[0]*f; a[1] = cen[1] + d[1]*f; a[2] = cen[2] + d[2]*f; }
          if (cone >= 1) continue; d[0] = a[0]-cen[0]; d[1] = a[1]-cen[1]; d[2] = a[2]-cen[2]; for (int k = 0; k < 3; k++) l[k] = M[0][k]*d[0] + M[1][k]*d[1] + M[2][k]*d[2];
          for (int k = 0; k < 3; k++) e[k] = e[k] * (1 + 1.5f * cone); }
        float x = l[0] / e[0], y = l[1] / e[1], z = l[2] / e[2]; float r = sqrtf(x*x+y*y+z*z);
        if (r > 1){ float f = 1 / r; l[0] *= f; l[1] *= f; l[2] *= f; for (int k = 0; k < 3; k++) a[k] = cen[k] + M[k][0]*l[0] + M[k][1]*l[1] + M[k][2]*l[2]; } }
      if (it % 2 == 0){
        memset(head, -1, sizeof(int) * HS);
        for (int i = 0; i < n; i++){ float *a = p + i * 3; int cx = (int)floorf(a[0]/cell), cy = (int)floorf(a[1]/cell), cz = (int)floorf(a[2]/cell);
          unsigned hsh = ((unsigned)cx * 73856093u ^ (unsigned)cy * 19349663u ^ (unsigned)cz * 83492791u) & (HS - 1); next[i] = head[hsh]; head[hsh] = i; }
        for (int i = 0; i < n; i++){ float *a = p + i * 3; int cx = (int)floorf(a[0]/cell), cy = (int)floorf(a[1]/cell), cz = (int)floorf(a[2]/cell); int ii = i % nx, ij = i / nx;
          for (int ox = -1; ox <= 1; ox++) for (int oy = -1; oy <= 1; oy++) for (int oz = -1; oz <= 1; oz++){
            unsigned hsh = ((unsigned)(cx+ox) * 73856093u ^ (unsigned)(cy+oy) * 19349663u ^ (unsigned)(cz+oz) * 83492791u) & (HS - 1);
            for (int j = head[hsh]; j >= 0; j = next[j]){ if (j <= i) continue; int ji = j % nx, jj = j / nx; if (abs(ji - ii) <= 2 && abs(jj - ij) <= 2) continue;
              float *b = p + j * 3; float dx = b[0]-a[0], dy = b[1]-a[1], dz = b[2]-a[2]; float d2 = dx*dx+dy*dy+dz*dz; if (d2 >= cell*cell || d2 < 1e-12f) continue;
              float d = sqrtf(d2); float f = 0.5f * (d - cell) / d; a[0] += dx*f; a[1] += dy*f; a[2] += dz*f; b[0] -= dx*f; b[1] -= dy*f; b[2] -= dz*f; } } }
      }
    }
    for (int i = 0; i < n * 3; i++) v[i] = p[i] - q[i];
    if (di < nd && s == dump[di]){ di++;
      // keep the hand's own motion out of it: frames are centred, the viewer moves the hand
      float c[3] = {0,0,0}; for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) c[k] += p[i*3+k] / n;
      float blend = sstep(0, GRAB, s);   // early on stay anchored to the sheet's own centre so the first frames don't slide
      for (int i = 0; i < n; i++){ float o[3] = {p[i*3] - c[0] * blend, p[i*3+1] - c[1] * blend, p[i*3+2] - c[2] * blend}; fwrite(o, sizeof(float), 3, fo); } }
  }
  fclose(fo); return 0;
}
