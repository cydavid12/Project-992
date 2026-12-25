// Painted metal, wood, plastic, chrome, roofing: COLOR is the colour; roughness and metal per material, UV2.x under 1 overrides roughness.
shader_type spatial;
global uniform float p992_night;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
uniform float rough = 0.5; uniform float metal = 0.0; uniform float dirt = 0.35;
instance uniform vec4 flood = vec4(0.0);
instance uniform vec4 flood_geo = vec4(3.6, 3.2, 5.0, 0.0);
varying vec3 lp; varying vec3 ln;
void vertex() { lp = VERTEX; ln = NORMAL; }
void fragment() {
	float n = texture(noise_t, lp.xy * 0.9 + lp.zz * 0.7).r; float n2 = texture(noise_t, lp.xz * 0.23 + lp.yy * 0.31).g;
	vec3 c = COLOR.rgb * (1.0 - dirt * 0.5 * smoothstep(0.4, 0.75, n2)) * (0.94 + 0.12 * n);
	c = mix(c, c * vec3(0.5, 0.47, 0.4), dirt * smoothstep(0.4, 0.95, ln.y) * 0.7);
	ALBEDO = c; ROUGHNESS = clamp((UV2.x < 1.0 ? UV2.x : rough) + (n - 0.5) * 0.2, 0.04, 1.0); METALLIC = metal;
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 3.0;
}
