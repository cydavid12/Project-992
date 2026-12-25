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
float shell(float r0, float mu, float h) { float R = RG + h, q = r0 * r0 * (mu * mu - 1.0) + R * R; return q < 0.0 ? -1.0 : -r0 * mu + sqrt(q); }
float phase_cloud(float c, float k) { return 0.72 * hg(c, 0.82 * k) + 0.28 * hg(c, -0.22 * k); }

float to_light(vec3 P, vec2 off, vec3 S) {
	float t = 0.0, od = 0.0, len = (p.cl0.y - p.cl0.x) * 0.012 + 12.0;
	for (int i = 0; i < 7; i++) {
		vec3 q = P + S * (t + len * 0.5);
		float h = length(q) - RG;
		if (h > p.cl0.y) break;
		od += cloud(q.xz - off, h, i > 3 ? 1.0 : 0.0) * len;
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
	// Columns crowd together around the heading: x + 2x^3 spends a third of the width on the view ahead.
	float x = u.x * 2.0 - 1.0, az = p.cyc.z + PI * (x + 3.0 * x * x * x) / 4.0, el = u.y * u.y * PI * 0.5 + 0.0005;
	vec3 V = dir_ae(az, el);
	float r0 = RG + max(p.capcam.y, 1.0);
	vec3 O = vec3(p.capcam.x, r0, p.capcam.z);
	vec3 S = p.sun.w * p.sun.y >= p.moon.w * p.moon.y || p.sun.y > -0.02 ? p.sun.xyz : p.moon.xyz;
	vec3 Sw = SUNC * (S == p.sun.xyz ? p.sun.w : p.moon.w);
	vec2 st = vec2(textureSize(t_lut, 0));
	float c = dot(V, S);
	vec3 amb = (sky_at(0.0, 1.2) * 2.0 + sky_at(1.0, 0.45) + sky_at(3.1, 0.45) + sky_at(5.2, 0.45)) / 5.0;

	vec3 L = vec3(0.0);
	float T = 1.0;
	float a = shell(r0, V.y, p.cl0.x), b = shell(r0, V.y, p.cl0.y), depth = 0.0, wsum = 0.0;
	if (p.capcam.y > p.cl0.x) a = 0.0;
	a = max(a, 0.0);
	if (p.cl0.z > 0.0 && a < 70000.0) {
		b = min(b, a + 24000.0);
		float steps = p.dim.z, big = (b - a) / steps, t = a + big * fract(52.9829189 * fract(dot(vec2(px) + p.cyc.w * 5.588, vec2(0.06711056, 0.00583715))));
		float sm = max(big * 0.22, 14.0);
		float empty = 9.0;
		for (int i = 0; i < int(steps * 2.2) && t < b && T > 0.012; i++) {
			vec3 P = O + V * t;
			float h = length(vec3(P.x - O.x, P.y, P.z - O.z)) - RG;
			float far = smoothstep(15000.0, 30000.0, t);
			if (empty > 6.0) {   // long stride until something is there, then step back
				if (cloud(P.xz - p.capwind.xy, h, 1.0) <= 0.0) { t += big * 0.7; continue; }
				t = max(a, t - big * 0.7); empty = 0.0; continue;
			}
			float d = cloud(P.xz - p.capwind.xy, h, far), dt = sm * (1.0 + 2.0 * far);
			if (d <= 0.0) { empty++; t += dt; continue; }
			empty = 0.0;
			float hf = remap(h, p.cl0.x, p.cl0.y);
			vec3 Pl = vec3(P.x - O.x, P.y, P.z - O.z);
			float rr = length(Pl);
			vec3 Tl = textureLod(t_lut, lut_uv(h, dot(Pl, S) / rr, st), 0.0).rgb * Sw;
			float od = to_light(vec3(P.x, P.y, P.z), p.capwind.xy, S);
			// Many bounces inside the cloud: each order travels further and forgets direction (Wrenninge 2013).
			float sca = 0.0, wa = 1.0, wb = 1.0, wc = 1.0;
			for (int k = 0; k < 4; k++) { sca += wa * exp(-od * wb) * phase_cloud(c, wc); wa *= 0.52; wb *= 0.28; wc *= 0.5; }
			float up_od = p.cl0.w * (1.0 - hf) * (p.cl0.y - p.cl0.x);
			vec3 J = Tl * sca * 2.1;
			J += amb * mix(0.62, 1.0, hf) * (0.45 + 0.55 * exp(-od * 0.05)) * exp(-up_od * 0.02 * p.cl1.y);
			J += p.deck.rgb * (1.0 - 0.45 * remap(d, 0.0, p.cl0.w * 2.0)) * (0.75 + 0.5 * V.y);
			vec3 below = p.ground.rgb * (Tl * max(S.y, 0.0) * p.deck.w + PI * amb) / PI;
			J += (below * 0.55 + vec3(1.0, p.ci2.w, p.ground.w) * p.ci2.z) * (1.0 - hf) ;
			float tr = exp(-d * dt);
			L += T * (1.0 - tr) * J;
			depth += T * (1.0 - tr) * t; wsum += T * (1.0 - tr);
			T *= tr;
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
