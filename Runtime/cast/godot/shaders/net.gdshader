shader_type spatial;
// A net: threads near by, an even veil as soon as a mesh would be smaller than two pixels.
render_mode cull_disabled, depth_draw_never, shadows_disabled;
uniform float mesh = 0.10;
uniform vec2 span = vec2(8.0, 1.0);
uniform vec3 tone = vec3(0.03);
void fragment() {
	vec2 q = UV * span / mesh; vec2 w = fwidth(q); vec2 d = abs(fract(q) - 0.5); vec2 l = smoothstep(0.5 - 0.035 - w, vec2(0.5 - 0.015), d); float thread = max(l.x, l.y);
	ALPHA = mix(thread, 0.17, smoothstep(0.25, 0.6, max(w.x, w.y))) * 0.9; ALBEDO = tone; ROUGHNESS = 0.8;
}
