#include common
#include bounce
// Letters of a shop sign, cut out of the sign sheet: 7 cm deep with visible sides (light = 1 lit faces, 0 painted), or flat print on canvas (CUSTOM0.y = 1).
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
global uniform float p992_hour;
varying flat vec4 cu; varying vec3 T; varying vec3 B; varying vec3 at;
bool open_now(float packed) { float o = floor(packed / 1000.0 + 0.001) * 0.1, c = mod(packed + 0.5, 1000.0) * 0.1; if (c < 0.2) return false; if (c - o > 23.8) return true; float h = p992_hour; if (h < 5.0 && h + 24.0 < c) h += 24.0; return h > o && h < c; }
void vertex() { cu = CUSTOM0; at = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	float edge = 0.5; float a = texture(a_t, UV).a; vec3 c = COLOR.rgb; float side = 0.0;
	if (a < edge) {
		if (cu.y > 0.5 || VERTEX.z < -45.0) discard;
		// where the ray meets the sides: three steps through the depth of the letters. d(uv) per metre of the board from the picture's own derivatives.
		vec3 dx = dFdx(VERTEX), dy = dFdy(VERTEX); vec2 ux = dFdx(UV), uy = dFdy(UV); vec3 n = NORMAL; vec3 v = normalize(-VIEW); vec3 s = v / max(-dot(v, n), 0.12); s += n;       // way along the board per metre of depth
		vec3 r1 = cross(dy, n), r2 = cross(n, dx); float det = dot(dx, r1); vec2 duv = (ux * dot(r1, s) + uy * dot(r2, s)) / (abs(det) < 1e-12 ? 1e-12 : det);
		float hit = 0.0; for (int i = 1; i <= 3; i++) if (textureLod(a_t, UV + duv * 0.023 * float(i), 1.0).a > edge) { hit = 1.0; break; }
		if (hit < 0.5) discard;
		side = 1.0;
	}
	bool on = cu.x > 0.5 && open_now(cu.z); vec3 face = c; float n1 = texture(noise_t, UV * 5.0 + cu.w * 0.1).r;
	ALBEDO = face * mix(0.8, 1.0, n1) * mix(1.0, 0.42, side); ROUGHNESS = 0.45; SPECULAR = 0.5;
	EMISSION = on && side < 0.5 ? mix(face, vec3(1.0, 0.86, 0.68), 0.35) * mix(18.0, 210.0, p992_night) : vec3(0.0);
}
