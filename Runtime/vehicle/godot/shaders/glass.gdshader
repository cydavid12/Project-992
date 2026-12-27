shader_type spatial;
// Thin glass and lamp covers: what is behind is dimmed by the tint, the reflection lies on top at full strength. Tint per material number.
render_mode blend_premul_alpha, depth_draw_never, cull_back, specular_schlick_ggx;
#include "surface.gdshaderinc"
uniform int tail_id = -1; uniform float tail_glow = 0.0;      // the rear lens scatters some light of the bar inside it
uniform vec4 tints[96];                // rgb what passes straight through, a roughness
void vertex() { v_pos = VERTEX; v_nrm = NORMAL; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 95); }
void fragment() {
	vec4 t = tints[v_id]; float px = max(length(dFdx(v_pos)), length(dFdy(v_pos))); vec3 n = normalize(v_nrm);
	Skin s; s.color = vec3(0.0); s.rough = 0.0; s.metal = 0.0; s.ao = 1.0; s.coat = 0.0; s.coat_rough = 0.0; s.lean = vec3(0.0); s.coat_lean = vec3(0.0); s.dry = 1.0; s.bead = 0.0; s.bead_lean = vec3(0.0); s.fuzz = 0.0;
	weather(s, vec4(0.0, 0.0, 0.05, COLOR.a), v_pos, n, px);
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0); vec3 pass_ = pow(t.rgb, vec3(1.0 / max(facing, 0.55)));
	float steep = smoothstep(0.35, 0.65, normalize(body_up * n).y); float cover = (1.0 - s.dry) * mix(1.0 - step(0.02, car_snow), 1.0, steep);      // snow slides off side windows
	 vec3 wave = (vec3(vnoise(v_pos * 9.0), vnoise(v_pos * 9.0 + 4.0), vnoise(v_pos * 9.0 + 8.0)) - 0.5) * 0.006;
	NORMAL = normalize(NORMAL + mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX) * (s.coat_lean + wave));
	float through = dot(pass_, vec3(0.2126, 0.7152, 0.0722)) * (1.0 - 0.04 - 0.96 * pow(1.0 - facing, 5.0));
	// Coloured covers (reflectors) glow in their colour in daylight: the prisms behind them throw it back.
	float top = max(t.r, max(t.g, t.b)); vec3 own = t.rgb / max(top, 1e-3) * smoothstep(0.35, 0.8, 1.0 - min(t.r, min(t.g, t.b)) / max(top, 1e-3)) * (v_id == tail_id ? 0.022 : 0.06);
	ALBEDO = mix(own, s.color, cover); ROUGHNESS = mix(max(t.a, 0.02), 0.8, cover); METALLIC = 0.0; SPECULAR = 0.5;
	EMISSION = vec3(0.0); if (v_id == tail_id) { float x2 = v_pos.x * v_pos.x, v = abs(v_pos.y - 0.781 + 0.012 * x2 + 0.060 * x2 * x2); EMISSION = vec3(1.0, 0.006, 0.012) * tail_glow * (20.0 * exp(-v / 0.005) + 0.9 * exp(-v / 0.03)) * (1.0 - cover); }
	ALPHA = clamp(1.0 - through * (1.0 - cover), 0.0, 1.0); PREMUL_ALPHA_FACTOR = 1.0;
}
