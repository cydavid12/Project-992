// Sun and lamps on leaves. CUSTOM1 (plants.py) tells how much light reaches this point through the plant itself, as open + slope . direction: the crown shades its own inside without more triangles or shadow maps.
void light() {
	float nl = dot(NORMAL, LIGHT), att = ATTENUATION; if (LIGHT_IS_DIRECTIONAL) att = min(att, smoothstep(.15, .75, v_open.w + dot(v_open.xyz, LIGHT)));
	vec3 e = LIGHT_COLOR * att / PI; DIFFUSE_LIGHT += e * max(nl, 0.);
	float through_ = max(-nl, 0.) * .75 + .12 + .8 * pow(max(dot(VIEW, -LIGHT), 0.), 5.); DIFFUSE_LIGHT += e * BACKLIGHT * through_;          // yellow-green light through the blade, strongest against the sun
	if (LIGHT_IS_DIRECTIONAL) DIFFUSE_LIGHT += LIGHT_COLOR / PI * BACKLIGHT * .22 * smoothstep(0., .9, v_open.w + dot(v_open.xyz, LIGHT));          // light that comes down through many leaves: the shadow map calls these places black, a real crown glows dimly there
	vec3 h = normalize(VIEW + LIGHT + vec3(0., 1e-6, 0.)); float a = max(ROUGHNESS * ROUGHNESS, .01), nh = min(max(dot(NORMAL, h), 0.), 1.), q = nh * nh * (a * a - 1.) + 1.; SPECULAR_LIGHT += e * SPECULAR_AMOUNT * a * a / (q * q) * max(nl, 0.) * .02;
}
