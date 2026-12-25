shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, specular_schlick_ggx;
#include "fleet.gdshaderinc"
uniform sampler2D letters : filter_linear_mipmap_anisotropic, repeat_disable;      // distance to the letter's edge: sharp from any distance
uniform float unit = 1.0;                                                        // cd/m2 of one picture unit
void vertex() { lay_on(VERTEX, NORMAL, COLOR, MODELVIEW_MATRIX); }
void fragment() {
	vec2 uv = UV; if (v_what.r == 1) uv.x += floor(car.x * 7.999) * 0.125;
	float d = texture(letters, uv).r; float w = clamp(fwidth(d) * 0.75, 0.01, 0.5); vec3 c = INK[clamp(v_what.g, 0, 7)];
	ALBEDO = c; ALPHA = smoothstep(0.5 - w, 0.5 + w, d) * (1.0 - 0.35 * car.y); ROUGHNESS = mix(0.36, 0.16, call.w); SPECULAR = 0.5;
	EMISSION = sheet_glow(c, clamp(dot(NORMAL, VIEW), 0.0, 1.0)) * unit * 0.4;
}
