shader_type spatial;
// The soft dark spot under somebody who stands in the light of many lamps. INSTANCE_CUSTOM.x: strength.
render_mode unshaded, blend_mul, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
varying flat float strength;
void vertex() { strength = INSTANCE_CUSTOM.x; }
void fragment() { float r = clamp(1.0 - dot(UV - 0.5, UV - 0.5) * 4.0, 0.0, 1.0); ALBEDO = vec3(1.0 - 0.55 * strength * r * r); }
