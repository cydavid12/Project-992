shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back;
void fragment() { float f = 1. - abs(dot(NORMAL, VIEW)); f = f * f; f = f * f; ALBEDO = vec3(.03, .05, .045); ROUGHNESS = .06; SPECULAR = .6; ALPHA = .16 + .55 * f; }
