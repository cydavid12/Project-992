shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back;
void fragment() { float f = pow(max(1. - abs(dot(NORMAL, VIEW)), 0.), 4.); ALBEDO = vec3(.03, .05, .045); ROUGHNESS = .06; SPECULAR = .6; ALPHA = .16 + .55 * f; }
