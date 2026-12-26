shader_type spatial;
// Cardboard box with tape and a label.
varying vec3 p;
varying vec3 c;
varying vec3 q;
float h(vec2 a) { vec3 k = fract(vec3(a.xyx) * 0.1031); k += dot(k, k.yzx + 33.33); return fract((k.x + k.y) * k.z); }
void vertex() { p = VERTEX; q = NORMAL; c = COLOR.rgb; }
void fragment() { vec2 u = abs(q.y) > 0.5 ? p.xz : abs(q.x) > 0.5 ? p.zy : p.xy; float e = max(abs(u.x), abs(u.y)); float tape = step(abs(u.x), 0.055) * step(0.5, abs(q.y)) + step(abs(u.x), 0.055) * step(0.36, u.y) * step(abs(q.y), 0.5); vec3 a = c * (0.9 + 0.12 * h(floor(u * vec2(3.0, 90.0)))) * (1.0 - 0.35 * smoothstep(0.44, 0.5, e)); float label = step(abs(u.x - 0.2), 0.16) * step(abs(u.y + 0.1), 0.11) * step(0.5, abs(q.z)); a = mix(a, vec3(0.42, 0.33, 0.19), tape * 0.6); a = mix(a, vec3(0.6), label); ALBEDO = a; ROUGHNESS = 0.88; }
