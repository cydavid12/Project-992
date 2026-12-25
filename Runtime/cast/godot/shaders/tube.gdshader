shader_type spatial;
render_mode shadows_disabled;
uniform vec3 tone = vec3(1.0, 0.1, 0.4);
uniform float power = 0.0;      // in picture values, like every lamp here; a StandardMaterial would multiply it by 1000 nits and overflow the glow
void fragment() { ALBEDO = vec3(0.08); ROUGHNESS = 0.3; EMISSION = mix(tone, vec3(1.0), 0.18) * clamp(power, 0.0, 12.0); }
