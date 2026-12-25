shader_type spatial;
render_mode blend_premul_alpha, depth_draw_never, cull_back, specular_schlick_ggx;
#include "traffic.gdshaderinc"
void vertex() { v_pos = VERTEX; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 127); }
void fragment() {
	int id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 127);   // interpolated: can leave the array at triangle edges
	 float f = clamp(dot(NORMAL, VIEW), 0.0, 1.0); vec3 t = pow(base_rough[id].rgb, vec3(1.0 / max(f, 0.55)));
	ALBEDO = vec3(0.0); ROUGHNESS = 0.03; SPECULAR = 0.5; ALPHA = clamp(1.0 - dot(t, vec3(0.2126, 0.7152, 0.0722)) * (0.96 - 0.96 * pow(1.0 - f, 5.0)), 0.0, 1.0); PREMUL_ALPHA_FACTOR = 1.0;
}
