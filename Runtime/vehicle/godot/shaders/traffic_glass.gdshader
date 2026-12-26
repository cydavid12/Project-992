shader_type spatial;
render_mode blend_premul_alpha, depth_draw_never, cull_back, specular_schlick_ggx;
#include "traffic.gdshaderinc"
#include "crush.gdshaderinc"
varying vec3 v_nrm;
varying vec4 v_under;                  // soft shade on the road: place from the middle, half size, metres
varying float v_shock;                 // how hard the glass here was shaken in an accident
void vertex() { v_pos = VERTEX; v_nrm = NORMAL; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 127); v_under = vec4(0.0); v_shock = 0.0;
	if (look[v_id].z > 14.5) { vec2 h = vec2(COLOR.g * 3.0, COLOR.a * 10.0) + 0.28; v_under = vec4(UV * h, h); VERTEX.xz += sign(UV) * 0.28; vec3 to = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz - VERTEX; VERTEX += to * min(0.006, 0.25 / length(to)); } else v_shock = damage(VERTEX, NORMAL, 0.0, UV).y; }       // a little towards the eye, so that the road never cuts it
void fragment() {
	int id = v_id;
	if (look[id].z > 14.5) { vec2 d = v_under.zw - abs(v_under.xy); ALBEDO = vec3(0.0); ROUGHNESS = 1.0; SPECULAR = 0.0; METALLIC = 0.0; ALPHA = 0.90 * smoothstep(0.0, 0.62, d.x) * smoothstep(0.0, 0.70, d.y); PREMUL_ALPHA_FACTOR = 1.0; } else {
	 float f = clamp(dot(NORMAL, VIEW), 0.0, 1.0); vec3 n = v_nrm, t = base_rough[id].rgb; bool lens = t.r > 0.7;      // lamp glass is clear, window glass is not
	// Film on the inside of the windows: many cars in the sun have it, from hardly any to nearly black; the windscreen stays clear.
	if (!lens && !(n.z < -0.3 && n.y > 0.2)) t *= mix(1.0, 0.16, smoothstep(0.30, 0.95, fract(more.z * 4.63)));
	t = pow(t, vec3(1.0 / max(f, 0.55))); vec2 uv = abs(n.x) > abs(n.z) ? vec2(v_pos.z, v_pos.y) : v_pos.xy; float m = texture(noise, uv * vec2(0.9, 0.6) + state.z * 5.3).r;
	float dust = lens ? 0.0 : clamp(state.x * 1.4 * (0.25 + m), 0.0, 0.35);      // dust lets the sun light the pane and hides what is behind
	ALBEDO = vec3(0.30, 0.28, 0.25) * dust; ROUGHNESS = 0.03 + 0.25 * dust; SPECULAR = 0.5; ALPHA = clamp(1.0 - (1.0 - dust) * dot(t, vec3(0.2126, 0.7152, 0.0722)) * (0.96 - 0.96 * pow(1.0 - f, 5.0)), 0.0, 1.0); PREMUL_ALPHA_FACTOR = 1.0;
	if (v_shock > 0.01) {                                          // safety glass: crazed all over, side windows fall out
		if (v_shock > 0.55 && abs(v_pos.x) > 0.62 && abs(v_nrm.y) < 0.75 && cnoise(v_pos * 9.0) < v_shock + 0.1) discard;
		vec3 q = v_pos * 26.0; float a = cnoise(q), b = cnoise(q * 2.3 + 9.0); float web = max(smoothstep(0.045, 0.0, abs(a - 0.5)), 0.7 * smoothstep(0.05, 0.0, abs(b - 0.5))) * smoothstep(0.02, 0.35, v_shock + 0.25 * (cnoise(v_pos * 3.0) - 0.5)); ALBEDO = max(ALBEDO, vec3(0.55 * web)); ROUGHNESS = mix(ROUGHNESS, 0.6, web); ALPHA = max(ALPHA, web * 0.75); } }
}
