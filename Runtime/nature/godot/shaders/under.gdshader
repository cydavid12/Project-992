shader_type spatial;
render_mode unshaded, blend_mul, depth_draw_never, shadows_disabled, fog_disabled, cull_disabled;
// The ground below a crown sees less sky. One flat card per plant multiplies it. share = part of the light taken in the middle
uniform float share = .36; varying flat float v_k;
void vertex() { v_k = share * (1. - smoothstep(50., 68., distance(MODEL_MATRIX[3].xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz))); }
void fragment() { vec2 p = UV * 2. - 1.; float r = clamp(1. - dot(p, p), 0., 1.); ALBEDO = vec3(1. - v_k * r * r * (3. - 2. * r)); }
