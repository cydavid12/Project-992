#[compute]
#version 450
// After the sky is drawn: cloud shade on distant ground, the air between surface and camera, lit air under the street lamps, shafts in the haze round a low sun.
layout(local_size_x = 8, local_size_y = 8) in;
#include "atmo_common.glslinc"
layout(rgba16f, set = 1, binding = 0) uniform restrict image2D img;
layout(set = 1, binding = 1) uniform sampler2D depth_t;
layout(set = 1, binding = 2) uniform sampler2D normal_t;
layout(set = 1, binding = 3) uniform sampler2D shadow_t;
layout(set = 1, binding = 4) uniform sampler3D air_t;
const int LAMPS = 24;
layout(set = 1, binding = 5, std140) uniform Lit {
	vec4 how;                 // lamps in use, scattering of the night air per metre times nits to picture, strength of the shafts, noise seed
	vec4 sun_uv;              // where the sun stands in the picture; z: cosine of the angle from it where shafts end
	vec4 at[LAMPS];           // from the eye, world axes; w: cosine of the cone, -1 for a globe
	vec4 cd[LAMPS];           // colour times candela; w: 1 / metres the halo reaches from the lamp's axis of sight, squared
} lit;
// Light one lamp sends into the eye from the air along the view: the integral of candela / r^2 has a closed form, no marching. Below the head only, and brightest within its cone.
vec3 lamp_air(vec3 V, float d) {
	vec3 sum = vec3(0.0);
	for (int i = 0; i < int(lit.how.x); i++) {
		vec4 P = lit.at[i]; float t0 = dot(P.xyz, V), h2 = max(dot(P.xyz, P.xyz) - t0 * t0, 0.02), f = 1.0 - h2 * lit.cd[i].w;
		if (f <= 0.0) continue;
		float a = 0.0, b = d;
		if (P.w > 0.0) { float s = P.y / (abs(V.y) < 1e-4 ? 1e-4 : V.y); if (V.y > 0.0) b = min(b, s); else a = max(a, s); }
		if (b <= a) continue;
		float ih = inversesqrt(h2), q0 = (a - t0) * ih, q1 = (b - t0) * ih, arc = atan(q1) - atan(q0);
		float in_cone = 1.0;
		if (P.w > 0.0) { vec3 m = V * clamp(t0, a, b) - P.xyz; in_cone = smoothstep(P.w * 0.6, P.w + 0.45, -m.y * inversesqrt(max(dot(m, m), 1e-4))); }
		sum += lit.cd[i].rgb * (arc * ih * f * f * in_cone);
	}
	return sum * lit.how.y;
}
layout(push_constant, std430) uniform C {
	mat4 to_world;     // clip to world direction basis (rotation of inverse view times inverse projection)
	vec4 esun;         // sun on a square surface at the camera without cloud, klux rgb; w = shade at the camera now in use
	vec4 esky;         // sky light on level ground klux rgb; w = kcd/m2 to picture value
	vec4 size;         // picture size, shade strength, 1: there are no normals, take them from the depth
	vec4 sun_view;     // direction to the light in view axes
} c;
float path(float h0, float vy, float d, float H) {
	float a = exp(-max(h0, 0.0) / H), k = d * vy / H;
	return a * (abs(k) < 1e-3 ? d * (1.0 - 0.5 * k) : d * (1.0 - exp(-clamp(k, -30.0, 30.0))) / k);
}
void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy);
	if (px.x >= int(c.size.x) || px.y >= int(c.size.y)) return;
	float z = texelFetch(depth_t, px, 0).r;
	vec2 uv = (vec2(px) + 0.5) / c.size.xy;
	if (z <= 0.0) {      // sky: only the lamps' air lies before it
		if (lit.how.x < 0.5) return;
		vec4 far = c.to_world * vec4(uv * 2.0 - 1.0, 1e-5, 1.0); vec4 was = imageLoad(img, px);
		imageStore(img, px, vec4(was.rgb + lamp_air(far.xyz * inversesqrt(max(dot(far.xyz, far.xyz), 1e-20)), 300.0), was.a)); return;
	}
	vec4 w = c.to_world * vec4(uv * 2.0 - 1.0, z, 1.0);
	vec3 rel = w.xyz / w.w;
	float d = length(rel);
	vec3 V = rel / d, col = imageLoad(img, px).rgb;
	// Direct sun was already dimmed for the camera's own spot; correct it for the surface's spot.
	vec3 wp = p.cam.xyz + rel;
	vec3 S = p.sun.y > -0.02 ? p.sun.xyz : p.moon.xyz;
	vec2 g = wp.xz - S.xz / max(S.y, 0.06) * (wp.y - p.cam.y), su = (g - p.cam.xz) / p.dim.w * 0.5 + 0.5;
	float edge = max(abs(su.x - 0.5), abs(su.y - 0.5));
	if (c.size.z > 0.0 && edge < 0.5) {
		float ndl;
		if (c.size.w > 0.5) {      // the surface through this pixel and its neighbours towards the middle of the picture; only the shade of far clouds hangs on it
			ivec2 q = ivec2(px.x * 2 < int(c.size.x) ? 1 : -1, px.y * 2 < int(c.size.y) ? 1 : -1);
			vec4 a = c.to_world * vec4((vec2(px + ivec2(q.x, 0)) + 0.5) / c.size.xy * 2.0 - 1.0, texelFetch(depth_t, px + ivec2(q.x, 0), 0).r, 1.0);
			vec4 b = c.to_world * vec4((vec2(px + ivec2(0, q.y)) + 0.5) / c.size.xy * 2.0 - 1.0, texelFetch(depth_t, px + ivec2(0, q.y), 0).r, 1.0);
			vec3 n = cross(a.xyz / a.w - rel, b.xyz / b.w - rel);
			ndl = max(dot(n * (dot(n, V) > 0.0 ? -1.0 : 1.0), S) / max(length(n), 1e-9), 0.0);
		} else ndl = max(dot(normalize(texelFetch(normal_t, px, 0).xyz * 2.0 - 1.0), c.sun_view.xyz), 0.0);
		float here = mix(textureLod(shadow_t, su, 0.0).r, c.esun.w, smoothstep(0.42, 0.5, edge));
		float k = c.size.z * smoothstep(30.0, 250.0, d);
		vec3 was = c.esky.rgb + c.esun.rgb * ndl * c.esun.w, now = c.esky.rgb + c.esun.rgb * ndl * here;
		col *= mix(vec3(1.0), clamp(now / max(was, vec3(1e-6)), vec3(0.12), vec3(6.0)), k);
	}
	vec3 od = RAY * path(p.cam.y, V.y, d, HR) + p.mie2.x * path(p.cam.y, V.y, d, p.mie.w) + p.mie2.z * path(p.cam.y, V.y, d, p.mie2.w);
	float el = asin(clamp(V.y, -1.0, 1.0)) / (PI * 0.5);
	vec3 ts = vec3(textureSize(air_t, 0)), t = vec3(atan(V.x, -V.z) / (2.0 * PI), (sign(el) * sqrt(abs(el)) + 1.0) * 0.5, sqrt(min(d / AP_FAR, 1.0)));
	t.yz = (t.yz * (ts.yz - 1.0) + 0.5) / ts.yz;
	vec3 L = textureLod(air_t, t, 0.0).rgb;
	L *= min(1.0, sqrt(d / (AP_FAR / ((ts.z - 1.0) * (ts.z - 1.0)))));   // before the table's second slice (62 m) its straight line in sqrt(d) gave near paint up to 6 times the air it has
	if (lit.how.z > 0.0) {      // the share of open sky on the way to the sun, 8 points, a different one each picture: the upscaler's memory makes it smooth. Haze in a tower's shade is dark, between towers it is bright
		float near = smoothstep(lit.sun_uv.z, 1.0, dot(V, S));
		if (near > 0.0) {
			float j = fract(52.9829189 * fract(dot(vec2(px) + 5.588238 * lit.how.w, vec2(0.06711056, 0.00583715)))), open = 0.0;
			for (int i = 0; i < 8; i++) { vec2 q = mix(uv, lit.sun_uv.xy, (float(i) + j) / 8.0); if (all(greaterThan(q, vec2(0.0))) && all(lessThan(q, vec2(1.0)))) open += texelFetch(depth_t, ivec2(q * c.size.xy), 0).r <= 0.0 ? 1.0 : 0.0; else open += 0.6; }
			open *= 0.125; L *= mix(1.0, 0.30 + 2.6 * open * open, near * lit.how.z);
		}
	}
	vec3 air = L * c.esky.w; if (lit.how.x > 0.5) air += lamp_air(V, d);
	imageStore(img, px, vec4(col * exp(-od) + air, imageLoad(img, px).a));     // alpha carries the engine's skin scattering strength: 1.0 here blurred the whole street
}
