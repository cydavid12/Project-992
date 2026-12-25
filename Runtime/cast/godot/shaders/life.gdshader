shader_type spatial;
// Bodies of the small life (life_mesh.gd). No texture is read; one draw for what flies and swims, one for what stands on the street and throws a shadow.
render_mode cull_disabled, diffuse_burley, world_vertex_coords;
#include "life_slots.gdshaderinc"
global uniform float p992_night;
global uniform float p992_wetness;
varying flat ivec2 kind;         // material, slot
varying flat vec4 look;          // tint, lights, clock
varying vec3 at;                 // place on the model, metres
varying vec3 eye;                // from the eye, in the model's axes
// materials: 0 dull, 1 feather, 2 gelcoat and paint, 3 dark glass, 4 metal, 5 cruise ship side, 6 airliner cabin, 7 rubber, 8 lamp, 9 thin cloth, 10 wet skin, 11 painted, takes the tint, 12 cloth, takes the tint

vec3 tone(float t) {             // the colours that boats, sails and shirts come in
	const vec3 c[8] = { vec3(0.80, 0.81, 0.80), vec3(0.74, 0.77, 0.78), vec3(0.035, 0.07, 0.16), vec3(0.42, 0.62, 0.68), vec3(0.78, 0.76, 0.69), vec3(0.50, 0.035, 0.03), vec3(0.09, 0.10, 0.11), vec3(0.22, 0.45, 0.42) };
	return c[int(fract(t) * 7.99)];
}
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }

void vertex() {
	vec3 node = MODEL_MATRIX[3].xyz; bool odd = node.x > 500.0; int s = int(UV2.x + 0.5); kind = ivec2(int(UV2.y + 0.5), s);
	vec3 p = VERTEX - node; vec3 n = NORMAL; at = p;
	life_move(p, n, CUSTOM0, CUSTOM1.xyz, life_data(s, odd, 3)); look = life_data(s, odd, 4);
	mat3x4 r = life_rows(s, odd);
	VERTEX = vec3(dot(r[0], vec4(p, 1.0)), dot(r[1], vec4(p, 1.0)), dot(r[2], vec4(p, 1.0)));
	NORMAL = normalize(vec3(dot(r[0].xyz, n), dot(r[1].xyz, n), dot(r[2].xyz, n)) + vec3(0.0, 1e-6, 0.0));
	vec3 v = VERTEX - CAMERA_POSITION_WORLD; float big = max(dot(r[0].xyz, r[0].xyz) + dot(r[1].xyz, r[1].xyz) + dot(r[2].xyz, r[2].xyz), 1e-6) / 3.0; eye = (r[0].xyz * v.x + r[1].xyz * v.y + r[2].xyz * v.z) / big;
}

void fragment() {
	int m = kind.x; vec3 c = COLOR.rgb; float rough = 0.85, metal = 0.0, spec = 0.35; vec3 thin = vec3(0.0), glow = vec3(0.0);
	if (m == 1) {                                  // barbs of the feathers, only where a pixel is finer than they are
		float near = 1.0 - smoothstep(0.004, 0.012, fwidth(at.x) + fwidth(at.z)); c *= 1.0 - 0.22 * near * smoothstep(0.55, 0.95, fract(UV.x * 1.0)); rough = 0.72; spec = 0.25; thin = c * 0.30;
	} else if (m == 2 || m == 11) {
		if (m == 11) c = tone(look.x) * COLOR.rgb; rough = 0.16; spec = 0.5;
		float low = smoothstep(0.55, 0.0, at.y); c = mix(c, c * vec3(0.72, 0.66, 0.50), low * 0.55); rough += low * 0.3;       // scum above the waterline
	} else if (m == 3) { rough = 0.05; spec = 0.6; glow = vec3(1.0, 0.72, 0.42) * look.y * 9.0; }
	else if (m == 4) { metal = 0.9; rough = 0.34; }
	else if (m == 7) { rough = 0.62; }
	else if (m == 8) { glow = c * (look.y > 0.01 ? 6000.0 * look.y : 0.0); c *= 0.6; rough = 0.2; }
	else if (m == 9 || m == 12) { if (m == 12) c = tone(look.x) * COLOR.rgb; rough = 0.9; spec = 0.2; thin = c * 0.55; }
	else if (m == 10) { rough = mix(0.10, 0.22, clamp(c.r * 2.0, 0.0, 1.0)); spec = 0.6; }
	else if (m == 6) {                             // two rows of small windows, a door now and then
		float w = 0.53; vec2 u = vec2(at.z / w, (at.y - UV.y) / 0.36); float px = fwidth(u.x); vec2 f = abs(fract(u) - 0.5); float in_ = step(abs(at.y - UV.y - 0.18), 0.18) * smoothstep(0.27, 0.27 - px, f.x);
		c = mix(c, vec3(0.03, 0.035, 0.04), mix(in_, 0.45 * step(abs(at.y - UV.y - 0.18), 0.18), smoothstep(0.4, 1.0, px))); rough = 0.24; spec = 0.5; glow = vec3(1.0, 0.85, 0.65) * 40.0 * in_ * look.y;
	} else if (m == 5) {                           // cabins behind balconies: a room 1.7 m deep seen past a glass rail, never a painted grid
		const vec2 cell = vec2(3.1, 2.85); vec2 u = vec2(at.z, at.y - UV.y) / cell; vec2 id = floor(u); vec2 f = fract(u); vec2 px = fwidth(u);
		vec3 v = normalize(eye); float across = max(abs(v.x), 0.12); vec2 slide = vec2(v.z, v.y) / across; const float deep = 1.7;
		vec2 q = f * cell; vec2 wall = q + slide * deep;                          // where the ray meets the back wall of this balcony
		vec2 t = vec2(slide.x > 0.0 ? (cell.x - 0.09 - q.x) / slide.x : (q.x - 0.09) / max(-slide.x, 1e-4), slide.y > 0.0 ? (cell.y - 0.34 - q.y) / slide.y : q.y / max(-slide.y, 1e-4)); float hit = min(t.x, t.y);
		float r = hash(id + floor(look.x * 97.0)); vec3 back = (abs(wall.x - 1.5) < 0.95 && wall.y < 2.15) ? mix(vec3(0.02, 0.028, 0.034), vec3(0.42, 0.40, 0.36), step(0.55, r) * step(abs(wall.x - 1.1 - r * 0.5), 0.4)) : vec3(0.60, 0.60, 0.58);
		vec3 room = hit < deep ? (t.x < t.y ? vec3(0.62) : slide.y > 0.0 ? vec3(0.42) : vec3(0.30, 0.22, 0.15)) * mix(1.0, 0.55, hit / deep) : back * 0.55;
		float rail = step(q.y, 1.08) * step(0.10, q.y); room = mix(room, vec3(0.16, 0.24, 0.27), rail * 0.42); room = mix(room, vec3(0.6), step(abs(q.y - 1.10), 0.035));
		float edge = max(step(cell.y - 0.34, q.y), max(step(q.x, 0.09), step(cell.x - 0.09, q.x))); vec3 near = mix(room, c, edge);
		c = mix(near, c * vec3(0.52, 0.54, 0.56), smoothstep(0.35, 0.9, max(px.x, px.y))); rough = mix(0.5, 0.14, rail * (1.0 - edge)); spec = 0.5;
		glow = vec3(1.0, 0.68, 0.36) * look.y * (1.0 - edge) * step(0.42, r) * mix(6.0, 26.0, fract(r * 7.0));
	}
	c *= 1.0 - 0.3 * p992_wetness * float(m == 0 || m == 9 || m == 12); rough = mix(rough, rough * 0.6, p992_wetness);
	ALBEDO = c * COLOR.a; ROUGHNESS = rough; METALLIC = metal; SPECULAR = spec; BACKLIGHT = thin; EMISSION = glow; AO = COLOR.a; AO_LIGHT_AFFECT = 0.0;
}
