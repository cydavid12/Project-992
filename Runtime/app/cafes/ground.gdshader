// What a terrace does to the pavement below it, in one sheet per thing: the dark where it meets the ground, and after dark the warm pool of its light.
// UV = -1..1; INSTANCE_CUSTOM: x = depth of the shade, y = 0 round, 1 square, z = light 0..1. No texture.
shader_type spatial;
render_mode blend_premul_alpha, depth_draw_never, cull_back, shadows_disabled, ambient_light_disabled, specular_disabled;
global uniform float p992_night;
varying flat vec3 k;
void vertex() { k = INSTANCE_CUSTOM.xyz; }
void fragment() {
	vec2 q = UV * 2.0 - 1.0; float r = length(q); float a = k.y > 0.5 ? smoothstep(1.0, 0.55, abs(q.x)) * smoothstep(1.0, 0.45, abs(q.y)) : smoothstep(1.0, 0.1, r);
	ALBEDO = vec3(0.0); ROUGHNESS = 1.0; SPECULAR = 0.0; ALPHA = k.x * a; EMISSION = vec3(1.0, 0.7, 0.42) * k.z * p992_night * 1.5 * pow(max(1.0 - r, 0.0), 1.4);
}
