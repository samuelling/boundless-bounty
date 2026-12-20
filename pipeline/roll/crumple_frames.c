// Crumple a flat sheet into a wad: position-based dynamics, shrinking ellipsoid "hand", self-collision.
// usage: crumple NX NY W H seed rx ry rz out.f32   (rx,ry,rz = final ellipsoid radii, metres)
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
static unsigned long long s_;
static float rnd(void){ s_ = s_ * 6364136223846793005ULL + 1442695040888963407ULL; return (float)((s_ >> 33) & 0xFFFFFF) / 16777216.0f; }
static float vnoise(float x, float y, int seed){ // cheap value noise
  int xi = (int)floorf(x), yi = (int)floorf(y); float fx = x - xi, fy = y - yi;
  float v[4]; for (int k = 0; k < 4; k++){ unsigned h = (unsigned)(xi + (k & 1)) * 374761393u + (unsigned)(yi + (k >> 1)) * 668265263u + (unsigned)seed * 2246822519u;
    h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; v[k] = (h & 0xFFFF) / 32768.0f - 1.0f; }
  fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
  return (v[0] * (1 - fx) + v[1] * fx) * (1 - fy) + (v[2] * (1 - fx) + v[3] * fx) * fy; }
int main(int argc, char **argv){
  int NX = atoi(argv[1]), NY = atoi(argv[2]); float W = atof(argv[3]), H = atof(argv[4]); int seed = atoi(argv[5]);
  float RX = atof(argv[6]), RY = atof(argv[7]), RZ = atof(argv[8]);
  s_ = 88172645463325252ULL + (unsigned long long)seed * 7919ULL; for (int i = 0; i < 8; i++) rnd();
  int nx = NX + 1, ny = NY + 1, n = nx * ny; float h = W / NX;
  float *p = malloc(sizeof(float) * n * 3), *q = malloc(sizeof(float) * n * 3), *v = calloc(n * 3, sizeof(float));
  // random initial orientation + rumple
  float ax = 0, ay = 0; rnd(); rnd(); float ca = cosf(ax), sa = sinf(ax), cb = cosf(ay), sb = sinf(ay);
  for (int j = 0; j < ny; j++) for (int i = 0; i < nx; i++){ float x = (i - NX * .5f) * h, y = (j - NY * .5f) * (H / NY);
    float z = 0.03f * vnoise(x * 14 + 3, y * 14 + 7, seed) + 0.015f * vnoise(x * 37, y * 37, seed + 5) + 0.007f * vnoise(x * 90, y * 90, seed + 9) + 0.003f * vnoise(x * 210, y * 210, seed + 13);
    float y2 = y * ca - z * sa, z2 = y * sa + z * ca; float x3 = x * cb + z2 * sb, z3 = -x * sb + z2 * cb;
    float *o = p + (j * nx + i) * 3; o[0] = x3; o[1] = y2; o[2] = z3; }
  // constraints
  int maxc = n * 8, nc = 0; int *ca_ = malloc(sizeof(int) * maxc), *cb_ = malloc(sizeof(int) * maxc); float *cl = malloc(sizeof(float) * maxc), *ck = malloc(sizeof(float) * maxc);
  float hy = H / NY;
  #define ADD(a,b,L,K) { ca_[nc]=a; cb_[nc]=b; cl[nc]=L; ck[nc]=K; nc++; }
  for (int j = 0; j < ny; j++) for (int i = 0; i < nx; i++){ int a = j * nx + i;
    if (i + 1 < nx) ADD(a, a + 1, h, 1.0f)
    if (j + 1 < ny) ADD(a, a + nx, hy, 1.0f)
    if (i + 1 < nx && j + 1 < ny){ ADD(a, a + nx + 1, sqrtf(h*h+hy*hy), 0.6f) ADD(a + 1, a + nx, sqrtf(h*h+hy*hy), 0.6f) }
    if (i + 2 < nx) ADD(a, a + 2, 2 * h, 0.035f)      // weak bending: paper towel creases easily
    if (j + 2 < ny) ADD(a, a + 2 * nx, 2 * hy, 0.035f) }
  float rad = 0.62f * h;            // particle radius for self collision
  float cell = 2 * rad; int HS = 1 << 18; int *head = malloc(sizeof(int) * HS), *next = malloc(sizeof(int) * n);
  int steps = 420; float dt = 1.0f;
  float cx0 = (rnd() - .5f) * 0.05f, cy0 = (rnd() - .5f) * 0.05f, cz0 = (rnd() - .5f) * 0.02f;
  FILE *fo = fopen(argv[9], "wb");
  static const int dump[] = {30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 336, 380, 419}; int nd = 13, di = 0;
  for (int s = 0; s < steps; s++){
    float k = (float)s / steps; float sh = k < 0.8f ? k / 0.8f : 1.0f; sh = sh * sh * (3 - 2 * sh);
    float grow = k > 0.86f ? 1.0f + (k - 0.86f) * 1.6f : 1.0f;     // let go: springs back a little
    float big = 0.20f; float rx = (big + (RX - big) * sh) * grow, ry = (big + (RY - big) * sh) * grow, rz = (big + (RZ - big) * sh) * grow;
    memcpy(q, p, sizeof(float) * n * 3);
    for (int i = 0; i < n * 3; i++){ v[i] *= 0.90f; p[i] += v[i] * dt; }
    for (int it = 0; it < 10; it++){
      for (int c = 0; c < nc; c++){ float *a = p + ca_[c] * 3, *b = p + cb_[c] * 3; float dx = b[0]-a[0], dy = b[1]-a[1], dz = b[2]-a[2];
        float d = sqrtf(dx*dx+dy*dy+dz*dz) + 1e-9f; float L = cl[c];
        if (ck[c] < 0.1f && d > L) continue;           // bending links only resist folding flat
        float f = 0.5f * ck[c] * (d - L) / d; a[0] += dx*f; a[1] += dy*f; a[2] += dz*f; b[0] -= dx*f; b[1] -= dy*f; b[2] -= dz*f; }
      // hand
      for (int i = 0; i < n; i++){ float *a = p + i * 3; float x = (a[0]-cx0)/rx, y = (a[1]-cy0)/ry, z = (a[2]-cz0)/rz; float r = sqrtf(x*x+y*y+z*z);
        if (r > 1.0f){ float f = 1.0f / r; a[0] = cx0 + (a[0]-cx0)*f; a[1] = cy0 + (a[1]-cy0)*f; a[2] = cz0 + (a[2]-cz0)*f; } }
      if (it % 2 == 0){ // self collision
        memset(head, -1, sizeof(int) * HS);
        for (int i = 0; i < n; i++){ float *a = p + i * 3; int gx = (int)floorf(a[0]/cell), gy = (int)floorf(a[1]/cell), gz = (int)floorf(a[2]/cell);
          unsigned hsh = ((unsigned)gx * 73856093u ^ (unsigned)gy * 19349663u ^ (unsigned)gz * 83492791u) & (HS - 1); next[i] = head[hsh]; head[hsh] = i; }
        for (int i = 0; i < n; i++){ float *a = p + i * 3; int gx = (int)floorf(a[0]/cell), gy = (int)floorf(a[1]/cell), gz = (int)floorf(a[2]/cell); int ii = i % nx, ij = i / nx;
          for (int ox = -1; ox <= 1; ox++) for (int oy = -1; oy <= 1; oy++) for (int oz = -1; oz <= 1; oz++){
            unsigned hsh = ((unsigned)(gx+ox) * 73856093u ^ (unsigned)(gy+oy) * 19349663u ^ (unsigned)(gz+oz) * 83492791u) & (HS - 1);
            for (int j = head[hsh]; j >= 0; j = next[j]){ if (j <= i) continue; int ji = j % nx, jj = j / nx; if (abs(ji - ii) <= 2 && abs(jj - ij) <= 2) continue;
              float *b = p + j * 3; float dx = b[0]-a[0], dy = b[1]-a[1], dz = b[2]-a[2]; float d2 = dx*dx+dy*dy+dz*dz; if (d2 >= cell*cell || d2 < 1e-12f) continue;
              float d = sqrtf(d2); float f = 0.5f * (d - cell) / d; a[0] += dx*f; a[1] += dy*f; a[2] += dz*f; b[0] -= dx*f; b[1] -= dy*f; b[2] -= dz*f; } } }
      }
    }
    for (int i = 0; i < n * 3; i++) v[i] = (p[i] - q[i]) / dt;
    if (di < nd && s == dump[di]) { di++;
      float c[3] = {0,0,0}; for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) c[k] += p[i*3+k] / n;
      for (int i = 0; i < n; i++) { float o[3] = {p[i*3]-c[0], p[i*3+1]-c[1], p[i*3+2]-c[2]}; fwrite(o, sizeof(float), 3, fo); } }
  }
  fclose(fo); return 0;
  float c[3] = {0,0,0}; for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) c[k] += p[i*3+k] / n;
  for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) p[i*3+k] -= c[k];
  FILE *f = fopen(argv[9], "wb"); fwrite(p, sizeof(float), n * 3, f); fclose(f); return 0;
}
