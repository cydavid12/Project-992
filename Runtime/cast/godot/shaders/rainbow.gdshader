shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform float power = 0.1;
vec3 hue(float x) { return clamp(vec3(1.5 - abs(4.0 * x - 3.6), 1.5 - abs(4.0 * x - 2.1), 1.5 - abs(4.0 * x - 0.8)), 0.0, 1.0); }
void fragment() {
	float a = degrees(atan(length(UV - 0.5) * 2.0)); vec2 p = UV - 0.5;                 // the quad's half width is its distance: angle from the point opposite the sun
	float b = smoothstep(40.2, 40.7, a) * (1.0 - smoothstep(42.2, 42.7, a)); float x = (a - 40.4) / 2.1;
	float patchy = 0.55 + 0.45 * sin(atan(p.x, -p.y) * 3.1 + 0.7);
	ALBEDO = (hue(x) * b + vec3(0.10) * (1.0 - smoothstep(30.0, 41.0, a)) * 0.25) * power * patchy; ALPHA = 1.0;
}
