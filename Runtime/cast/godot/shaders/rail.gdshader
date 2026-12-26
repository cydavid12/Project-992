shader_type spatial;
// Everything of the railway in one material: coaches, locomotives, containers, rails, sleepers, stones, masts, arms and lamps.
// COLOR.rgb: colour (linear). UV: metres along and up (or across). UV2.x: what it is, UV2.y: a number of that kind.
render_mode diffuse_burley;
global uniform float p992_wetness; global uniform float p992_night;
uniform float nits = 1.0;                                  // 1 in the app (physical light), about 0.0004 in a scene without it
instance uniform vec4 look : instance_index(0) = vec4(0.9, 0.5, 0.05, 0.0);      // accent colour, seed
instance uniform vec4 lamps : instance_index(1) = vec4(0.0);                     // blinking lamp A, B, head lamps, rooms lit
varying flat int id;
varying flat float num;
varying vec3 world;

float h1(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 h2(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float ns(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), f.x), f.y); }
float line(float x, float at, float w, float px) { return 1.0 - smoothstep(w, w + px, abs(x - at)); }

void vertex() { id = int(UV2.x + 0.5); num = UV2.y; world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec3 c = COLOR.rgb; float rough = 0.5, metal = 0.0, spec = 0.5; vec3 em = vec3(0.0); vec2 u = UV; vec2 fw = fwidth(UV) + 1e-5; float far = max(fw.x, fw.y); vec3 n = NORMAL; vec3 T = normalize(TANGENT); vec3 B = normalize(BINORMAL); vec2 tilt = vec2(0.0);
	float seed = look.w; float wet = p992_wetness;
	if (id == 0 || id == 1) {                                  // painted side of a coach or locomotive; 1: with windows
		float dust = ns(u * vec2(0.7, 2.3) + seed * 17.0) * 0.6 + ns(u * vec2(6.0, 1.1)) * 0.4;
		float low = 1.0 - smoothstep(0.9, 2.4, u.y);
		if (num > 0.5 && num < 1.5) c = look.rgb;              // the coloured part
		rough = 0.26 + 0.25 * low * dust; spec = 0.5;
		c = mix(c, vec3(0.20, 0.165, 0.13), clamp(low * (0.25 + 0.55 * dust) * 0.55, 0.0, 0.6));
		c *= 1.0 - 0.12 * smoothstep(0.55, 0.9, ns(vec2(u.x * 5.0, u.y * 0.35) + 3.0 + seed * 9.0));      // water marks
		float seam = max(line(fract(u.x / 3.25) * 3.25, 1.62, 0.006, fw.x), line(u.y, 1.28, 0.006, fw.y)); c *= 1.0 - 0.45 * seam * smoothstep(0.05, 0.01, far);
		tilt = vec2(ns(u * vec2(0.9, 0.5) + 7.0) - 0.5, ns(u * vec2(0.6, 1.1) + 2.0) - 0.5) * 0.012;      // sheet metal is never flat
		if (id == 1) {
			float x = mod(u.x, 1.92) - 0.96; vec2 q = abs(vec2(x, u.y - 2.42)) - vec2(0.80, 0.42) + 0.13; float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 0.13;
			float band = smoothstep(0.62, 0.60, abs(u.y - 2.42)); float glass = 1.0 - smoothstep(-0.01, 0.01 + far, d); float cell = floor(u.x / 1.92);
			c = mix(c, vec3(0.012, 0.013, 0.015), band); rough = mix(rough, 0.12, band); c = mix(c, vec3(0.006, 0.009, 0.010), glass); rough = mix(rough, 0.035, glass); spec = mix(spec, 0.62, glass); tilt *= 1.0 - 0.6 * glass;
			vec2 r = vec2(x + dot(VIEW, T) * 0.55, u.y + dot(VIEW, B) * 0.55);                               // the room behind it, moved by the eye
			float seat = 1.0 - smoothstep(0.0, 0.03 + far, max(abs(mod(r.x + 0.48, 0.96) - 0.48) - 0.24, r.y - 2.48)); float head = 1.0 - smoothstep(0.0, 0.02 + far, length(vec2(mod(r.x + 0.48, 0.96) - 0.48, r.y - 2.58)) - 0.105); head *= step(0.45, h1(vec2(cell * 2.0 + floor((r.x + 0.48) / 0.96), seed * 31.0)));
			vec3 room = mix(vec3(1.0, 0.90, 0.76), vec3(0.32, 0.30, 0.30), smoothstep(2.9, 2.1, r.y)); room = mix(room, vec3(0.055, 0.06, 0.075), max(seat, head)); room += vec3(1.2, 1.1, 0.95) * line(r.y, 2.86, 0.03, far);
			em += glass * room * lamps.w * 45.0;
		}
	} else if (id == 2) {                                      // running gear: oil, brake dust
		float d = ns(world.xz * 7.0 + u * 5.0); c = mix(c, vec3(0.13, 0.085, 0.055), 0.25 + 0.4 * d); rough = 0.75; metal = 0.15;
	} else if (id == 3) {                                      // rail: worn bright on top, rust on its sides
		float top = smoothstep(0.7, 0.95, abs((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).y)) * (num < 0.5 ? 1.0 : 0.0); float worn = top * smoothstep(0.036, 0.024, abs(u.y));
		c = mix(vec3(0.135, 0.062, 0.032) * (0.7 + 0.6 * ns(u * vec2(9.0, 40.0))), vec3(0.62, 0.60, 0.58), worn); rough = mix(0.85, 0.22, worn); metal = worn;
	} else if (id == 4) {                                      // white head lamp
		c = vec3(0.7); rough = 0.1; em = vec3(1.0, 0.90, 0.74) * max(lamps.z, 0.0) * mix(50000.0, 2600.0, p992_night);
	} else if (id == 5) {                                      // red lamp: 0 A, 1 B, 2 the end of a train, 3 on the arm: both
		float on = num < 0.5 ? lamps.x : num < 1.5 ? lamps.y : num < 2.5 ? max(-lamps.z, 0.0) : max(lamps.x, lamps.y); vec2 q = u * 34.0; float led = far * 34.0 < 0.6 ? smoothstep(0.42, 0.2, length(fract(q) - 0.5)) * 1.9 : 0.85;
		c = vec3(0.10, 0.006, 0.004); rough = 0.12; em = vec3(1.0, 0.03, 0.012) * on * mix(14000.0, 700.0, p992_night) * mix(1.0, led, 0.7);
	} else if (id == 6) {                                      // red and white foil on the arm, leaning stripes
		float s = fract((u.x + u.y) / 0.81); float red = smoothstep(-fw.x, fw.x, (s - 0.5) * 0.81); red *= 1.0; c = mix(vec3(0.78, 0.78, 0.76), vec3(0.50, 0.018, 0.016), red); rough = 0.35; c *= 0.9 + 0.1 * ns(u * 9.0);
		float back = pow(max(dot(VIEW, NORMAL), 0.0), 3.0); em = c * back * p992_night * 9.0;                 // foil throws head lamps back
	} else if (id == 7) {                                      // container: folded steel
		float w = 6.2832 / 0.278; float g = cos(u.x * w); float show = smoothstep(0.12, 0.03, fw.x); tilt.x = clamp(g * 1.6, -0.62, 0.62) * show * step(num, 0.5); c *= 1.0 - 0.18 * show * smoothstep(0.2, -0.9, sin(u.x * w)) * step(num, 0.5);
		float rust = smoothstep(0.66, 0.86, ns(u * vec2(1.7, 0.9) + COLOR.r * 57.0 + COLOR.b * 91.0) * 0.6 + ns(u * vec2(11.0, 3.0)) * 0.4); c = mix(c * (0.75 + 0.35 * ns(u * vec2(2.5, 0.4) + COLOR.g * 40.0)), vec3(0.16, 0.06, 0.03), rust * 0.8); rough = 0.55 + 0.3 * rust;
	} else if (id == 8) {                                      // concrete
		float d = ns(world.xz * 3.1) * 0.5 + ns(world.xz * 23.0) * 0.5; c *= 0.72 + 0.5 * d; rough = 0.88; if (num > 0.5) { float rubber = smoothstep(0.35, 0.6, ns(vec2(world.x * 0.6, world.z * 0.6))); c *= 1.0 - 0.35 * rubber; vec2 j = vec2(fract(u.x / 2.44) * 2.44, 0.0); c *= 1.0 - 0.7 * line(j.x, 1.22, 0.008, fw.x) * smoothstep(0.1, 0.02, far); }
	} else if (id == 9) {                                      // broken granite, stone by stone near the eye
		vec2 p = u * 17.0; float px = far * 17.0; vec3 mean = vec3(0.245, 0.235, 0.222);
		if (px < 0.75) {
			vec2 i = floor(p), f = fract(p); float a = 9.0, b = 9.0; vec2 who = vec2(0.0); vec2 mid = vec2(0.0);
			for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 o = vec2(float(x), float(y)); vec2 r = o + h2(i + o) * 0.85 - f; float d = dot(r, r); if (d < a) { b = a; a = d; who = i + o; mid = r; } else if (d < b) b = d; }
			float gap = smoothstep(0.02, 0.22, sqrt(b) - sqrt(a)); float k = h1(who); vec3 s = mix(vec3(0.17, 0.165, 0.16), vec3(0.36, 0.34, 0.315), k); s = mix(s, vec3(0.27, 0.19, 0.13), step(0.8, h1(who + 9.0)) * 0.6);
			float near = 1.0 - smoothstep(0.3, 0.75, px); c = mix(mean, s * mix(0.22, 1.0, gap), near); tilt = ((h2(who + 3.0) - 0.5) * 1.1 - mid * 0.7) * near;
		} else c = mean;
		c *= 0.8 + 0.4 * ns(u * 0.7); float mid_ = smoothstep(1.4, 0.2, abs(num)); c = mix(c, vec3(0.12, 0.085, 0.062), mid_ * 0.35); rough = 0.92;
	} else if (id == 10) {                                     // galvanised or painted metal
		c *= 0.85 + 0.25 * ns(u * vec2(12.0, 3.0)); rough = 0.42; metal = 0.75;
	} else if (id == 11) {                                     // white board with black edge, reflecting
		rough = 0.4; c *= 0.93 + 0.07 * ns(u * 6.0); em = c * pow(max(dot(VIEW, NORMAL), 0.0), 3.0) * p992_night * 7.0;
	} else if (id == 12) {                                     // plain dark glass
		c = vec3(0.006, 0.009, 0.010); rough = 0.04; spec = 0.62; em = vec3(1.0, 0.86, 0.68) * lamps.w * 9.0 * smoothstep(1.2, 3.6, u.y);
	} else if (id == 13) {                                     // air grilles
		float g = fract(u.y / 0.07); float show = smoothstep(0.05, 0.012, fw.y); c = mix(vec3(0.02), mix(c, vec3(0.006), smoothstep(0.35, 0.55, g)), 0.3 + 0.7 * show); tilt.y = (g < 0.4 ? 0.5 : 0.0) * show; rough = 0.6;
	} else if (id == 14) {                                     // worn road paint
		float hole = smoothstep(0.62, 0.74, ns(world.xz * 9.0) * 0.6 + ns(world.xz * 41.0) * 0.4); if (hole > 0.5) discard; rough = 0.6;
	} else { rough = 0.8; }
	float open_ = clamp((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).y * 0.5 + 0.5, 0.0, 1.0); float w2 = wet * open_;
	c *= 1.0 - 0.35 * w2 * step(0.5, rough); rough = mix(rough, 0.16, w2 * 0.6);
	NORMAL = normalize(n + (T * tilt.x + B * tilt.y));
	ALBEDO = clamp(c, 0.0, 0.9); ROUGHNESS = clamp(rough, 0.03, 1.0); METALLIC = metal; SPECULAR = spec; EMISSION = em * nits;
}
