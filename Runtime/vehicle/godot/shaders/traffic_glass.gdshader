shader_type spatial;
render_mode blend_premul_alpha, depth_draw_never, cull_back, specular_schlick_ggx;
#include "traffic.gdshaderinc"
#include "crush.gdshaderinc"
void vertex() { v_pos = VERTEX; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 127); damage(VERTEX, NORMAL, 0.0, UV); }
void fragment() {
	int id = v_id;
	 float f = clamp(dot(NORMAL, VIEW), 0.0, 1.0); vec3 t = pow(base_rough[id].rgb, vec3(1.0 / max(f, 0.55)));
	ALBEDO = vec3(0.0); ROUGHNESS = 0.03; SPECULAR = 0.5; ALPHA = clamp(1.0 - dot(t, vec3(0.2126, 0.7152, 0.0722)) * (0.96 - 0.96 * pow(1.0 - f, 5.0)), 0.0, 1.0); PREMUL_ALPHA_FACTOR = 1.0;
	if (v_shock > 0.01) {                                          // safety glass: crazed all over, side windows fall out
		if (v_shock > 0.55 && abs(v_pos.x) > 0.62 && abs(NORMAL.y) < 0.75 && cnoise(v_pos * 9.0) < v_shock + 0.1) discard;
		vec3 q = v_pos * 26.0; float a = cnoise(q), b = cnoise(q * 2.3 + 9.0); float web = max(smoothstep(0.045, 0.0, abs(a - 0.5)), 0.7 * smoothstep(0.05, 0.0, abs(b - 0.5))) * smoothstep(0.02, 0.35, v_shock + 0.25 * (cnoise(v_pos * 3.0) - 0.5)); ALBEDO = vec3(0.55 * web); ROUGHNESS = mix(0.03, 0.6, web); ALPHA = max(ALPHA, web * 0.75); }
}
