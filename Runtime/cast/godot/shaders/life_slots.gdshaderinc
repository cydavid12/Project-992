// Small life of Miami: one mesh holds every creature and craft, each vertex knows its slot (UV2.x), and a slot is five vec4 that the script sends once a frame:
// the three rows of its transform, (a, b, c, d) for its moving parts, (tint, lights, clock, spare). An empty slot has scale 0 and draws nothing.
// The list is sent twice, this frame's and the last one's. Godot runs the vertex function a second time with the LAST frame's MODEL_MATRIX to find out how far a point moved;
// the node jumps by 1000 m every other frame (the shader takes that jump out again), so the second run knows which list is the old one: true motion blur for each wing.
const int SLOTS = 84;
uniform vec4 slots[840];

vec2 life_turn(vec2 v, float a) { float c = cos(a), s = sin(a); return vec2(v.x * c - v.y * s, v.x * s + v.y * c); }

// p, n: model space of the slot. part = CUSTOM0 (kind, a, b, c), hinge = CUSTOM1.xyz
void life_move(inout vec3 p, inout vec3 n, vec4 part, vec3 hinge, vec4 d) {
	int k = int(part.x + 0.5);
	if (k == 1) {                                  // wing: d = (shoulder angle, wrist angle, folded, swept hand). part = metres from the shoulder, share of the hand, metres to the wrist
		float side = p.x < 0.0 ? -1.0 : 1.0; vec3 q = p; q.x *= side; vec3 m = n; m.x *= side;
		q.z += part.z * max(part.y - part.w, 0.0) * d.w;
		float a = d.y * part.z; vec2 e = vec2(hinge.x + part.w, hinge.y); q.xy = e + life_turn(q.xy - e, a); m.xy = life_turn(m.xy, a);
		q.xy = hinge.xy + life_turn(q.xy - hinge.xy, d.x); m.xy = life_turn(m.xy, d.x);
		float f = d.z; vec3 shut = vec3(hinge.x * 1.15 + 0.012 - part.y * 0.03, hinge.y + (p.z - hinge.z) * -0.35 - 0.02 - part.y * 0.05, hinge.z + part.y * 0.62 + (p.z - hinge.z) * 0.35);
		q = mix(q, shut, f); m = normalize(mix(m, vec3(0.9, 0.42, 0.0), f)); q.x *= side; m.x *= side; p = q; n = m;
	} else if (k == 2) { p.xy = hinge.xy + life_turn(p.xy - hinge.xy, d.x); n.xy = life_turn(n.xy, d.x); }      // propeller
	else if (k == 3) { p.xz = hinge.xz + life_turn(p.xz - hinge.xz, d.x); n.xz = life_turn(n.xz, d.x); }        // rotor
	else if (k == 5) { float w = sin(part.y - d.y) + 0.4 * sin(part.y * 2.3 - d.y * 1.7); p += hinge * w * part.z; n = normalize(n + vec3(0.0, 0.0, 0.35) * cos(part.y - d.y) * part.w); } // cloth: hinge is the way it swings
	else if (k == 6) { p.y += part.y * d.x + part.z * d.y; n.z -= (part.y * d.x) * 0.6; n = normalize(n); }      // back of a dolphin: tail share, head share
}

mat3x4 life_rows(int s, bool old) { int i = (old ? 420 : 0) + s * 5; return mat3x4(slots[i], slots[i + 1], slots[i + 2]); }
vec4 life_data(int s, bool old, int j) { return slots[(old ? 420 : 0) + s * 5 + j]; }
