shader_type spatial;
render_mode unshaded, blend_mul, depth_draw_never, shadows_disabled, fog_disabled, cull_disabled;
// The ground below a crown sees less sky. One flat card per plant multiplies it; INSTANCE_CUSTOM: x = share of the light taken in the middle, y = metres from the camera
varying flat float v_k;
void vertex() { v_k = INSTANCE_CUSTOM.x * (1. - smoothstep(50., 68., INSTANCE_CUSTOM.y)); }
void fragment() { vec2 p = UV * 2. - 1.; float r = clamp(1. - dot(p, p), 0., 1.); ALBEDO = vec3(1. - v_k * r * r * (3. - 2. * r)); }
