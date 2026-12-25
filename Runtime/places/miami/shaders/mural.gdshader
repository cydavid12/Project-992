#include common
render_mode diffuse_burley;
// A painted wall: the wall itself, not a layer in front of it. UV is the atlas (v = 0 at the top of the picture), UV2 metres along and up the wall, the frame wall.gdshader uses for its UV.
// CUSTOM0: seed*97, pavement height, top of this wall, light. Light 0 and up: painted wall, cd/m2 of the lamps at its head at night. Below zero: cut out along the picture's alpha (tag, bill, door).
// 100 and up: painted steel slats of a roller door.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D mural_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float size = 2.4;
uniform float bumpiness = 0.55;
varying vec3 w;
#include wallfn
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; CUSTOM0_v = CUSTOM0; wall_span = 0.0; }
void fragment() {
	vec2 m = UV2;
	vec4 paint = texture(mural_t, UV);
	float kind = CUSTOM0_v.w;
	bool ribs = kind > 99.0;
	if (kind < 0.0 && paint.a < 0.45) discard;
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float px = max(length(fwidth(m)), 1e-4), r = 1.0;
	vec3 c = vec3(0.0);
	wall_colour(m, wn, w, CUSTOM0_v.z, CUSTOM0_v.y, vec4(vec3(0.5), COLOR.a), vec3(1e4), c, r);     // dirt, streaks and grain of a mid-grey wall; the paint takes them over
	vec3 grime = clamp(c / 0.5, vec3(0.35), vec3(1.2));
	float cover = kind < 0.0 ? 1.0 : smoothstep(0.02, 0.55, paint.a);
	// sun-bleached toward the top, rollered over in places, crazed where the plaster moves
	float old = texture(noise_t, m / 11.0 + CUSTOM0_v.x * 0.07).r, top = clamp(m.y / max(CUSTOM0_v.z, 0.5), 0.0, 1.0);
	float fade = COLOR.a * (0.04 + 0.13 * top) * (0.5 + old);
	vec3 pic = mix(paint.rgb, vec3(dot(paint.rgb, vec3(0.3, 0.55, 0.15))) * 0.8 + 0.10, fade);
	vec3 alb = mix(COLOR.rgb, pic, cover) * mix(vec3(1.0), grime, 0.85);
	float topd = CUSTOM0_v.z - m.y;
	if (topd > 0.0 && !ribs) wall_wear(min(topd, m.y + 0.02), m, COLOR.a * 0.8, px, alb, r);
	ALBEDO = clamp(alb, vec3(0.0), vec3(0.88));
	ROUGHNESS = mix(mix(r, 0.66 + 0.2 * old, cover * 0.8), 0.35, p992_wetness * 0.6);
	vec3 nn = bump(normalize(NORMAL), VERTEX, m / size, texture(n_t, m / size).xyz, ribs ? 0.1 : bumpiness);
	if (ribs) {
		float x = m.y / 0.075, f = clamp(fwidth(x) * 1.5, 0.0, 1.0);
		vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
		nn = normalize(nn + up * cos(x * TAU) * 0.55 * (1.0 - f));
		ALBEDO *= mix(0.80 + 0.20 * smoothstep(-0.9, 0.1, sin(x * TAU)), 0.92, f);
		ROUGHNESS *= 0.8;
	}
	NORMAL = nn;
	// lamps every 4.6 m under the coping throw overlapping fans down the picture; the rest of it stays as dark as the street
	float lamp = kind >= 0.0 && !ribs ? kind : 0.0;
	if (lamp > 0.0) {
		float x = (fract(m.x / 4.6 + 0.5) - 0.5) * 4.6, y = max(min(CUSTOM0_v.z - 0.3, 5.0) - m.y, 0.0), s = 0.45 + 0.62 * y;
		lamp *= exp(-x * x / (s * s)) * 1.5 / (0.6 + y * 0.8) * step(m.y, 5.0);
	}
	EMISSION = ALBEDO * vec3(1.0, 0.84, 0.62) * lamp * smoothstep(0.05, 0.6, p992_night);
}
#include bounce
