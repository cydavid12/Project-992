shader_type spatial;
// Soft shade baked into a quad on the ground. INSTANCE_CUSTOM: x = wide gate (0 where a real shadow already falls, 1 where it does not), y = 0 blob / 1 car, zw = body size as a fraction of the quad.
// Wide fades out as the gate closes, so it never draws a second edge around a shadow map. The tight core stays, to fill the gap bias leaves at the tyres.
// ALPHA is left alone: blend_mul keeps the picture's alpha, which FSR reads (API.md).
render_mode unshaded, blend_mul, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
varying flat vec4 custom;
void vertex() { custom = INSTANCE_CUSTOM; }
void fragment() {
	vec2 p = UV - vec2(0.5);
	float hx = max(custom.z, 0.08) * 0.5;
	float hz = max(custom.w, 0.08) * 0.5;
	vec2 u = abs(p);
	vec2 h = vec2(hx, hz);
	float wide_d = length(max(u - h * 0.90, vec2(0.0)) / max(h, vec2(0.04)));
	float wide = 1.0 - smoothstep(0.02, 0.62, wide_d);
	float under = 1.0 - smoothstep(0.0, 0.28, length(max(u - h * 0.42, vec2(0.0)) / max(h, vec2(0.04))));
	vec2 tyre_at = h * vec2(0.70, 0.78);
	float tyre = exp(-dot(u - tyre_at, u - tyre_at) / max(hx * hz, 0.0012));
	float open_k = max(wide * 0.58, tyre * 0.72);
	float shut_k = max(under * 0.20, tyre * 0.40);
	float k = mix(shut_k, open_k, clamp(custom.x, 0.0, 1.0));
	if (custom.y < 0.5) {
		float r = clamp(1.0 - dot(p, p) * 4.0, 0.0, 1.0);
		k = mix(smoothstep(0.62, 0.96, r) * 0.30, r * r * 0.50, clamp(custom.x, 0.0, 1.0));
	}
	k *= smoothstep(0.50, 0.33, max(abs(p.x), abs(p.y)));
	ALBEDO = vec3(1.0 - clamp(k, 0.0, 0.72));
}
