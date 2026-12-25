shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform vec4 tint = vec4(1.0);
uniform float power = 1.0;
varying float along;
void vertex() { along = 0.5 - VERTEX.y / 1.0 * 0.0 + UV.y * 0.0; }
void fragment() {
	float edge = abs(dot(normalize(NORMAL), normalize(VIEW))); float a = pow(edge, 2.2);
	ALBEDO = tint.rgb * power; ALPHA = a * mix(0.10, 1.0, UV.y) * tint.a;       // brightest at the lamp, UV.y = 1 there
}
