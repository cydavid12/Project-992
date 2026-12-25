// Test only: plain houses with a grid of windows, so that the roof line has something to stand on.
shader_type spatial;
global uniform float p992_night;
varying flat vec3 tint;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.99, 78.23))) * 43758.5); }
void vertex() { tint = COLOR.rgb; }
void fragment() {
	vec3 up = (vec4(0, 1, 0, 0) * INV_VIEW_MATRIX).xyz; float top = dot(NORMAL, up);
	vec3 c = tint; ROUGHNESS = .85;
	if (top < .5 && UV.y > .6) {
		vec2 q = vec2(UV.x / 3.4, UV.y / 3.2), f = fract(q); vec2 w = fwidth(q);
		float g = smoothstep(.18, .18 + w.x, f.x) * smoothstep(.82 + w.x, .82, f.x) * smoothstep(.3, .3 + w.y, f.y) * smoothstep(.85 + w.y, .85, f.y);
		c = mix(c, vec3(.03, .045, .055), g); ROUGHNESS = mix(.85, .12, g);
		EMISSION = vec3(1., .75, .45) * g * step(.7, h(floor(q) + tint.rg)) * p992_night * 25.;
	}
	ALBEDO = c;
}
