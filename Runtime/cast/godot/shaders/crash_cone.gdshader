shader_type spatial;
// Traffic cone 0.71 m high: orange with two white collars.
varying float y;
void vertex() { y = VERTEX.y; }
void fragment() { float w = step(0.38, y) * step(y, 0.53) + step(0.58, y) * step(y, 0.68); ALBEDO = mix(vec3(0.62, 0.085, 0.008), vec3(0.62), w) * (0.75 + 0.25 * smoothstep(0.0, 0.3, y)); ROUGHNESS = mix(0.55, 0.35, w); }
