shader_type spatial;
render_mode blend_premul_alpha, depth_draw_never, cull_back, specular_schlick_ggx;
#include "traffic.gdshaderinc"
varying vec3 v_nrm;
void vertex() { v_pos = VERTEX; v_nrm = NORMAL; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 127); }
void fragment() {
	int id = v_id;
	 float f = clamp(dot(NORMAL, VIEW), 0.0, 1.0); vec3 n = v_nrm, t = base_rough[id].rgb; bool lens = t.r > 0.7;      // lamp glass is clear, window glass is not
	// Film on the inside of the windows: many cars in the sun have it, from hardly any to nearly black; the windscreen stays clear.
	if (!lens && !(n.z < -0.3 && n.y > 0.2)) t *= mix(1.0, 0.16, smoothstep(0.30, 0.95, fract(more.z * 4.63)));
	t = pow(t, vec3(1.0 / max(f, 0.55))); vec2 uv = abs(n.x) > abs(n.z) ? vec2(v_pos.z, v_pos.y) : v_pos.xy; float m = texture(noise, uv * vec2(0.9, 0.6) + state.z * 5.3).r;
	float dust = lens ? 0.0 : clamp(state.x * 1.4 * (0.25 + m), 0.0, 0.35);      // dust lets the sun light the pane and hides what is behind
	ALBEDO = vec3(0.30, 0.28, 0.25) * dust; ROUGHNESS = 0.03 + 0.25 * dust; SPECULAR = 0.5; ALPHA = clamp(1.0 - (1.0 - dust) * dot(t, vec3(0.2126, 0.7152, 0.0722)) * (0.96 - 0.96 * pow(1.0 - f, 5.0)), 0.0, 1.0); PREMUL_ALPHA_FACTOR = 1.0;
}
