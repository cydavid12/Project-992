// The visible source of a light: bulb, tube, lens. Grey unlit glass by day (not a white dot), bright at night.
shader_type spatial;
global uniform float p992_night;
void fragment() { ALBEDO = mix(vec3(0.8), COLOR.rgb, 0.3) * mix(0.4, 1.0, p992_night); ROUGHNESS = 0.2; EMISSION = COLOR.rgb * (2.0 + 160.0 * p992_night) * (UV2.x < 8.0 ? UV2.x : 1.0); }
