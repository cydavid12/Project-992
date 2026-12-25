#include common
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
void fragment() { vec3 c = texture(a_t, UV).rgb; ALBEDO = c * 0.8; ROUGHNESS = 0.4; EMISSION = c * vec3(1.0, 0.80, 0.58) * smoothstep(0.05, 0.6, p992_night) * 220.0; }
