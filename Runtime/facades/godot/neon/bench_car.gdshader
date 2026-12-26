// Test street only: plain car paint under clear coat.
shader_type spatial;
uniform vec3 paint : source_color = vec3(0.6);
#include "neon_light.gdshaderinc"
varying vec3 w; varying vec3 wn;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
void fragment() {
	bool glass = w.y > 0.95 && abs(wn.y) < 0.8 && w.y < 1.36; ALBEDO = glass ? vec3(0.02) : paint; METALLIC = glass ? 0.0 : 0.5; ROUGHNESS = glass ? 0.05 : 0.45; CLEARCOAT = 0.8; CLEARCOAT_ROUGHNESS = 0.04;
	if (w.y < 0.42) { ALBEDO = vec3(0.01); METALLIC = 0.0; }
#ifdef P992_NEON
	EMISSION = p992_neon_body(w, normalize(wn), normalize(w - CAMERA_POSITION_WORLD), ALBEDO, 0.8);
#endif
}
