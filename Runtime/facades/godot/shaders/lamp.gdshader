// The visible source of a light: bulb, tube, lens. Pale glass by day, bright at night.
shader_type spatial;
global uniform float p992_night;
void fragment() { ALBEDO = mix(vec3(0.8), COLOR.rgb, 0.3); ROUGHNESS = 0.2; EMISSION = COLOR.rgb * (2.0 + 160.0 * p992_night) * (UV2.x < 8.0 ? UV2.x : 1.0); }
