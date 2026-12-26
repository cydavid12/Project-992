shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform vec4 tint = vec4(1.0);
uniform float power = 1.0;
varying float along;
void vertex() { along = 0.5 - VERTEX.y / 1.0 * 0.0 + UV.y * 0.0; }
void fragment() {
	float edge = abs(dot(normalize(NORMAL), normalize(VIEW))); float a = pow(edge, 3.5);
	ALBEDO = tint.rgb * power; ALPHA = a * (0.04 + 0.96 * pow(max(UV.y, 0.0), 3.0)) * tint.a;       // brightest at the lamp, UV.y = 1 there
}
