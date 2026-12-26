shader_type spatial;
// The channel of a lightning stroke. VERTEX: where, NORMAL: along the channel, UV.x: side, UV.y: thickness (1 trunk .. 0), UV2.x: 1 on branches (they light only with the first stroke), UV2.y: 0 in the cloud .. 1 below it.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform vec3 light = vec3(0.0);
uniform float branches = 1.0;
varying float side; varying float power;
void vertex() {
	vec4 p = PROJECTION_MATRIX * (VIEW_MATRIX * (MODEL_MATRIX * vec4(VERTEX, 1.0))), q = PROJECTION_MATRIX * (VIEW_MATRIX * (MODEL_MATRIX * vec4(VERTEX + NORMAL * 4.0, 1.0)));
	vec2 px = VIEWPORT_SIZE * 0.5, a = (q.xy / q.w - p.xy / p.w) * px; a = length(a) > 1e-4 ? normalize(a) : vec2(0.0, 1.0); side = UV.x * 2.0 - 1.0;
	float real = mix(0.35, 1.3, UV.y) * PROJECTION_MATRIX[0][0] / p.w * px.x, w = max(real, 0.75 + 0.35 * UV.y);
	p.xy += vec2(-a.y, a.x) * side * w / px * p.w; POSITION = p;
	power = mix(1.0, branches * (0.05 + 0.5 * UV.y), UV2.x) * UV2.y;
}
void fragment() { float e = 1.0 - side * side; ALBEDO = light * power * 8.0; ALPHA = e * e * 0.125; }
