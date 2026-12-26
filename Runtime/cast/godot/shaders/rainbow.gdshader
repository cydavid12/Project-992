shader_type spatial;
// Both bows by the angle from the point opposite the sun, out of a table computed from drops of water (sky_plan.gd, bow_table). Drawn on a ring, so that the empty sky inside costs nothing.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform sampler2D bows : filter_linear, repeat_disable;
uniform vec3 light = vec3(0.0);     // picture value of the brightest colour
uniform vec3 opposite = vec3(0.0, -0.3, -1.0);
uniform vec2 curtain = vec2(0.0, 1.0);   // where the rain hangs: phase, and how much of the bow it fills
varying vec3 d;
void vertex() { d = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz - CAMERA_POSITION_WORLD; }
void fragment() {
	vec3 e = normalize(d); float a = degrees(acos(clamp(dot(e, opposite), -1.0, 1.0))), az = atan(e.x, -e.z);
	float rain = 0.5 + 0.28 * sin(az * 3.1 + curtain.x) + 0.22 * sin(az * 7.3 - curtain.x * 1.9 + e.y * 5.0); rain = mix(smoothstep(0.35, 0.8, rain), 1.0, curtain.y);
	ALBEDO = texture(bows, vec2(a / 60.0, 0.5)).rgb * light * rain * smoothstep(30.0, 37.0, a) * smoothstep(57.0, 53.5, a) * smoothstep(-0.002, 0.03, e.y) * 64.0; ALPHA = 1.0 / 64.0;
}
