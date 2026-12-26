shader_type spatial;
render_mode unshaded, blend_mul, depth_draw_never, fog_disabled, shadows_disabled;
// Leaks, rust, peeled paint, foot dirt (wg_grime.py, grime_tex.py). Multiplies the finished surface behind it: sun, shade and lamps are already in there, so nothing is lit twice and one read is enough.
// COLOR.rgb: half of what a bare spot (alpha) shows as a share of the paint; COLOR.a: strength. Gone at 150 m, before the tile changes to flat walls at 170 m.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
global uniform float p992_wetness;
varying flat float k;
void vertex() {
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	k = COLOR.a * (1.0 - smoothstep(75.0, 150.0, length(v.xyz))) * (1.0 - 0.3 * p992_wetness);      // on a wet wall the clean part darkens too
	POSITION = k > 0.004 ? PROJECTION_MATRIX * vec4(v.xyz * 0.9994, 1.0) : vec4(2.0, 2.0, 2.0, 1.0);  // far ones fold up to nothing: no pixel is touched
}
void fragment() {
	vec4 t = texture(a_t, UV);
	ALBEDO = mix(vec3(1.0), t.rgb * 2.0 * mix(vec3(1.0), COLOR.rgb * 2.0, t.a), k);
	ALPHA = 1.0;
}
