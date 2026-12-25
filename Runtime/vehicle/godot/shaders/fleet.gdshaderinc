// Stripes, letters and warning lamps of the service vehicles (fleet.gd). COLOR: r what it is, g colour, b second colour or lamp group.
instance uniform vec4 call = vec4(0.0);                          // mode (0 off, 1 amber, 2 on a call, 3 at the scene), seconds, night, wet
instance uniform vec4 car = vec4(0.5, 0.05, 0.0, 0.0);           // the car's own number 0..1, dirt, head lamps that shine on it 0..1
varying flat ivec3 v_what;
varying float v_far;
const vec3 INK[8] = { vec3(0.008), vec3(0.66), vec3(0.42, 0.012, 0.012), vec3(0.012, 0.045, 0.24), vec3(0.50, 0.30, 0.055), vec3(0.72, 0.15, 0.008), vec3(0.55, 0.72, 0.03), vec3(0.01, 0.12, 0.045) };
// Farther away the coarse body stands up to 3 cm off the fine one: what lies on it is lifted with the distance.
void lay_on(inout vec3 p, vec3 n, vec4 c, mat4 mv) { v_what = ivec3(c.rgb * 255.0 + 0.5); v_far = length((mv * vec4(p, 1.0)).xyz); p += n * clamp(v_far * 0.0004, 0.0, 0.05); }
// Reflecting sheet throws a head lamp's light back to where it came from; ours stand just before the camera. 0.7 to 1.0 lx of a dipped beam high above the road, 250 cd/lx/m2 for white.
vec3 sheet_glow(vec3 c, float facing) { return c * car.z * smoothstep(0.1, 0.7, facing) * 5200.0 / max(v_far * v_far, 60.0); }
