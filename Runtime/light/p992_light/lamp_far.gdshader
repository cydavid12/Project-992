shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled, ambient_light_disabled, specular_disabled;   // not unshaded: Godot drops EMISSION there
// Light pool on the ground (head = false) or the glowing glass of a lamp (head = true). EMISSION is in nits when physical units are on.
uniform bool head = false;
uniform vec3 color = vec3(1.0);
uniform float nits = 10.0;
uniform float level = 1.0;
uniform float near_m = 100.0;
uniform float near_full_m = 150.0;
uniform float far_m = 1400.0;
varying float dist;
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	dist = distance(w, CAMERA_POSITION_WORLD);
	if (head) VERTEX *= clamp(dist / 220.0, 1.0, 5.0);   // never smaller than about a pixel; the brightness falls to match
}
void fragment() {
	float fade = smoothstep(near_m, near_full_m, dist) * (1.0 - smoothstep(far_m * 0.8, far_m, dist));
	vec2 q = UV * 2.0 - 1.0;
	float shape;
	if (head) { float g = clamp(dist / 220.0, 1.0, 5.0); shape = 1.0 / (g * g); }
	else { float r2 = dot(q * vec2(2.5, 2.1), q * vec2(2.5, 2.1)); shape = pow(1.0 / (1.0 + r2), 2.0) * (1.0 - smoothstep(0.7, 1.0, length(q))); }
	ALBEDO = vec3(0.0);
	SPECULAR = 0.0;
	EMISSION = color * nits * level * fade * shape;
	ALPHA = 1.0;
}
