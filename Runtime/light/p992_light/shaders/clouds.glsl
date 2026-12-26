#[compute]
#version 450
// One share of the pixels of the cloud panorama. rgb = light from cloud (kcd/m2, air in front included), a = what is seen through it.
layout(local_size_x = 8, local_size_y = 8) in;
#include "atmo_common.glslinc"
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image2D dst;
#include "atmo_march.glslinc"
#include "cloud_common.glslinc"
layout(set = 0, binding = 6) uniform sampler2D sky_lut;

vec3 sky_at(float az, float el) { return textureLod(sky_lut, vec2(az / (2.0 * PI), (el_to_row(el) * float(textureSize(sky_lut, 0).y - 1) + 0.5) / float(textureSize(sky_lut, 0).y)), 0.0).rgb; }
const float TOWERS = 13000.0;   // metres west of the camera where towers may begin
float shell(float r0, float mu, float h) { float R = RG + h, q = r0 * r0 * (mu * mu - 1.0) + R * R; return q < 0.0 ? -1.0 : -r0 * mu + sqrt(q); }
float phase_cloud(float c, float k) { return 0.72 * hg(c, 0.82 * k) + 0.28 * hg(c, -0.22 * k); }

float to_light(vec3 P, vec2 off, vec3 S, float f) {
	float t = 0.0, od = 0.0, len = p.cyc.w * (p.cl0.y - p.cl0.x) * 0.012 + 12.0;
	for (int i = 0; i < 7; i++) {
		vec3 q = P + S * (t + len * 0.5);
		float h = length(q) - RG;
		if (h > p.cl0.y) break;
		od += (i < 3 ? cloud_in(q.xz - off, h, i > 1 ? 1.0 : 0.0, f) : cloud(q.xz - off, h, 1.0)) * len;   // the field is kilometres wide: the first 130 m share its value; from the third step on (100 m) single lumps are smaller than the step
		t += len;
		len *= 1.95;
	}
	return od;
}
void main() {
	ivec2 N = ivec2(p.dim.xy);
	int ph = int(p.cyc.x), n = int(p.cyc.y), side = int(round(sqrt(float(n))));
	ivec2 px = ivec2(gl_GlobalInvocationID.xy) * side + ivec2(ph % side, ph / side);
	if (px.x >= N.x || px.y >= N.y) return;
	vec2 u = (vec2(px) + 0.5) / vec2(N);
	// Columns crowd together around the heading (x + 3x^3) and rows towards the horizon. The shape of the map (presets.gd) makes a texel square
	// 10 to 20 degrees above the road; the first maps, 4:1, had texels 3.3 times as tall as wide, and cloud edges came out as stairs.
	float x = u.x * 2.0 - 1.0, az = p.cyc.z + PI * (x + 3.0 * x * x * x) / 4.0, el = u.y * u.y * PI * 0.5 + 0.0005;
	vec3 V = dir_ae(az, el);
	float r0 = RG + max(p.capcam.y, 1.0);
	vec3 O = vec3(p.capcam.x, r0, p.capcam.z);
	vec3 S = p.sun.w * p.sun.y >= p.moon.w * p.moon.y || p.sun.y > -0.02 ? p.sun.xyz : p.moon.xyz;
	vec3 Sw = SUNC * (S == p.sun.xyz ? p.sun.w : p.moon.w);
	bool dark = max(Sw.x, Sw.z) < 1e-7;   // no moon either: nobody to look for
	vec2 st = vec2(textureSize(t_lut, 0));
	float c = dot(V, S);
	vec3 amb = (sky_at(0.0, 1.2) * 2.0 + sky_at(1.0, 0.45) + sky_at(3.1, 0.45) + sky_at(5.2, 0.45)) / 5.0;

	vec3 L = vec3(0.0);
	float T = 1.0;
	float a = shell(r0, V.y, p.cl0.x), b = shell(r0, V.y, mix(p.cl0.x, p.cl0.y, p.cyc.w)), depth = 0.0, wsum = 0.0;
	if (p.capcam.y > p.cl0.x) a = 0.0;
	a = max(a, 0.0);
	if (p.cl0.z > 0.0 && a < 70000.0) {
		b = min(b, a + 24000.0);
		// Second stretch, towers only: the ray leaves the low layer and enters the far west, at most once.
		float tz = 1e9, te = 0.0;
		if (p.cyc.w < 0.999 && V.x < -0.1) { tz = max(max(TOWERS / -V.x, a), b); te = min(shell(r0, V.y, p.cl0.y), min(TOWERS / -V.x + 26000.0, 62000.0)); }
		bool west = false;
		float steps = p.dim.z, big = (b - a) / steps, t = a + big * fract(52.9829189 * fract(dot(vec2(px), vec2(0.06711056, 0.00583715))));
		float fine = p.dim.y * 5.0;   // metres up to which the map can show the finest lumps
		float sm = max(big * 0.26, 14.0);
		float empty = 9.0, tp = a, dp = 0.0;   // tp, dp: place and density of the sample before
		vec3 J = vec3(0.0);
		int lit = 0;
		for (int i = 0; i < int(steps * 2.2) && T > 0.012; i++) {
			if (t >= b) {
				if (west || te <= tz) break;
				west = true; t = tz + (t - b); b = te; tp = t; dp = 0.0; empty = 9.0; i = min(i, int(steps));
				if (t >= b) break;
			}
			vec3 P = O + V * t;
			WEST = p.cyc.w < 0.999 ? smoothstep(TOWERS, TOWERS + 7000.0, O.x - P.x) : 0.0;
			float h = length(vec3(P.x - O.x, P.y, P.z - O.z)) - RG;
			float far = smoothstep(15000.0, 30000.0, t), lod = t < fine ? smoothstep(fine * 0.45, fine, t) - 1.0 : smoothstep(fine, 30000.0, t);
			if (empty > 4.0) {   // long stride until something is there, then step back; in a tall layer it is held to the size a puff has at that distance
				float far_step = west ? 800.0 : min(big * 0.73, 130.0 + t * 0.022);
				if (cloud(P.xz - p.capwind.xy, h, 2.0) <= 0.0) { t += far_step; continue; }
				t = max(tp, t - far_step); empty = 0.0; tp = t; dp = 0.0; continue;   // not back over ground already searched
			}
			float f = field_at(P.xz - p.capwind.xy, h), d = cloud_in(P.xz - p.capwind.xy, h, lod, f), dt = min(sm, 16.0 + t * 0.011) * (1.0 + (WEST > 0.0 ? 0.5 : 2.0) * far + 2.5 * (1.0 - T));   // a step no longer than a lump looks at that distance; longer ones inside, where little is still seen
			if (d <= 0.0 && dp <= 0.0) { empty++; tp = t; t += dt; continue; }
			empty = 0.0;
			// The skin of a cloud is thinner than a step. Find where the ray enters, or the start of the ray decides how solid the edge looks (combs along every outline).
			if (dp <= 0.0) for (int k = 0; k < 3; k++) {
				float m = (tp + t) * 0.5;
				vec3 Q = O + V * m;
				float dm = cloud_in(Q.xz - p.capwind.xy, length(vec3(Q.x - O.x, Q.y, Q.z - O.z)) - RG, lod, f);
				if (dm > 0.0) { t = m; d = dm; P = Q; h = length(vec3(P.x - O.x, P.y, P.z - O.z)) - RG; } else tp = m;
			}
			if (d > 0.0 && (T > 0.3 || lit % 2 == 0)) {   // deep inside, where little is still seen, every second sample is lit anew
				float hb = h - p.cl0.x, above = max(CELL - hb, 0.0), str = FIELD;   // before to_light() moves them on
				vec3 Pl = vec3(P.x - O.x, P.y, P.z - O.z);
				float rr = length(Pl);
				vec3 Tl = textureLod(t_lut, lut_uv(h, dot(Pl, S) / rr, st), 0.0).rgb * Sw;
				float od = dark ? p.cl0.w * above : to_light(P, p.capwind.xy, S, f);
				// Many bounces inside the cloud: each order travels further and forgets direction (Wrenninge 2013).
				float sca = 0.0, wa = 1.0, wb = 1.0, wc = 1.0;
				for (int k = 0; k < 4; k++) { sca += wa * exp(-od * wb) * phase_cloud(c, wc); wa *= 0.42; wb *= 0.26; wc *= 0.5; }
				J = Tl * sca * 2.45;
				// Sky light comes from above through the rest of the cell: thin puffs stay pale underneath, big ones carry a dark base.
				J += amb * (0.40 + 0.60 * exp(-od * 0.05)) / (1.0 + p.cl0.w * above * 0.05) * mix(1.0, 0.35, p.cl1.y);
				J += p.deck.rgb * (1.0 - 0.45 * remap(d, 0.0, p.cl0.w * 2.0)) * (0.75 + 0.5 * V.y) * mix(0.45, 1.25, smoothstep(40.0, 460.0, hb)) * mix(1.6, 0.55, smoothstep(0.34, 0.66, str));
				vec3 below = p.ground.rgb * (Tl * max(S.y, 0.0) * p.deck.w + PI * amb) / PI;
				J += below * 0.45 * exp(-hb / 550.0);
				if (p.ci2.z > 0.0) {   // the city lights the bellies: what looks down is bright, what has cloud below it is not. One look down gives them relief.
					float dn = cloud_in(P.xz - p.capwind.xy, h - 110.0, 1.0, f) * 110.0;
					J += mix(vec3(1.0, p.ci2.w, p.ground.w), vec3(0.76), 0.4) * p.ci2.z * 2.2 * (0.35 + 0.65 * exp(-dn * 0.22)) * exp(-hb / 900.0);
				}
			}
			lit++;
			float tr = exp(-(dp + d) * 0.5 * (t - tp));   // density runs straight from sample to sample
			L += T * (1.0 - tr) * J;
			depth += T * (1.0 - tr) * (t + tp) * 0.5; wsum += T * (1.0 - tr);
			T *= tr;
			tp = t; dp = d;
			t += dt;
		}
		T = T < 0.013 ? 0.0 : T;
	}
	if (wsum > 0.0) {   // air between here and the cloud
		vec3 Ta, La = march(p.capcam.y, V, depth / wsum, 10.0, 1.4, Ta);
		L = L * Ta + La * wsum;
	}
	float tc = shell(r0, V.y, p.ci.w);
	if (p.ci.x > 0.0 && T > 0.02) {
		vec3 P = O + V * tc;
		float od = cirrus(P.xz - p.capwind.zw) * min(1.0 / max(V.y, 0.12), 5.0);
		if (od > 1e-4) {
			vec3 Pl = P - vec3(O.x, 0.0, O.z);
			vec3 Tl = textureLod(t_lut, lut_uv(p.ci.w, dot(normalize(Pl), S), st), 0.0).rgb * Sw, Ta, La = march(p.capcam.y, V, tc, 10.0, 1.4, Ta);
			float k = 1.0 - exp(-od);
			vec3 J = Tl * (0.55 * hg(c, 0.88) + 0.45 * hg(c, 0.25)) * 1.5 + amb * 0.75;
			L += T * k * (J * Ta + La);
			T *= 1.0 - k;
		}
	}
	imageStore(dst, px, vec4(max(L, vec3(0.0)), T));
}
