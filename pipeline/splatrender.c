// Still-image gaussian splat rasterizer (EWA, back-to-front alpha blending).
// in: binary file of N records x 14 float32: pos3 scale3 quat4(xyzw) rgb3 alpha
// usage: splatrender in.bin out.ppm W H fovy_deg ex ey ez tx ty tz upx upy upz [bg r g b]
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
typedef struct { float z; int i; } ZI;
static int cmp(const void *a, const void *b) { float d = ((ZI*)b)->z - ((ZI*)a)->z; return d > 0 ? 1 : d < 0 ? -1 : 0; }
static void cross(const float *a, const float *b, float *o){o[0]=a[1]*b[2]-a[2]*b[1];o[1]=a[2]*b[0]-a[0]*b[2];o[2]=a[0]*b[1]-a[1]*b[0];}
static void norm(float *a){float l=sqrtf(a[0]*a[0]+a[1]*a[1]+a[2]*a[2]);a[0]/=l;a[1]/=l;a[2]/=l;}
int main(int argc, char **argv) {
  if (argc < 15) { fprintf(stderr, "args\n"); return 1; }
  FILE *f = fopen(argv[1], "rb"); fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
  int n = sz / (14 * 4); float *d = malloc(sz); if (fread(d, 1, sz, f) != (size_t)sz) return 1; fclose(f);
  int W = atoi(argv[3]), H = atoi(argv[4]); float fovy = atof(argv[5]) * M_PI / 180;
  float e[3] = {atof(argv[6]), atof(argv[7]), atof(argv[8])}, t[3] = {atof(argv[9]), atof(argv[10]), atof(argv[11])};
  float up[3] = {atof(argv[12]), atof(argv[13]), atof(argv[14])};
  float bg[3] = {1, 1, 1}; if (argc >= 18) { bg[0] = atof(argv[15]); bg[1] = atof(argv[16]); bg[2] = atof(argv[17]); }
  float fw[3] = {t[0]-e[0], t[1]-e[1], t[2]-e[2]}; norm(fw);
  float rt[3]; cross(fw, up, rt); norm(rt); float u2[3]; cross(rt, fw, u2);
  float foc = 0.5f * H / tanf(fovy / 2);
  ZI *zi = malloc(sizeof(ZI) * n); int m = 0;
  for (int i = 0; i < n; i++) { float *p = d + i * 14; float v[3] = {p[0]-e[0], p[1]-e[1], p[2]-e[2]};
    float z = v[0]*fw[0]+v[1]*fw[1]+v[2]*fw[2]; if (z > 0.05f) { zi[m].z = z; zi[m].i = i; m++; } }
  qsort(zi, m, sizeof(ZI), cmp);
  float *img = malloc(sizeof(float) * W * H * 3);
  for (int i = 0; i < W * H; i++) { img[i*3] = bg[0]; img[i*3+1] = bg[1]; img[i*3+2] = bg[2]; }
  for (int k = 0; k < m; k++) {
    float *p = d + zi[k].i * 14; float a = p[13]; if (a < 0.004f) continue;
    float v[3] = {p[0]-e[0], p[1]-e[1], p[2]-e[2]};
    float x = v[0]*rt[0]+v[1]*rt[1]+v[2]*rt[2], y = v[0]*u2[0]+v[1]*u2[1]+v[2]*u2[2], z = zi[k].z;
    float qx = p[6], qy = p[7], qz = p[8], qw = p[9]; float ql = sqrtf(qx*qx+qy*qy+qz*qz+qw*qw); qx/=ql;qy/=ql;qz/=ql;qw/=ql;
    float R[3][3] = {{1-2*(qy*qy+qz*qz), 2*(qx*qy-qw*qz), 2*(qx*qz+qw*qy)},
                     {2*(qx*qy+qw*qz), 1-2*(qx*qx+qz*qz), 2*(qy*qz-qw*qx)},
                     {2*(qx*qz-qw*qy), 2*(qy*qz+qw*qx), 1-2*(qx*qx+qy*qy)}};
    // M = V * R * S  (V rows: rt, u2, fw)
    float V[3][3] = {{rt[0],rt[1],rt[2]},{u2[0],u2[1],u2[2]},{fw[0],fw[1],fw[2]}};
    float M[3][3];
    for (int r = 0; r < 3; r++) for (int c = 0; c < 3; c++) {
      M[r][c] = (V[r][0]*R[0][c] + V[r][1]*R[1][c] + V[r][2]*R[2][c]) * p[3 + c]; }
    float C[3][3];
    for (int r = 0; r < 3; r++) for (int c = 0; c < 3; c++) C[r][c] = M[r][0]*M[c][0]+M[r][1]*M[c][1]+M[r][2]*M[c][2];
    // jacobian of perspective
    float j00 = foc / z, j02 = -foc * x / (z * z), j11 = foc / z, j12 = -foc * y / (z * z);
    float a2 = j00*j00*C[0][0] + 2*j00*j02*C[0][2] + j02*j02*C[2][2] + 0.3f;
    float b2 = j00*j11*C[0][1] + j00*j12*C[0][2] + j02*j11*C[1][2] + j02*j12*C[2][2];
    float c2 = j11*j11*C[1][1] + 2*j11*j12*C[1][2] + j12*j12*C[2][2] + 0.3f;
    float det = a2 * c2 - b2 * b2; if (det <= 1e-9f) continue;
    float ia = c2 / det, ib = -b2 / det, ic = a2 / det;
    float mid = 0.5f * (a2 + c2), lam = mid + sqrtf(fmaxf(0.1f, mid * mid - det)); float rad = ceilf(3.0f * sqrtf(lam));
    if (rad > 1500) continue;
    float cx = W * 0.5f + x * foc / z, cy = H * 0.5f - y * foc / z;
    int x0 = (int)fmaxf(0, cx - rad), x1 = (int)fminf(W - 1, cx + rad), y0 = (int)fmaxf(0, cy - rad), y1 = (int)fminf(H - 1, cy + rad);
    for (int py = y0; py <= y1; py++) { float dy = -(py + 0.5f - cy); float *row = img + (size_t)py * W * 3;
      for (int px = x0; px <= x1; px++) { float dx = px + 0.5f - cx;
        float pw = -0.5f * (ia*dx*dx + 2*ib*dx*dy + ic*dy*dy); if (pw < -4.5f) continue;
        float al = a * expf(pw); if (al < 0.004f) continue; if (al > 0.99f) al = 0.99f;
        float *q = row + px * 3; q[0] += al * (p[10] - q[0]); q[1] += al * (p[11] - q[1]); q[2] += al * (p[12] - q[2]); } }
  }
  FILE *o = fopen(argv[2], "wb"); fprintf(o, "P6\n%d %d\n255\n", W, H);
  unsigned char *row = malloc(W * 3);
  for (int y = 0; y < H; y++) { for (int i = 0; i < W * 3; i++) { float v = img[(size_t)y * W * 3 + i]; row[i] = v <= 0 ? 0 : v >= 1 ? 255 : (unsigned char)(v * 255 + 0.5f); } fwrite(row, 1, W * 3, o); }
  fclose(o); return 0;
}
