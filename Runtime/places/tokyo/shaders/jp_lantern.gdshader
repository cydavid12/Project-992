#include common
void fragment() { float r = 0.85 + 0.15 * step(0.3, fract(UV.y * 16.0)); ALBEDO = COLOR.rgb * r; ROUGHNESS = 0.8; EMISSION = COLOR.rgb * r * smoothstep(0.02, 0.45, p992_night) * 260.0; }
