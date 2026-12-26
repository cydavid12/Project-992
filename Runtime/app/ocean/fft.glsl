#[compute]
#version 450
// Wave spectrum and inverse FFT for four patches. pc.mode 0: build the spectrum; 1: advance to time t; 2: transform rows; 3: columns; 4: write textures.
layout(local_size_x = 64) in;
const int N = 256; const float G = 9.81, TAU = 6.2831853, LOOP = 1152.0;
layout(set = 0, binding = 0, std430) restrict buffer H0 { vec4 h0[]; };                 // re, im, omega, |k|
layout(set = 0, binding = 1, std430) restrict buffer F { vec4 f[]; };                   // two vec4 = four complex fields
layout(set = 0, binding = 2, rgba16f) uniform restrict writeonly image2DArray disp;     // x, height, z, fold
layout(set = 0, binding = 3, rgba16f) uniform restrict image2DArray slope;              // dh/dx, dh/dz, slope^2, whitecap foam
layout(set = 0, binding = 4, rgba16f) uniform restrict writeonly image2D flux;          // depth-integrated flow of the long waves, for the shore model
layout(push_constant, std430) uniform PC { int mode; float t, dt, wind; float wind_to, fetch, depth, chop; vec4 swell; vec4 swell2; float cap; float seed; float gain; float pad; } pc;   // swell: hs, tp, direction, spread
const float L[4] = float[](1021.0, 167.0, 39.7, 9.13); const float HI[4] = float[](1e5, 26.0, 7.94, 1.83); const float LO[4] = float[](26.0, 7.94, 1.83, .086);

uint hash(uint x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16; return x; }
float rnd(uint x) { return (float(hash(x) >> 8) + .5) / 16777216.0; }
float lngamma(float x) { return (x - .5) * log(x) - x + .9189385 + 1.0 / (12.0 * x) - 1.0 / (360.0 * x * x * x); }
float lobe(float th, float s) { float n = exp(lngamma(s + 1.0) - lngamma(s + .5)) / (2.0 * sqrt(3.14159265)); return n * pow(abs(cos(.5 * th)), 2.0 * s); }
float peaked(float w, float wp, float g) { float s = w <= wp ? .07 : .09; return pow(w, -5.0) * exp(-1.25 * pow(wp / w, 4.0)) * pow(g, exp(-(w - wp) * (w - wp) / (2.0 * s * s * wp * wp))); }
float swell(float w, float th, vec4 q) {
	if (q.x < .01) return 0.0;
	float wp = TAU / q.y; float a = mod(th - q.z + 3.14159265, TAU) - 3.14159265, sd = q.w * clamp(w / wp, .8, 2.0);
	return q.x * q.x / 16.0 * peaked(w, wp, 5.0) * pow(wp, 4.0) / .3716 * exp(-a * a / (2.0 * sd * sd)) / (sd * sqrt(TAU));       // .3716: integral of the shape for gamma 5
}
float density(float w, float th) {                                                      // JONSWAP by fetch, TMA depth factor, Hasselmann spread; plus two swells
	float U = max(pc.wind, .5), x = G * pc.fetch / (U * U), wp = max(22.0 * (G / U) * pow(x, -1.0 / 3.0), .855 * G / U), al = x < 2.2e4 ? min(.076 * pow(x, -.22), .02) : .0081;
	float g = 1.0 + 2.3 * clamp((wp / (G / U) - .855) / .6, 0.0, 1.0), q = w * sqrt(pc.depth / G), phi = q <= 1.0 ? .5 * q * q : (q < 2.0 ? 1.0 - .5 * (2.0 - q) * (2.0 - q) : 1.0);
	float r = w / wp, s = clamp(r < 1.0 ? 6.97 * pow(r, 4.06) : 9.77 * pow(r, -2.33 - 1.45 * (max(U * wp / G, .83) - 1.17)), .8, 60.0);
	return pc.gain * al * G * G * peaked(w, wp, g) * phi * lobe(th - pc.wind_to, s) + swell(w, th, pc.swell) + swell(w, th, pc.swell2);
}
vec2 kvec(ivec2 p, int c) { ivec2 q = ivec2(p.x < N / 2 ? p.x : p.x - N, p.y < N / 2 ? p.y : p.y - N); return vec2(q) * TAU / L[c]; }
int id(ivec2 p, int c) { return (c * N + p.y) * N + p.x; }
vec2 mul(vec2 a, vec2 b) { return vec2(a.x * b.x - a.y * b.y, a.x * b.y + a.y * b.x); }
vec2 conj(vec2 a) { return vec2(a.x, -a.y); }
vec2 im(vec2 a) { return vec2(-a.y, a.x); }

shared vec4 S[2][2 * N];
void line(int c, int row, bool rows) {
	uint me = gl_LocalInvocationID.x; int src = 0;
	for (int q = 0; q < 4; q++) { int i = int(me) * 4 + q; int p = id(rows ? ivec2(i, row) : ivec2(row, i), c) * 2; S[0][2 * i] = f[p]; S[0][2 * i + 1] = f[p + 1]; }
	for (int ns = 1; ns < N; ns *= 2) {
		barrier();
		for (int q = 0; q < 2; q++) {
			int j = int(me) * 2 + q, k = j % ns, o = (j / ns) * ns * 2 + k; float a = TAU * float(k) / float(2 * ns); vec2 w = vec2(cos(a), sin(a));
			for (int m = 0; m < 2; m++) { vec4 u = S[src][2 * j + m], v = S[src][2 * (j + N / 2) + m]; v = vec4(mul(v.xy, w), mul(v.zw, w)); S[1 - src][2 * o + m] = u + v; S[1 - src][2 * (o + ns) + m] = u - v; }
		}
		src = 1 - src;
	}
	barrier();
	for (int q = 0; q < 4; q++) { int i = int(me) * 4 + q; int p = id(rows ? ivec2(i, row) : ivec2(row, i), c) * 2; f[p] = S[src][2 * i]; f[p + 1] = S[src][2 * i + 1]; }
}

vec2 amp(ivec2 p, int c, out vec2 k, out float w, out float K) { vec4 h = h0[id(p, c)]; k = kvec(p, c); w = h.z; K = h.w; float a = -w * pc.t; return mul(h.xy, vec2(cos(a), sin(a))); }

void main() {
	if (pc.mode == 2 || pc.mode == 3) { line(int(gl_WorkGroupID.z), int(gl_WorkGroupID.y), pc.mode == 2); return; }
	for (int s = 0; s < 4; s++) {
		ivec2 p = ivec2(int(gl_LocalInvocationID.x) * 4 + s, int(gl_WorkGroupID.y)); int c = int(gl_WorkGroupID.z), n = id(p, c);
		if (pc.mode == 0) {
			vec2 k = kvec(p, c); float K = length(k); if (K < 1e-6 || p.x == N / 2 || p.y == N / 2) { h0[n] = vec4(0, 0, 0, 1); continue; }
			float kd = min(K * pc.depth, 40.0), w = sqrt(G * K * tanh(kd) * (1.0 + K * K / 136900.0)), cg = .5 * (1.0 + 2.0 * kd / sinh(2.0 * kd)) * w / K, dk = TAU / L[c];
			w = max(round(w * LOOP / TAU), 1.0) * TAU / LOOP;                                   // every wave turns a whole number of times in LOOP: the clock can start again unseen (ocean.gd)
			float band = 1.0 / (1.0 + pow(K * LO[c] / TAU, 24.0)) * (1.0 - 1.0 / (1.0 + pow(min(K * HI[c] / TAU, 1e2), 24.0))), P = density(w, atan(k.y, k.x)) * cg / K * dk * dk * band;
			uint h = hash(uint(n) + uint(pc.seed) * 7919u); float a = sqrt(-2.0 * log(rnd(h))), b = TAU * rnd(h + 77u); h0[n] = vec4(sqrt(P / 2.0) * a * vec2(cos(b), sin(b)), w, K);
		} else if (pc.mode == 1) {
			// four pairs of real fields; a pair needs Hermitian halves: Fs(k) = (F(k) + conj F(-k)) / 2, pair = As + i Bs
			vec2 k, k2; float w, K, w2, K2; vec2 a = amp(p, c, k, w, K), b = conj(amp((N - p) % N, c, k2, w2, K2)); vec2 u = k / max(K, 1e-6), u2 = k2 / max(K2, 1e-6); float ch = pc.chop;
			vec2 z = .5 * (a + b), dx = .5 * (im(a) * u.x - im(b) * u2.x) * ch, dy = .5 * (im(a) * u.y - im(b) * u2.y) * ch, sx = .5 * (im(a) * k.x - im(b) * k2.x), sy = .5 * (im(a) * k.y - im(b) * k2.y);
			vec2 e, g, h;
			if (c == 0) { float v = w / max(K, 1e-6), v2 = w2 / max(K2, 1e-6); e = -.5 * (a * K + b * K2) * ch; g = .5 * (a * u.x * v + b * u2.x * v2); h = .5 * (a * u.y * v + b * u2.y * v2); }      // divergence, flow
			else { e = -.5 * (a * k.x * u.x + b * k2.x * u2.x) * ch; g = -.5 * (a * k.y * u.y + b * k2.y * u2.y) * ch; h = -.5 * (a * k.x * u.y + b * k2.x * u2.y) * ch; }
			f[2 * n] = vec4(z + im(dx), dy + im(sx)); f[2 * n + 1] = vec4(sy + im(e), g + im(h));
		} else {
			vec4 a = f[2 * n], b = f[2 * n + 1]; float J = c == 0 ? 1.0 + b.y : (1.0 + b.y) * (1.0 + b.z) - b.w * b.w; imageStore(disp, ivec3(p, c), vec4(a.y, a.x, a.z, J));
			float old = imageLoad(slope, ivec3(p, c)).a; float foam = c < 3 ? max(old * exp(-pc.dt / 2.6), smoothstep(pc.cap, pc.cap - .25, J)) : 0.0;
			imageStore(slope, ivec3(p, c), vec4(a.w, b.x, a.w * a.w + b.x * b.x, foam)); if (c == 0) imageStore(flux, p, vec4(a.x, b.z, b.w, 0));
		}
	}
}
