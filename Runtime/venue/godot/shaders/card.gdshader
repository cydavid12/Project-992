shader_type spatial;
render_mode ambient_light_disabled, blend_mix, cull_disabled, shadows_disabled, fog_disabled;
// Glare in the far mouth of a tunnel while the world behind it is still loading.
uniform vec3 nits = vec3(1000.0);
uniform float level = 1.0;
void fragment() { ALBEDO = vec3(0.0); SPECULAR = 0.0; ROUGHNESS = 1.0; EMISSION = nits * mix(0.35, 1.1, UV.y < 0.5 ? 1.0 : 0.55); ALPHA = level; }
