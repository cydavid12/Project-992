shader_type spatial;
// Everything soft of the small life: spray and wash behind boats, steam, the disc of a spinning rotor, lamps, moths. No texture. Colour is already multiplied by its cover, so one draw holds both mist and light.
render_mode blend_premul_alpha, depth_draw_never, cull_disabled, diffuse_lambert_wrap, specular_disabled, shadows_disabled, world_vertex_coords;
#include "life_slots.gdshaderinc"
global uniform float p992_night;
global uniform vec2 p992_wind;
varying flat int what;           // 1 puff, 2 lamp, 3 rotor disc, 4 moth, 5 wash on the water
varying vec2 u; varying vec4 col; varying float seed;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }

// CUSTOM0 = (what, phase, life in seconds, size), CUSTOM1 = where it starts; CUSTOM2 = its speed, and its fall in m/s2 (negative: it rides on the wind); COLOR the tint, alpha the cover
void vertex() {
	vec3 node = MODEL_MATRIX[3].xyz; bool odd = node.x > 500.0; int s = int(UV2.x + 0.5); mat3x4 r = life_rows(s, odd); vec4 d = life_data(s, odd, 3), e = life_data(s, odd, 4);
	what = int(CUSTOM0.x + 0.5); u = UV * 2.0 - 1.0; col = COLOR; seed = CUSTOM0.y; vec3 p = CUSTOM1.xyz; float size = CUSTOM0.w; bool board = true; float scale = length(r[0].xyz); vec3 drift = vec3(0.0);
	if (what == 1) {
		float age = fract(e.z / CUSTOM0.z + seed), t = age * CUSTOM0.z; seed += floor(e.z / CUSTOM0.z + seed) * 0.37;
		p += CUSTOM2.xyz * t; p.y -= max(CUSTOM2.w, 0.0) * 0.5 * t * t; size *= mix(0.35, 1.0, sqrt(age)); col.a *= smoothstep(0.0, 0.10, age) * (1.0 - age) * (1.0 - age) * d.w; if (CUSTOM2.w < 0.0) drift = vec3(p992_wind.x, 0.0, p992_wind.y) * 0.35 * t * age; if (CUSTOM2.w > 0.01) p.y = max(p.y, 0.05);
		float a = seed * 40.0 + age * 0.8; u = vec2(u.x * cos(a) - u.y * sin(a), u.x * sin(a) + u.y * cos(a));
	} else if (what == 2) col.rgb *= 9000.0 * e.y * (seed > 0.0 ? step(fract(e.z * 0.9), 0.08) : 1.0);
	else if (what == 4) { float t = e.z * (2.1 + fract(seed * 7.0)); p += vec3(sin(t * 1.7 + seed * 9.0) * 0.42 + sin(t * 4.3) * 0.12, sin(t * 2.3 + seed * 5.0) * 0.22 - 0.1, cos(t * 1.3 + seed * 13.0) * 0.42 + cos(t * 5.1) * 0.1); u.y *= 1.0 + 1.6 * abs(sin(e.z * 21.0 + seed * 30.0)); }
	else { p = VERTEX - node; board = false; if (what == 5) col.a *= d.w; }
	vec3 w = vec3(dot(r[0], vec4(p, 1.0)), dot(r[1], vec4(p, 1.0)), dot(r[2], vec4(p, 1.0))) + drift;
	if (board) {
		vec3 c = (VIEW_MATRIX * vec4(w, 1.0)).xyz; float px = -c.z * 2.0 / (VIEWPORT_SIZE.x * PROJECTION_MATRIX[0][0]);
		if (what == 2) size *= clamp(-c.z / 160.0, 1.0, 5.0); size *= step(1e-4, scale);
		if (what == 4) { float k = max(size, px * 1.5); col.a *= size * size / (k * k + 1e-9); size = k; }
		vec2 o = (UV * 2.0 - 1.0) * size; w = (INV_VIEW_MATRIX * vec4(c + vec3(o, 0.0), 1.0)).xyz;
	}
	VERTEX = w; NORMAL = vec3(0.0, 1.0, 0.0);
}

void fragment() {
	float a = 0.0; vec3 glow = vec3(0.0); float r2 = dot(u, u);
	if (what == 1) { float n = noise(u * 2.3 + seed * 17.0) * 0.65 + noise(u * 5.1 - seed * 11.0) * 0.35; a = smoothstep(0.18, 0.75, n * 1.25 * (1.0 - r2) + 0.10 * (1.0 - r2)) * smoothstep(1.0, 0.5, r2) * col.a; }
	else if (what == 2) { float r = sqrt(r2); glow = col.rgb * (exp(-r2 * 60.0) + 0.05 * exp(-r * 6.0)) * smoothstep(1.0, 0.6, r); }
	else if (what == 3) { float r = sqrt(r2); a = col.a * smoothstep(1.0, 0.985, r) * (0.55 + 0.45 * smoothstep(0.0, 0.9, r)); }
	else if (what == 4) a = col.a * smoothstep(1.0, 0.4, r2);
	else a = col.a * smoothstep(0.35, 0.8, noise(u * vec2(3.0, 9.0) + seed) * 0.6 + noise(u * vec2(9.0, 31.0)) * 0.4 + 0.25 * (1.0 - abs(u.x))) * smoothstep(1.0, 0.55, abs(u.x)) * smoothstep(1.0, 0.0, u.y);
	ALBEDO = col.rgb * a * float(what != 2); ALPHA = a; ROUGHNESS = 1.0; EMISSION = glow; PREMUL_ALPHA_FACTOR = 1.0;
}
