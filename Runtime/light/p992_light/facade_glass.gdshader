shader_type spatial;
#include "windows.gdshaderinc"
// Glass wall or window pane with rooms behind. The mesh needs UV in metres (u along the wall, v up). Reflections come from probes and screen space.
uniform vec3 room = vec3(3.6, 3.1, 5.0);
uniform float lit_share : hint_range(0.0, 1.0) = 0.35;
uniform float seed = 0.0;
uniform vec3 glass_tint : source_color = vec3(0.55, 0.62, 0.62);
uniform float level = 0.0;         // P992Light.lamp_level
uniform float frame = 0.05;        // metres
uniform vec3 frame_color : source_color = vec3(0.16);
uniform float waviness = 0.004;    // panes are never flat: bends the reflection of each one a little
void fragment() {
	vec3 T = normalize(TANGENT), B = normalize(BINORMAL), N = normalize(NORMAL), v = -VIEW;
	vec3 vt = vec3(dot(v, T), abs(dot(v, B)) * sign(dot(v, B)), max(dot(v, -N), 1e-3));
	float lit;
	vec3 inside = p992_room(UV, vt, room, seed, lit_share, level, lit);
	vec2 cell = floor(UV / room.xy), f = fract(UV / room.xy) * room.xy;
	float fr = step(min(min(f.x, room.x - f.x), min(f.y, room.y - f.y)), frame);
	vec2 bend = (vec2(p992_h(cell + 1.3 + seed), p992_h(cell + 9.1 + seed)) - 0.5) * waviness * 2.0 + vec2(sin(f.y * 2.1 + cell.x), sin(f.x * 1.7 + cell.y)) * waviness * 0.6;
	NORMAL = normalize(N + (T * bend.x + B * bend.y) * (1.0 - fr));
	ALBEDO = mix(vec3(0.02) * glass_tint, frame_color, fr);
	METALLIC = 0.0;
	SPECULAR = mix(0.75, 0.5, fr);  // coated glass reflects about 6 % head on
	ROUGHNESS = mix(0.03, 0.55, fr);
	EMISSION = inside * glass_tint * (1.0 - fr);
}
