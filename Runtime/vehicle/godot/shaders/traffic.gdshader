shader_type spatial;
render_mode cull_back, specular_schlick_ggx;
#include "traffic.gdshaderinc"
#include "crush.gdshaderinc"
uniform float lamp_gain = 1.0;
void vertex() { v_pos = VERTEX; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 127); v_arch = whole_car(VERTEX, NORMAL, COLOR.b, UV); damage(VERTEX, NORMAL, COLOR.b, UV); }
void fragment() {
	int id = v_id;
	 vec4 b = base_rough[id], k = look[id], e = lit_power[id]; int mode = int(k.z + 0.5); vec3 c = b.rgb; float metal = k.x, rough = b.a, coat = k.y; vec3 glow = e.rgb * e.a * level(int(k.w + 0.5));
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0); float px = max(length(dFdx(v_pos)), length(dFdy(v_pos)));
	if (mode == 1) { c = paint.rgb; metal = max(metal, 0.0) + paint.a; c *= mix(1.0, 0.45, paint.a * pow(1.0 - facing, 2.0)); c *= 1.0 + paint.a * 0.25 * (h13(floor(v_pos * 1500.0)) - 0.5) * smoothstep(0.0014, 0.0004, px); }
	else if (mode == 2) c = accent.rgb;
	else if (mode == 4) c = mix(paint.rgb, accent.rgb, ink(5.0, UV));
	else if (mode == 5) c = mix(vec3(0.56, 0.57, 0.57), accent.rgb, ink(5.0, UV));
	else if (mode == 6) { bool jp = accent.a > 1.5 && accent.a < 2.5; c = mix(accent.a < 0.5 ? vec3(0.62, 0.58, 0.50) : vec3(0.66), jp ? vec3(0.015, 0.10, 0.045) : vec3(0.02, 0.022, 0.03), ink(accent.a, UV)); }
	else if (mode == 7) { c = vec3(0.006); glow = vec3(1.0, 0.42, 0.04) * 0.4 * ink(4.0, UV); }
	else if (mode == 8) c = mix(c, vec3(0.075, 0.077, 0.08), smoothstep(0.35, 0.9, state.z));
	else if (mode == 9) { float s = fract(state.z * 7.31); c = s < 0.25 ? vec3(0.55) : s < 0.55 ? vec3(0.012) : s < 0.75 ? vec3(0.35, 0.02, 0.015) : vec3(0.02, 0.06, 0.20); }
	else if (mode == 10) c = mod(floor(v_pos.z / 0.034) + floor(v_pos.y / 0.034), 2.0) > 0.5 ? vec3(0.6) : vec3(0.012);
	else if (mode == 11) c = vec3(0.60, 0.60, 0.58) * mix(0.85, 1.0, vnoise(v_pos * vec3(5.0, 0.5, 7.0) + state.z * 37.0));
	if (lean.w > 0.5 && mode == 1) {                              // police: white, a slanting two-colour band along the flank
		float up = v_pos.y - 0.12 * v_pos.z * 0.5, ink_ = smoothstep(0.60 - px, 0.60 + px, up) * smoothstep(0.80 + px, 0.80 - px, up), thin = smoothstep(0.82 - px, 0.82 + px, up) * smoothstep(0.85 + px, 0.85 - px, up); c = mix(vec3(0.60, 0.60, 0.59), vec3(0.012, 0.035, 0.13), ink_); c = mix(c, vec3(0.45, 0.27, 0.03), thin); metal = 0.0; }
	if (v_crush > 0.002) {                                        // scraped to primer and bare metal along the folds, lamps out
		float w = smoothstep(0.03, 0.16, v_crush), g = cnoise(v_pos * vec3(9.0, 34.0, 9.0)), h2 = cnoise(v_pos * 5.0 + 3.0); float raw = w * smoothstep(0.52, 0.62, g * 0.6 + h2 * 0.5); c = mix(c, vec3(0.30, 0.30, 0.31), raw); metal = mix(metal, 0.55, raw); rough = mix(rough, 0.5, max(raw, w * 0.25)); coat *= 1.0 - max(raw, w * 0.35); c *= 1.0 - 0.45 * w * smoothstep(0.45, 0.2, h2); glow *= 1.0 - smoothstep(0.05, 0.12, v_crush); }
	// Road film: heavy at the sills, streaky, thinning upward. Rain makes it dark and glossy.
	float h = COLOR.a * 3.6; float film = clamp((1.0 - smoothstep(0.15, 0.45 + state.x * 1.5, h)) * (0.35 + vnoise(v_pos * vec3(1.6, 3.0, 1.1) * 1.5 + state.z * 61.0) + 0.45 * vnoise(v_pos * vec3(13.0, 2.0, 20.0))) * 1.15 * pow(max(state.x, 0.0001), 0.7), 0.0, 1.0);
	float wet = state.y; c = mix(c, mix(vec3(0.115, 0.098, 0.080), vec3(0.030, 0.026, 0.022), wet), film); metal *= 1.0 - film; rough = mix(rough, 0.85, film) * (1.0 - 0.6 * wet); coat = max(coat * (1.0 - film), wet * 0.8);
	ALBEDO = c; METALLIC = metal; ROUGHNESS = clamp(rough, 0.04, 1.0); CLEARCOAT = coat; CLEARCOAT_ROUGHNESS = 0.04; SPECULAR = 0.5; AO = COLOR.g * v_arch; AO_LIGHT_AFFECT = 0.1 + 0.6 * (1.0 - v_arch); EMISSION = glow * mix(0.45, 1.0, facing) * lamp_gain;
}
