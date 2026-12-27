// Lettering from the sign sheet (fx/neon.py): distances, not pictures, so edges are sharp at any size. Whole part of UV2.x: 0 painted letters, 1 glass tubes,
// 2 the painted sheet metal letters behind the tubes (with their depth) and the light on the wall round them, 3 faces of lit acrylic, 4 dark letters lit from behind.
// Fraction of UV2.x = the sign, UV2.y = its letter. COLOR = gas or paint, COLOR.a = sheet pixels a metre / 512. Cost: 1 texture read; kinds 2 to 4 up to 5 more where
// the sides of the letters are wider than a pixel.
shader_type spatial;
render_mode cull_back, depth_draw_never, blend_premul_alpha, shadows_disabled;      // never seen from behind, where the letters would read mirrored
#include "neon_on.gdshaderinc"
global uniform vec3 p992_origin;
uniform sampler2D sign_t : filter_linear_mipmap_anisotropic, repeat_disable;
uniform float v_scale = 4.0;      // the sheet grows downwards: V is stored against 8192 rows (fx/neon.py Signs.VH), pack.gd sets 8192 / height
const float TUBE = 42.0;          // nits of the glass: about three times the night's white
const float FACE = 24.0;
varying flat float kind; varying flat float on;
void vertex() { kind = floor(UV2.x + 0.0001); on = kind < 0.5 ? 0.0 : neon_on(fract(UV2.x), UV2.y, (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz + p992_origin.xz); }
void fragment() {
	const vec2 SIZE = vec2(4096.0, 8192.0); vec2 q = UV * SIZE; vec2 scale = vec2(1.0, v_scale) / SIZE; float ppm = max(COLOR.a * 512.0, 1.0); vec3 gas = COLOR.rgb;
	vec2 qx = dFdx(q), qy = dFdy(q); float wide = max(length(qx), length(qy)), slim = max(min(length(qx), length(qy)), 0.02);
	vec2 t = texture(sign_t, q * scale).rg; ROUGHNESS = 0.3; SPECULAR = 0.4; PREMUL_ALPHA_FACTOR = 1.0;
	if (kind > 0.5 && kind < 1.5) {
		float d = (1.0 - t.g) * 22.0, r = max(1.05, 0.0085 * ppm), aa = max(fwidth(d), slim); float c = clamp((r - d) / aa + 0.5, 0.0, 1.0) * min(1.0, 2.0 * r / max(slim, 0.5 * wide));
		float mid = 1.0 - min(d * d / (r * r), 1.0); float air = smoothstep(20.0, 2.0, d) / (1.0 + d * d / (0.0006 * ppm * ppm));
		ALBEDO = mix(vec3(0.55, 0.55, 0.52), gas, 0.3) * c * (1.0 - 0.8 * on); ALPHA = c;
		EMISSION = (mix(gas, vec3(1.0), 0.10 + 0.42 * mid * mid) * c * TUBE + gas * air * 1.6 * (1.0 - c)) * on;
	} else {
		float d = (t.r - 0.5) * 24.0, aa = max(fwidth(d), slim); float deep = kind < 0.5 ? 0.0 : 0.07; float side = 0.0; vec2 p = q;
		if (deep > 0.0) {      // the letter is a box: follow the eye down its depth until it meets a side
			vec3 a = dFdx(VERTEX), b = dFdy(VERTEX), N = NORMAL, r = cross(b, N), s = cross(N, a); float det = dot(a, r); det = abs(det) < 1e-12 ? 1e-12 : det;
			vec3 e = normalize(VERTEX); vec2 lat = vec2(dot(r * qx.x + s * qy.x, e), dot(r * qx.y + s * qy.y, e)) / det / max(-dot(e, N), 0.1) * deep; float L = length(lat);
			lat *= min(1.0, 19.0 / max(L, 0.001)); L = min(L, 19.0);
			if (L > slim && d < 0.0) {
				float f = 0.0, lod = max(log2(slim), 0.0), dd = d;
				for (int i = 0; i < 5; i++) { f += max(-dd, 0.6) / L; if (f > 1.0) break; p = q + lat * f; dd = (textureLod(sign_t, p * scale, lod).r - 0.5) * 24.0; if (dd > -0.2) { side = 1.0; break; } }
				if (side < 0.5) p = q + lat;
			}
		}
		float c = max(clamp(d / aa + 0.5, 0.0, 1.0), side); side *= 1.0 - clamp(d / aa + 0.5, 0.0, 1.0);
		if (kind < 0.5) { ALBEDO = gas * c; ALPHA = c; ROUGHNESS = 0.5; }
		else {
			float g = side > 0.0 || c < 0.5 ? textureLod(sign_t, p * scale, max(log2(slim), 0.0)).g : t.g; float dt = (1.0 - g) * 22.0; float near = smoothstep(21.0, 4.0, dt);
			bool tubes = kind < 2.5; vec3 paint = tubes ? mix(vec3(0.78, 0.75, 0.68), gas, 0.35) : kind < 3.5 ? mix(vec3(0.8), gas, 0.8) : vec3(0.10, 0.10, 0.11); paint *= mix(1.0, 0.45, side);
			ALBEDO = paint * c; ALPHA = c; ROUGHNESS = 0.45;
			if (tubes) EMISSION = gas * (paint * c * 14.0 * near / (1.0 + dt * dt / (0.0009 * ppm * ppm)) + (1.0 - c) * 7.0 * near / (1.0 + dt * dt / (0.004 * ppm * ppm))) * on;
			else { float out_ = max(-(t.r - 0.5) * 24.0, 0.0); float wall = smoothstep(12.0, 0.0, out_); wall *= wall;
				if (kind < 3.5) EMISSION = gas * (c * (1.0 - side) * FACE * mix(0.72, 1.0, smoothstep(0.0, 5.0, d)) + side * 5.0 + (1.0 - c) * wall * 2.2) * on;
				else EMISSION = gas * (1.0 - c) * wall * 14.0 * on; }
		}
	}
	SPECULAR = 0.4 * ALPHA;      // clear parts of the sheet have no gloss of their own: every sign lay in a pale box
}
