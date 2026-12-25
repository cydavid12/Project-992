#include common
render_mode diffuse_burley, cull_back;
// Paint on the plaster, not a decal floating in front of it. UV is the atlas (v = 0 at the top of the picture).
// UV2 is metres along and up the wall, the same frame wall.gdshader uses for its UV, so the relief and the dirt line up.
// CUSTOM0: seed, pavement height, local top of this wall, night. Night below zero means a cutout (tag, shutter, door):
// the hole is the wall behind, and abs(night) is still the wash in cd/m2.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D mural_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float size = 2.4;
uniform float bumpiness = 0.55;
varying vec3 w;
#include wallfn
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin;
	CUSTOM0_v = CUSTOM0;
}
void fragment() {
	vec2 m = UV2;
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 c = vec3(0.0);
	float r = 1.0;
	wall_colour(m, wn, w, CUSTOM0_v.z, CUSTOM0_v.y, COLOR, c, r);
	float px = max(length(fwidth(m)), 1e-4);
	float topd = CUSTOM0_v.z - m.y;
	if (CUSTOM0_v.z > 0.01 && topd > 0.0) wall_wear(topd, m, COLOR.a, px, c, r);
	vec4 paint = texture(mural_t, UV);
	if (CUSTOM0_v.w < 0.0 && paint.a < 0.45) discard;
	float cover = smoothstep(0.02, 0.55, paint.a);
	// plaster grain and the dirt already in c show through the paint; the foot scuff is not painted over
	vec3 grain = clamp(c / max(COLOR.rgb, vec3(0.05)), vec3(0.45), vec3(1.25));
	vec3 alb = mix(c, paint.rgb * grain, cover);
	r = mix(r, 0.72, cover); float sp = 0.5;
	wet_wall(alb, r, sp, wn, m.x, topd > 0.0 && CUSTOM0_v.z > 0.01 ? topd : 3.0, CUSTOM0_v.y != 0.0 ? max(w.y - CUSTOM0_v.y, 0.0) : 9.0, 1.6, 1.0);
	ALBEDO = alb; ROUGHNESS = r; SPECULAR = sp;
	NORMAL = bump(wall_waves(normalize(NORMAL), VERTEX, m, px, COLOR.a), VERTEX, m / size, texture(n_t, m / size).xyz, bumpiness);
	EMISSION = alb * abs(CUSTOM0_v.w) * smoothstep(0.05, 0.6, p992_night);
}
#include bounce
