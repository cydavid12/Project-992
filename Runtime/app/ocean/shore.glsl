#[compute]
#version 450
// Shallow-water shore model on a moving window: finite volumes, hydrostatic reconstruction, HLL fluxes, wetting and drying, breaking fronts.
// The spectrum sea is imposed where the water is deep and at the rim; between that and the sand the waves move by themselves.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rgba32f) uniform restrict readonly image2D S0;    // depth, flow x, flow z, breaking: start of the step
layout(set = 0, binding = 1, rgba32f) uniform restrict readonly image2D S1;    // state the fluxes are taken from
layout(set = 0, binding = 2, rgba32f) uniform restrict writeonly image2D S2;
layout(set = 0, binding = 3) uniform sampler2D bed;                            // metres, world rectangle pc.rect
layout(set = 0, binding = 4) uniform sampler2D sea;                            // height and flow of the long waves
layout(set = 0, binding = 5) uniform sampler2D open_map;                       // green: exposure to the open sea, a quarter of the bed's size
layout(push_constant, std430) uniform PC { int stage; float dt, dx, level; vec2 corner; ivec2 shift; vec4 rect; float deep, t, pad0, pad1; } pc;
const float G = 9.81, DRY = 1e-3;
int M; ivec2 cl(ivec2 p) { return clamp(p, ivec2(0), ivec2(M - 1)); }
bool broken(float a) { return (floatBitsToUint(a) & 0x7f800000u) == 0x7f800000u; }      // NaN or infinity by its bits: Metal's fast math makes isnan always false
vec2 world(ivec2 p) { return pc.corner + (vec2(p) + .5) * pc.dx; }
float zb(ivec2 p) { return max(textureLod(bed, (world(cl(p)) - pc.rect.xy) / pc.rect.zw, 0.0).r - pc.level, -1.25 * pc.deep); }   // deeper water belongs to the open sea; the limit keeps the time step stable
vec3 inc(vec2 w) { return textureLod(sea, w / 1021.0, 0.0).xyz; }
float lim(float a, float b) { return a * b > 0.0 ? 2.0 * a * b / (a + b) : 0.0; }
vec4 cell(ivec2 p) { vec4 s = imageLoad(S1, cl(p)); float h = s.x, q = h > DRY ? 1.41421 * h / sqrt(h * h * h * h + max(h * h * h * h, 1e-7)) : 0.0; return vec4(h, s.y * q, s.z * q, zb(p)); }
vec3 hll(float hl, float ul, float vl, float hr, float ur, float vr) {
	if (hl <= DRY && hr <= DRY) return vec3(0);
	float a = sqrt(G * hl), b = sqrt(G * hr), us = .5 * (ul + ur) + a - b, cs = .5 * (a + b) + .25 * (ul - ur), sl = hl <= DRY ? ur - 2.0 * b : min(ul - a, us - cs), sr = hr <= DRY ? ul + 2.0 * a : max(ur + b, us + cs), ql = hl * ul, qr = hr * ur;
	if (sl >= 0.0) return vec3(ql, ql * ul + .5 * G * hl * hl, ql * vl); if (sr <= 0.0) return vec3(qr, qr * ur + .5 * G * hr * hr, qr * vr);
	float i = 1.0 / (sr - sl), m = (sr * ql - sl * qr + sl * sr * (hr - hl)) * i; return vec3(m, (sr * (ql * ul + .5 * G * hl * hl) - sl * (qr * ur + .5 * G * hr * hr) + sl * sr * (qr - ql)) * i, m * (m > 0.0 ? vl : vr));
}
// contribution of the face between B and C to the cell on side s (0: the cell is C, 1: the cell is B); components: depth, velocity along, velocity across, bed
vec3 face(vec4 A, vec4 B, vec4 C, vec4 D, int s) {
	if (B.x <= DRY && C.x <= DRY) return vec3(0);
	float wB = B.x + B.w, wC = C.x + C.w, hl = B.x, wl = wB, hr = C.x, wr = wC; bool m = B.x > DRY && C.x > DRY;
	if (m && A.x > DRY) { hl += .5 * lim(B.x - A.x, C.x - B.x); wl += .5 * lim(wB - A.x - A.w, wC - wB); } if (m && D.x > DRY) { hr -= .5 * lim(C.x - B.x, D.x - C.x); wr -= .5 * lim(wC - wB, D.x + D.w - wC); }
	float zl = wl - hl, zr = wr - hr, zs = max(zl, zr), a = max(0.0, wl - zs), b = max(0.0, wr - zs);
	vec3 f = hll(a, B.y + .5 * lim(B.y - A.y, C.y - B.y), B.z + .5 * lim(B.z - A.z, C.z - B.z), b, C.y - .5 * lim(C.y - B.y, D.y - C.y), C.z - .5 * lim(C.z - B.z, D.z - C.z));
	if (s == 1) return vec3(-f.x, -f.y - .5 * G * (hl * hl - a * a) - .5 * G * (hl + B.x) * (zl - B.w), -f.z); return vec3(f.x, f.y + .5 * G * (hr * hr - b * b) + .5 * G * (hr + C.x) * (zr - C.w), f.z);
}
void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy); M = imageSize(S2).x; if (any(greaterThanEqual(p, ivec2(M)))) return;
	float z = zb(p); vec3 sea_now = inc(world(p)); if (pc.pad0 > .5) sea_now *= textureLod(open_map, (world(p) - pc.rect.xy) / pc.rect.zw, 0.0).g;
	if (pc.stage == 0) {                                                       // start, or the window has moved by pc.shift cells
		ivec2 q = p + pc.shift; vec4 s = vec4(0); if (pc.shift.x < 9999 && all(greaterThanEqual(q, ivec2(0))) && all(lessThan(q, ivec2(M)))) s = imageLoad(S1, q); else { float k = smoothstep(1.0, pc.deep, -z); s = vec4(max(-z + sea_now.x * k, 0.0), sea_now.yz * k, 0); }
		imageStore(S2, p, s); return;
	}
	vec4 c = cell(p), l1 = cell(p - ivec2(1, 0)), l2 = cell(p - ivec2(2, 0)), r1 = cell(p + ivec2(1, 0)), r2 = cell(p + ivec2(2, 0)), d1 = cell(p - ivec2(0, 1)), d2 = cell(p - ivec2(0, 2)), u1 = cell(p + ivec2(0, 1)), u2 = cell(p + ivec2(0, 2));
	vec3 X = face(l2, l1, c, r1, 0) + face(l1, c, r1, r2, 1), Y = face(d2.xzyw, d1.xzyw, c.xzyw, u1.xzyw, 0) + face(d1.xzyw, c.xzyw, u1.xzyw, u2.xzyw, 1); vec3 L = vec3(X.x + Y.x, X.y + Y.z, X.z + Y.y) / pc.dx;
	vec4 a = imageLoad(S0, p), b = imageLoad(S1, p);
	if (pc.stage == 1) { float h = max(b.x + pc.dt * L.x, 0.0); imageStore(S2, p, vec4(h, h > DRY ? b.yz + pc.dt * L.yz : vec2(0), a.w)); return; }
	float h = max(.5 * (a.x + b.x + pc.dt * L.x), 0.0); vec2 q = .5 * (a.yz + b.yz + pc.dt * L.yz); float rise = (h - a.x) / pc.dt;
	if (h <= DRY) q = vec2(0); else { float sp = length(q) / max(h, .01), f = 1.0 + pc.dt * G * .000324 * sp / pow(max(h, .01), 1.3333); q *= min(1.0, (1.5 + 2.2 * sqrt(G * h)) / max(sp, 1e-6)) / f; }
	if (z > -.2 && h < .03) h = max(h - pc.dt * .0012, 0.0);
	vec2 e = min(vec2(p), vec2(M - 1 - p)); float rim = smoothstep(24.0, 2.0, min(e.x, e.y)) * smoothstep(.4, 1.5, -z), r = max(smoothstep(.72 * pc.deep, pc.deep, -z), rim) * min(1.0, pc.dt / .12); h += r * (max(sea_now.x - z, 0.0) - h); q += r * (sea_now.yz - q);
	float near = max(a.w, max(max(imageLoad(S0, cl(p + ivec2(1, 0))).w, imageLoad(S0, cl(p - ivec2(1, 0))).w), max(imageLoad(S0, cl(p + ivec2(0, 1))).w, imageLoad(S0, cl(p - ivec2(0, 1))).w)));
	float on = min(.42, .03 + .13 * h / pc.dx), thr = on * mix(1.0, .3, min(1.0, near * 1.6)), v = rise / sqrt(G * max(h, .05)), B = a.w; if (h > .04 && v > thr && r < .05) { float t = min(1.0, .35 + (v - thr) * 2.5); B += (t - B) * min(1.0, pc.dt / (t > B ? .12 : .5)); } else B *= 1.0 - min(1.0, pc.dt / .35);
	if (broken(h) || broken(q.x) || broken(q.y) || broken(B) || h > 60.0) { h = max(-z, 0.0); q = vec2(0); B = 0.0; } imageStore(S2, p, vec4(h, q, B));
}
