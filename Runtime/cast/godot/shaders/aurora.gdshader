shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform float power = 0.0; uniform float seed = 0.0; uniform bool crown = false;
varying float u;
float w(float x) { return sin(x) * 0.5 + sin(x * 2.3 + 1.7) * 0.3 + sin(x * 5.1 + 0.4) * 0.2; }
void vertex() { u = VERTEX.x / 1000.0; float t = TIME * 0.05 + seed; VERTEX.z += 700.0 * w(u * 0.9 + t); VERTEX.y += 220.0 * w(u * 0.6 - t * 1.3); if (crown) VERTEX.x *= mix(1.0, 0.15, 1.0 - UV.y); }
void fragment() {
	float t = TIME * 0.4 + seed; float ray = 0.55 + 0.45 * w(u * 26.0 + t) * w(u * 7.0 - t * 0.6 + 2.0) * 2.0; float h = 1.0 - UV.y;
	float body = smoothstep(0.0, 0.07, h) * pow(max(1.0 - h, 0.0), 1.7) * smoothstep(4.4, 3.0, abs(u)) * (0.45 + 0.55 * w(u * 1.7 + t * 0.4));
	ALBEDO = mix(vec3(0.10, 1.0, 0.42), vec3(0.62, 0.12, 0.75), smoothstep(0.25, 0.85, h)) * max(body * ray, 0.0) * power; ALPHA = 1.0;
}
