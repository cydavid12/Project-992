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
uniform vec4 pane = vec4(0.0, 0.0, 1.0, 1.0);   // window inside each room cell, as shares: left, bottom, right, top. The whole cell = curtain wall
uniform vec3 wall_color : source_color = vec3(0.86, 0.82, 0.74);
uniform float glass_rough = 0.03;
uniform float waviness = 0.004;    // panes are never flat: bends the reflection of each one a little
void fragment() {
	vec3 T = normalize(TANGENT), B = normalize(BINORMAL), N = normalize(NORMAL), v = -VIEW;
	vec3 vt = vec3(dot(v, T), abs(dot(v, B)) * sign(dot(v, B)), max(dot(v, -N), 1e-3));
	float lit;
	vec3 inside = p992_room(UV, vt, room, seed, lit_share, level, lit);
	vec2 cell = floor(UV / room.xy), f = fract(UV / room.xy) * room.xy;
	vec2 lo = pane.xy * room.xy, hi = pane.zw * room.xy;
	float in_d = min(min(f.x - lo.x, hi.x - f.x), min(f.y - lo.y, hi.y - f.y));   // metres inside the window opening
	float wall = step(in_d, 0.0);
	float fr = step(in_d, frame);
	vec2 bend = (vec2(p992_h(cell + 1.3 + seed), p992_h(cell + 9.1 + seed)) - 0.5) * waviness * 2.0 + vec2(sin(f.y * 2.1 + cell.x), sin(f.x * 1.7 + cell.y)) * waviness * 0.6;
	NORMAL = normalize(N + (T * bend.x + B * bend.y) * (1.0 - fr));
	// The wall weathers from below the sills and under the roof line, so it is never one flat tone.
	float grime = p992_h(floor(UV * vec2(9.0, 0.6)) + seed) * 0.10 * smoothstep(0.5, -1.2, in_d) + 0.07 * sin(UV.x * 0.9 + seed) * sin(UV.y * 0.37 + 1.0);
	float sill = 1.0 - 0.45 * smoothstep(0.22, 0.0, -in_d) * step(f.y, lo.y);
	ALBEDO = mix(mix(vec3(0.02) * glass_tint, frame_color, fr), wall_color * (0.95 - grime) * sill, wall);
	METALLIC = 0.0;
	SPECULAR = mix(0.75, 0.5, fr);  // coated glass reflects about 6 % head on
	ROUGHNESS = mix(mix(glass_rough, 0.55, fr), 0.88, wall);
	EMISSION = inside * glass_tint * (1.0 - fr);
}
