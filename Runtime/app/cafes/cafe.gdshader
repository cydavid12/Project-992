// Everything on a cafe terrace but the glasses: one material, one surface per model. Opaque, no discard.
// Cost: one texture read a pixel (array of 4 small patterns, 128 px), a second one for the dirt nearer than 40 m.
// UV2.x class (kit.gd), UV2.y share of the instance's colour; canvas: looseness of the edge. INSTANCE_CUSTOM: x = colour, y = second colour (both packed 0xRRGGBB),
// z = canvas: light under it, others: light of the table lamp 0..1 (minus: heater burning), w = canvas: 0 plain, 1 every other panel, 2 and more stripes per panel; others: where the lamp stands (m along +Z).
shader_type spatial;
render_mode cull_disabled;
global uniform float p992_night; global uniform float p992_time; global uniform vec2 p992_wind; global uniform float p992_wetness; global uniform vec3 p992_origin;
uniform sampler2DArray kit_t : filter_linear_mipmap_anisotropic, repeat_enable;
varying flat int cls; varying vec3 tint; varying flat vec3 tint2; varying flat vec2 own; varying vec3 glow; varying float dist; varying float up;
const float ROUGH[14] = {0.42, 0.92, 0.55, 0.62, 0.16, 0.48, 0.35, 0.7, 0.4, 0.86, 0.88, 0.3, 0.75, 0.55};
const float METAL[14] = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.0, 0.0};
const float LAYER[14] = {0.0, 3.0, 1.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 3.0, 0.0, 0.0, 0.0};
const float SCALE[14] = {1.7, 2.0, 3.2, 9.0, 0.6, 1.3, 1.0, 1.0, 1.0, 1.4, 5.0, 2.2, 1.1, 9.0};
vec3 rgb(float p) { int i = int(p + 0.5); vec3 c = vec3(float((i >> 16) & 255), float((i >> 8) & 255), float(i & 255)) / 255.0; return c * (c * (c * 0.305306011 + 0.682171111) + 0.012522878); }
void vertex() {
	cls = int(UV2.x + 0.5); own = INSTANCE_CUSTOM.zw; vec3 mine = rgb(INSTANCE_CUSTOM.x); tint2 = rgb(INSTANCE_CUSTOM.y); glow = vec3(0.0);
	vec3 at = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz + p992_origin; float wind = length(p992_wind);
	if (cls == 1) {      // canvas: the roof breathes, the valance flaps with gusts that travel down the wind
		tint = mine; float g = dot(at.xz, p992_wind / max(wind, 0.1)); float gust = 0.55 + 0.45 * sin(p992_time * 0.9 - g * 0.12) * sin(p992_time * 0.37 - g * 0.05 + 1.0); float push = min(wind * gust, 14.0);
		VERTEX += NORMAL * (sin(p992_time * 5.2 + VERTEX.x * 4.1 + VERTEX.z * 3.3 + g) * 0.0055 * push * UV2.y + sin(p992_time * 2.1 + UV.x * 2.3 + g) * 0.0016 * push * sin(clamp(UV.y, 0.0, 1.0) * PI));
		glow = vec3(1.0, 0.72, 0.42) * max(own.x, 0.0) * p992_night;
	} else {
		tint = mix(COLOR.rgb, COLOR.rgb * mine, UV2.y);
		if (cls == 5) VERTEX.xz += (vec2(sin(p992_time * 1.7 + VERTEX.x * 5.0 + at.x), sin(p992_time * 1.3 + VERTEX.z * 5.0 + at.z)) * 0.004 + p992_wind * 0.0012) * wind * 0.4 * max(VERTEX.y - 0.5, 0.0) * UV.x;
		float s = max(own.x, 0.0) * p992_night;
		if (s > 0.0) {      // the little lamp on the table as a real point of light, and the soft light of canvas and porch from above
			vec3 l = vec3(0.0, 0.97, own.y) - VERTEX; float d2 = dot(l, l) + 0.015; vec3 n = NORMAL; float ndl = cls == 5 ? 0.5 : max(dot(n, l) / sqrt(d2), 0.0);
			glow = s * (vec3(1.0, 0.66, 0.36) * min(ndl * 0.75 / d2, 9.0) * step(own.y, 5.0) + vec3(1.0, 0.76, 0.5) * 1.5 * (0.55 + 0.45 * n.y));
		}
	}
	up = (mat3(MODEL_MATRIX) * NORMAL).y; dist = length((VIEW_MATRIX * MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz);
}
void fragment() {
	vec3 t = texture(kit_t, vec3(UV * SCALE[cls], LAYER[cls])).rgb; vec3 c = tint * (0.5 + t.r); float ro = ROUGH[cls]; float shade = COLOR.a; vec3 e = vec3(0.0);
	NORMAL_MAP = vec3(t.gb, 1.0); NORMAL_MAP_DEPTH = cls == 3 ? 1.0 : 0.55;
	if (cls == 1) {
		float rib = abs(fract(UV.x + 0.5) - 0.5); float w = fwidth(UV.x) + 0.004;
		float second = own.y > 1.5 ? step(0.5, fract(UV.x * own.y + 0.25)) : own.y > 0.5 ? step(0.5, fract(UV.x * 0.5)) : 0.0; c = mix(tint, tint2, second) * (0.5 + t.r);
		c *= 1.0 - 0.28 * smoothstep(w + 0.012, 0.0, rib) - 0.16 * smoothstep(0.02, 0.0, abs(UV.y - 1.185));      // seams and hem
		float d = dist < 40.0 ? texture(kit_t, vec3(UV * vec2(0.31, 0.7) + tint.rg, 0.0)).r : 0.5; c = mix(c, vec3(dot(c, vec3(0.3, 0.6, 0.1))) * vec3(1.05, 1.0, 0.92), 0.12 + 0.2 * smoothstep(0.45, 0.8, d)); c *= 0.82 + 0.36 * d;      // bleached and stained
		if (FRONT_FACING) { e = c * glow * 0.35; } else { e = c * glow * 7.0 * (0.35 + 0.65 * smoothstep(1.1, 0.15, UV.y)); shade *= 0.85; }
		BACKLIGHT = c * 0.42;
	} else if (cls == 5) {
		c = tint * (0.8 + 0.4 * t.r) * (1.0 + 0.35 * smoothstep(0.35, 0.0, abs(UV.y))); if (!FRONT_FACING) NORMAL = -NORMAL; BACKLIGHT = c * vec3(0.55, 0.65, 0.25); e = c * glow;
	} else if (cls == 6) { e = c * (0.02 + 55.0 * p992_night * max(own.x, 0.0)); }
	else if (cls == 7) {      // a printed menu: a title, two columns of dishes, prices; grey bars, never words
		vec2 q = UV * vec2(2.0, 17.0); float row = floor(q.y); float col = floor(q.x); vec2 f = fract(q); float len = 0.35 + 0.4 * fract(sin(row * 12.9 + col * 78.2) * 43758.5);
		float ink = step(0.1, f.x) * step(f.x, 0.1 + len) * step(0.35, f.y) * step(f.y, 0.7) + step(0.84, f.x) * step(f.x, 0.94) * step(0.35, f.y) * step(f.y, 0.7); ink *= step(1.0, row) * step(row, 14.0) * step(0.5, mod(row, 5.0));
		float title = step(15.0, row) * step(abs(UV.x - 0.5), 0.2) * step(0.2, f.y); float soft = clamp(1.0 - fwidth(UV.y) * 17.0, 0.0, 1.0); c = mix(tint * 0.93, mix(vec3(0.1), vec3(0.35, 0.03, 0.03), title), mix(0.16, clamp(ink + title, 0.0, 1.0), soft) * 0.85);
		e = c * glow * 1.5;
	} else if (cls == 12) {      // chalk on slate
		vec2 q = UV * vec2(1.0, 9.0); float row = floor(q.y); float len = 0.2 + 0.24 * fract(sin(row * 34.1 + own.x) * 4758.5); float y = q.y - row - 0.5 + 0.12 * sin(UV.x * 90.0 + row * 3.0) * sin(UV.x * 37.0);
		float chalk = step(abs(UV.x - 0.5), len) * smoothstep(0.2, 0.08, abs(y)) * step(0.8, abs(row - 6.0)) * step(0.5, row) * (0.35 + 0.65 * step(0.35, fract(UV.x * 23.0 + sin(row) * 5.0)));
		vec3 pen = row > 6.5 ? vec3(0.8, 0.62, 0.2) : vec3(0.75); c = mix(c * (0.8 + 0.8 * t.r), pen, chalk * 0.75 * clamp(1.4 - fwidth(UV.y) * 14.0, 0.25, 1.0)); e = c * glow;
	} else if (cls == 8) { float hot = own.x < 0.0 ? 1.0 : 0.0; c = mix(c, vec3(0.05), hot); e = hot * vec3(1.0, 0.24, 0.05) * (22.0 + 6.0 * sin(p992_time * 7.0 + UV.y * 40.0)) * (0.35 + 0.65 * t.r); }
	else e = c * glow;
	float dirt = dist < 40.0 && (cls == 0 || cls == 3 || cls == 9) ? texture(kit_t, vec3(UV * 0.9, 0.0)).r : 0.5; c *= 0.75 + 0.5 * dirt;
	float wet = p992_wetness * (cls == 1 ? 0.9 : clamp(up, 0.0, 1.0) * 0.5); c *= 1.0 - 0.35 * wet * step(0.5, ROUGH[cls]); ro = mix(ro, 0.22, wet * (cls == 1 ? 0.35 : 0.8));
	ALBEDO = clamp(c, 0.0, 0.92); ROUGHNESS = ro; METALLIC = METAL[cls]; SPECULAR = cls == 10 || cls == 1 ? 0.2 : 0.5; AO = shade; AO_LIGHT_AFFECT = 0.35; EMISSION = e * mix(1.0, shade, 0.7);
}
