// The cloud and sky shaders of p992_light, compiled as C++ by cloud_desk.py (vectors are clang's, which know .xzy like GLSL). Pictures and counts without a renderer; never a proof of the engine.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
typedef float vec2 __attribute__((ext_vector_type(2))); typedef float vec3 __attribute__((ext_vector_type(3))); typedef float vec4 __attribute__((ext_vector_type(4)));
typedef int ivec2 __attribute__((ext_vector_type(2))); typedef int ivec3 __attribute__((ext_vector_type(3))); typedef unsigned uvec2 __attribute__((ext_vector_type(2))); typedef unsigned uvec3 __attribute__((ext_vector_type(3)));
#define S1 static inline __attribute__((always_inline))
S1 vec2 mk_vec2(float a) { return {a, a}; } S1 vec2 mk_vec2(float a, float b) { return {a, b}; } S1 vec2 mk_vec2(vec2 a) { return a; } S1 vec2 mk_vec2(ivec2 a) { return {float(a.x), float(a.y)}; } S1 vec2 mk_vec2(uvec2 a) { return {float(a.x), float(a.y)}; }
S1 vec3 mk_vec3(float a) { return {a, a, a}; } S1 vec3 mk_vec3(float a, float b, float c) { return {a, b, c}; } S1 vec3 mk_vec3(vec2 a, float b) { return {a.x, a.y, b}; } S1 vec3 mk_vec3(float a, vec2 b) { return {a, b.x, b.y}; } S1 vec3 mk_vec3(vec3 a) { return a; }
S1 vec3 mk_vec3(ivec3 a) { return {float(a.x), float(a.y), float(a.z)}; } S1 vec3 mk_vec3(uvec3 a) { return {float(a.x), float(a.y), float(a.z)}; }
S1 vec4 mk_vec4(float a) { return {a, a, a, a}; } S1 vec4 mk_vec4(vec3 a, float b) { return {a.x, a.y, a.z, b}; } S1 vec4 mk_vec4(float a, float b, float c, float d) { return {a, b, c, d}; }
S1 ivec2 mk_ivec2(int a, int b) { return {a, b}; } S1 ivec2 mk_ivec2(uvec2 a) { return {int(a.x), int(a.y)}; } S1 ivec2 mk_ivec2(vec2 a) { return {int(a.x), int(a.y)}; }
S1 ivec3 mk_ivec3(int a, int b, int c) { return {a, b, c}; } S1 ivec3 mk_ivec3(uvec3 a) { return {int(a.x), int(a.y), int(a.z)}; } S1 ivec3 mk_ivec3(vec3 a) { return {int(a.x), int(a.y), int(a.z)}; } S1 uvec3 mk_uvec3(ivec3 a) { return {unsigned(a.x), unsigned(a.y), unsigned(a.z)}; } S1 uvec2 mk_uvec2(int a) { return {unsigned(a), unsigned(a)}; }
S1 float exp(float x) { return expf(x); } S1 float sqrt(float x) { return sqrtf(x); } S1 float pow(float x, float y) { return powf(x, y); } S1 float floor(float x) { return floorf(x); } S1 float abs(float x) { return fabsf(x); } S1 float sin(float x) { return sinf(x); } S1 float cos(float x) { return cosf(x); }
S1 float acos(float x) { return acosf(x); } S1 float asin(float x) { return asinf(x); } S1 float atan(float y, float x) { return atan2f(y, x); } S1 float fract(float x) { return x - floorf(x); } S1 float sign(float x) { return x > 0.f ? 1.f : x < 0.f ? -1.f : 0.f; }
S1 vec3 floor(vec3 v) { return {floorf(v.x), floorf(v.y), floorf(v.z)}; } S1 vec3 fract(vec3 v) { return v - floor(v); } S1 vec3 exp(vec3 v) { return {expf(v.x), expf(v.y), expf(v.z)}; }
S1 float min(float a, float b) { return a < b ? a : b; } S1 float max(float a, float b) { return a > b ? a : b; } S1 vec3 max(vec3 a, vec3 b) { return {max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)}; } S1 vec3 min(vec3 a, vec3 b) { return {min(a.x, b.x), min(a.y, b.y), min(a.z, b.z)}; }
S1 float clamp(float x, float a, float b) { return min(max(x, a), b); }
S1 float mix(float a, float b, float t) { return a + (b - a) * t; } S1 vec3 mix(vec3 a, vec3 b, float t) { return a + (b - a) * t; } S1 vec2 mix(vec2 a, vec2 b, float t) { return a + (b - a) * t; }
S1 float smoothstep(float a, float b, float x) { x = clamp((x - a) / (b - a), 0.f, 1.f); return x * x * (3.f - 2.f * x); } S1 float step(float a, float x) { return x < a ? 0.f : 1.f; }
S1 float dot(vec3 a, vec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; } S1 float dot(vec2 a, vec2 b) { return a.x * b.x + a.y * b.y; } S1 float length(vec3 a) { return sqrtf(dot(a, a)); } S1 float length(vec2 a) { return sqrtf(dot(a, a)); } S1 vec3 normalize(vec3 a) { return a / length(a); }
S1 bool same(vec3 a, vec3 b) { return a.x == b.x && a.y == b.y && a.z == b.z; } S1 float round_(float x) { return roundf(x); }
static thread_local long reads_, steps_, lights_;
struct sampler2D { int w = 0, h = 0; bool wrap = false; std::vector<vec4> d; }; struct sampler3D { int n = 0; std::vector<uint8_t> d; };
S1 ivec2 textureSize(const sampler2D &s, int) { return {s.w, s.h}; }
S1 vec4 textureLod(const sampler2D &s, vec2 u, float) {
	reads_++; float x = u.x * s.w - .5f, y = clamp(u.y * s.h - .5f, 0.f, s.h - 1.f); x = s.wrap ? x - floorf(x / s.w) * s.w : clamp(x, 0.f, s.w - 1.f);
	int i = int(x), j = int(y), i1 = s.wrap ? (i + 1) % s.w : std::min(i + 1, s.w - 1), j1 = std::min(j + 1, s.h - 1); i %= s.w; float a = x - floorf(x), b = y - j;
	return (s.d[j * s.w + i] * (1 - a) + s.d[j * s.w + i1] * a) * (1 - b) + (s.d[j1 * s.w + i] * (1 - a) + s.d[j1 * s.w + i1] * a) * b;
}
S1 vec4 textureLod(const sampler3D &s, vec3 u, float) {
	reads_++; int n = s.n; vec3 x = (u - floor(u)) * float(n) + (n - .5f); ivec3 i = {int(x.x), int(x.y), int(x.z)}; vec3 f = {x.x - i.x, x.y - i.y, x.z - i.z}; vec4 o = {0, 0, 0, 0};
	for (int k = 0; k < 8; k++) { const uint8_t *q = &s.d[4 * (((i.z + (k >> 2)) % n * n + (i.y + ((k >> 1) & 1)) % n) * n + (i.x + (k & 1)) % n)]; o += vec4{float(q[0]), float(q[1]), float(q[2]), float(q[3])} * ((k & 1 ? f.x : 1 - f.x) * (k & 2 ? f.y : 1 - f.y) * (k & 4 ? f.z : 1 - f.z)); }
	return o / 255.f;
}
struct P_ { vec4 sun, moon, cam, mie, mie2, deck, cl0, cl1, ci, ci2, cyc, dim, ground, capcam, capwind; } p;
static sampler2D t_lut, m_lut, sky_lut; static sampler3D shape, detail;
struct Img2 { sampler2D *t; }; struct Img3 { sampler3D *t; };
static ivec2 imageSize(Img2 i) { return {i.t->w, i.t->h}; } static ivec3 imageSize(Img3 i) { return {i.t->n, i.t->n, i.t->n}; }
static void imageStore(Img2 i, ivec2 p, vec4 v) { i.t->d[p.y * i.t->w + p.x] = v; }
static void imageStore(Img3 i, ivec3 p, vec4 v) { uint8_t *q = &i.t->d[4 * ((p.z * i.t->n + p.y) * i.t->n + p.x)]; for (int k = 0; k < 4; k++) q[k] = uint8_t(clamp(v[k], 0.f, 1.f) * 255.f + .5f); }
static thread_local uvec3 gl_GlobalInvocationID; static thread_local float G_az, G_el; static thread_local bool G_view; static thread_local vec4 G_out;
#include "gen.inc"
template <class F> static void par(int n, F f) { int T = getenv("THREADS") ? atoi(getenv("THREADS")) : 3; std::atomic<int> at{0}; std::vector<std::thread> v; for (int t = 0; t < T; t++) v.emplace_back([&] { for (int i; (i = at++) < n;) f(i); }); for (auto &t : v) t.join(); }
static void size(sampler2D &s, int w, int h, bool wrap) { s.w = w; s.h = h; s.wrap = wrap; s.d.assign(w * h, vec4{0, 0, 0, 0}); }
#define RUN(NS, TEX) { par(TEX.h, [&](int y) { for (int x = 0; x < TEX.w; x++) { gl_GlobalInvocationID = {unsigned(x), unsigned(y), 0}; NS::dst = {&TEX}; NS::main_(); } }); }
// desk JOB OUT : JOB = 60 floats of the uniform block, then width height yaw pitch fov(vertical, rad) mode exposure sunrgb(3, at the ground) skyrgb(3)
int main(int c, char **v) {
	float j[80] = {0}; FILE *f = fopen(v[1], "rb"); if (fread(j, 4, 80, f) < 60) return 1; fclose(f); memcpy(&p, j, 240);
	shape.n = 128; detail.n = 48; const char *N = v[3]; f = fopen(N, "rb"); shape.d.resize(128 * 128 * 128 * 4); detail.d.resize(48 * 48 * 48 * 4);
	if (f) { size_t r = fread(shape.d.data(), 1, shape.d.size(), f) + fread(detail.d.data(), 1, detail.d.size(), f); (void)r; fclose(f); }
	else {
		for (sampler3D *s : {&shape, &detail}) { noise_::pc = {s == &shape ? 0.f : 1.f, 0, 0, 0}; par(s->n, [&](int z) { noise_::dst = {s}; for (int y = 0; y < s->n; y++) for (int x = 0; x < s->n; x++) { gl_GlobalInvocationID = {unsigned(x), unsigned(y), unsigned(z)}; noise_::main_(); } }); }
		f = fopen(N, "wb"); fwrite(shape.d.data(), 1, shape.d.size(), f); fwrite(detail.d.data(), 1, detail.d.size(), f); fclose(f);
	}
	size(t_lut, 256, 64, false); RUN(transmittance_, t_lut) size(m_lut, 64, 32, false); RUN(multiscatter_, m_lut) size(sky_lut, 256, 192, true); RUN(skyview_, sky_lut)
	int W = j[60], H = j[61]; float yaw = j[62], pit = j[63], tf = tanf(j[64] / 2); int mode = j[65]; std::vector<float> out(W * H * 4); std::atomic<long> R{0}, ST{0}, LI{0}, NN{0};
	vec3 fw = {cosf(pit) * sinf(yaw), sinf(pit), -cosf(pit) * cosf(yaw)}, rt = {cosf(yaw), 0, sinf(yaw)}, up = {-sinf(pit) * sinf(yaw), cosf(pit), sinf(pit) * cosf(yaw)};
	// mode 2: the picture reads the finished map as sky.gdshader does (without its motion), so grain, stairs and texel size show as in the app. Only the texels the picture needs are worked out.
	int MW = p.dim.x, MH = p.dim.y; std::vector<vec4> map; std::vector<uint8_t> need;
	auto view = [&](int x, int y) { return normalize(fw + rt * ((x + .5f) / W * 2 - 1) * tf * float(W) / float(H) + up * (1 - (y + .5f) / H * 2) * tf); };
	auto uv = [&](vec3 d) { float el = asinf(clamp(d.y, 0.f, 1.f)), a = atan2f(d.x, -d.z) - p.cyc.z; a -= 6.2831853f * floorf(a / 6.2831853f + .5f); float t = a * 4 / 3.14159265f, k = sqrtf(t * t * .25f / 9 + 1.f / 729), u = t / 6, X = cbrtf(k + fabsf(u)) - cbrtf(max(k - fabsf(u), 0.f)); X *= sign(t); return vec2{clamp((X * .5f + .5f) * MW - .5f, 0.f, MW - 1.001f), clamp(sqrtf(el / 1.5707963f) * MH - .5f, 0.f, MH - 1.001f)}; };
	if (mode == 2) {
		map.assign(MW * MH, vec4{0, 0, 0, 1}); need.assign(MW * MH, 0); float ph = p.cyc.x, n = p.cyc.y;
		for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { vec3 d = view(x, y); if (d.y <= 0) continue; vec2 u = uv(d); int i = u.x, k = u.y; need[k * MW + i] = need[k * MW + i + 1] = need[(k + 1) * MW + i] = need[(k + 1) * MW + i + 1] = 1; }
		par(MH, [&](int y) { reads_ = steps_ = lights_ = 0; long n = 0; for (int x = 0; x < MW; x++) if (need[y * MW + x]) { G_view = false; gl_GlobalInvocationID = {unsigned(x), unsigned(y), 0}; clouds_::main_(); map[y * MW + x] = G_out; n++; } R += reads_; ST += steps_; LI += lights_; NN += n; });
	}
	par(H, [&](int y) {
		reads_ = steps_ = lights_ = 0; long n = 0;
		for (int x = 0; x < W; x++) {
			vec4 o;
			if (mode == 1) { gl_GlobalInvocationID = {unsigned(x * int(p.dim.x) / W), unsigned(y * int(p.dim.y) / H), 0}; G_view = false; clouds_::main_(); o = G_out; n++; }   // the real map, thinned out: counts
			else {
				vec3 d = normalize(fw + rt * ((x + .5f) / W * 2 - 1) * tf * float(W) / float(H) + up * (1 - (y + .5f) / H * 2) * tf); gl_GlobalInvocationID = {unsigned(x), unsigned(y), 0}; G_view = true; vec3 L;
				if (d.y > 0.f && mode == 2) { vec2 u = uv(d); int i = u.x, k = u.y; float a = u.x - i, b = u.y - k; vec4 m = (map[k * MW + i] * (1 - a) + map[k * MW + i + 1] * a) * (1 - b) + (map[(k + 1) * MW + i] * (1 - a) + map[(k + 1) * MW + i + 1] * a) * b; L = clouds_::sky_at(atan2f(d.x, -d.z), asinf(d.y)) * m.w + m.xyz; G_out = m; vec3 S = p.sun.xyz; if (dot(d, S) > .99998f) L += m.w * 3000.f; }
				else if (d.y > 0.f) { G_az = atan2f(d.x, -d.z); G_el = asinf(d.y); clouds_::main_(); n++; vec3 s = clouds_::sky_at(G_az, G_el); L = s * G_out.w + G_out.xyz; vec3 S = p.sun.xyz; if (dot(d, S) > .99998f) L += G_out.w * 3000.f; }
				else { float t = min(p.cam.y / max(-d.y, 1e-4f), 60000.f); vec2 g = {p.cam.x + d.x * t, p.cam.z + d.z * t}; vec3 S = p.sun.y > -.02f ? p.sun.xyz : p.moon.xyz, T; float sh = clouds_::through(g, S); vec3 E = vec3{j[67], j[68], j[69]} * max(S.y, 0.f) * sh + vec3{j[70], j[71], j[72]}; vec3 alb = fabsf(g.x) < 9 ? vec3{.09f, .09f, .09f} : vec3{.07f, .085f, .045f}; L = alb * E / 3.14159f; vec3 A = clouds_::march(p.cam.y, d, t, 16.f, 1.5f, T); L = L * T + A; }
				if (d.y > 0.f && j[73] > 0.f) {   // the city's light in the air, as sky.gdshader adds it, the same in every direction
					float el = asinf(d.y), low = expf(-el * 7); vec3 g = {j[73], j[74], j[75]}; float k = max(g.x, max(g.y, g.z)); vec3 ci = g * (.8f * low + 3.2f * expf(-el * 13)) + vec3{j[76], j[77], j[78]} * k * j[79] * (1 - .6f * low); L += ci * (G_out.w + (.1f + .8f * expf(-el * 6)) * (1 - G_out.w)) + g * (.3f + .7f * expf(-el * 5)) * .12f * (1 - G_out.w);
				}
				o = {L.x, L.y, L.z, G_out.w};
			}
			for (int k = 0; k < 4; k++) out[(y * W + x) * 4 + k] = o[k];
		}
		R += reads_; ST += steps_; LI += lights_; NN += n;
	});
	f = fopen(v[2], "wb"); fwrite(out.data(), 4, out.size(), f); fclose(f);
	printf("%.1f %.1f %.2f\n", double(R) / NN, double(ST) / NN, double(LI) / NN);
}
