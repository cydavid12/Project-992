// Thin things of balconies drawn as one sheet with a true, soft share of cover per pixel, so nothing sparkles or steps: upright bars, a glass pane with its clamps, pierced blocks.
// COLOR = colour, COLOR.a = kind: 0.2 bars, 0.5 glass, 0.8 blocks. UV = metres along and up from the foot of the sheet, UV2 = (length, height). No texture reads.
shader_type spatial;
render_mode cull_disabled, depth_draw_never;
global uniform float p992_night;
varying vec3 vt;
void vertex() { vec3 cam = (inverse(MODELVIEW_MATRIX) * vec4(0.0, 0.0, 0.0, 1.0)).xyz; vec3 d = VERTEX - cam; vec3 t = normalize(cross(vec3(0.0, 1.0, 0.0), NORMAL)); vt = vec3(dot(d, t), d.y, dot(d, NORMAL)); }
float cover(float x, float period, float width, float px) {      // share of a pixel of width px that bars of this width hide (box filter)
	float k = max(px, 1e-4) / period; float a = x / period - 0.5 * k, b = a + k; float w = width / period;
	return clamp((floor(b) * w + min(fract(b), w) - floor(a) * w - min(fract(a), w)) / k, 0.0, 1.0);
}
void fragment() {
	vec2 g = UV; vec2 dx = vec2(dFdx(g.x), dFdy(g.x)), dy = vec2(dFdx(g.y), dFdy(g.y)); float px = length(dx), py = length(dy); vec3 c = COLOR.rgb; float a; float rough = 0.45;
	if (!FRONT_FACING) NORMAL = -NORMAL;
	if (COLOR.a < 0.35) {      // bars are 16 mm deep: seen from the side they close up
		float slant = abs(vt.x) / max(abs(vt.z), 0.05); a = cover(g.x, 0.115, min(0.016 + 0.016 * slant, 0.112), px); a = max(a, cover(g.y + 0.04, UV2.y - 0.05, 0.04, py)); c *= 0.72 + 0.28 * a;
	} else if (COLOR.a < 0.65) {
		float post = cover(g.x, 1.45, 0.045, px); float foot = smoothstep(0.07 + py, 0.07 - py, g.y); float v = clamp(dot(normalize(VIEW), NORMAL), 0.0, 1.0); float f = 0.05 + 0.95 * pow(1.0 - v, 5.0);
		a = max(max(post, foot), 0.16 + 0.8 * f); c = mix(vec3(0.10, 0.17, 0.16), c, max(post, foot)); rough = mix(0.05, 0.45, max(post, foot));
	} else {      // pierced concrete blocks, 0.3 m: a ring in a square; the holes show their own depth
		vec2 q = g / 0.30; float w = max(px, py) / 0.30; vec2 slide = vt.xy / max(-vt.z, 0.2) * -0.30; vec2 f0 = fract(q) - 0.5, f1 = f0 + clamp(slide, vec2(-0.5), vec2(0.5)) * 0.6;
		float ring = abs(length(f0) - 0.34) - 0.055, sq = 0.44 - max(abs(f0.x), abs(f0.y)); float solid = max(smoothstep(w, -w, ring), smoothstep(w, -w, sq)); solid = max(solid, smoothstep(w, -w, abs(abs(f0.x) - abs(f0.y)) - 0.04) * step(0.34, length(f0)));
		float back = max(smoothstep(w, -w, abs(length(f1) - 0.34) - 0.055), smoothstep(w, -w, 0.44 - max(abs(f1.x), abs(f1.y)))); float flat_ = smoothstep(0.25, 0.7, w); solid = mix(solid, 0.52, flat_); back = mix(back, 0.6, flat_);
		a = max(solid, back * 0.96); c *= mix(0.32, 1.0, solid); rough = 0.9; a = max(a, 0.55);      // what shines through the holes is the dark behind
		c = mix(c * 0.25, c, max(solid, back));
	}
	ALBEDO = c; ALPHA = clamp(a, 0.0, 1.0); ROUGHNESS = rough; SPECULAR = 0.5; EMISSION = c * vec3(1.0, 0.8, 0.55) * 0.35 * p992_night;
}
