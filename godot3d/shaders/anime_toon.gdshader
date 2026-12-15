shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_toon, specular_toon;

uniform vec4 albedo_color : source_color = vec4(0.8, 0.8, 0.8, 1.0);
uniform vec4 shadow_tint : source_color = vec4(0.28, 0.24, 0.42, 1.0);
uniform vec4 rim_color : source_color = vec4(0.45, 0.88, 1.0, 1.0);
uniform float rim_strength : hint_range(0.0, 2.5) = 0.28;
uniform float rim_power : hint_range(1.0, 8.0) = 3.8;
uniform float hit_flash : hint_range(0.0, 1.0) = 0.0;
uniform vec4 aura_tint : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float aura_strength : hint_range(0.0, 2.0) = 0.0;

void fragment() {
	vec3 base = albedo_color.rgb;
	// İnce keskin anime rim ışığı (karakter renklerini beyazlatmadan vurgular!)
	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float rim = smoothstep(0.62, 0.92, 1.0 - ndotv) * rim_strength;
	ALBEDO = mix(base, vec3(1.0), hit_flash);
	ROUGHNESS = 0.78;
	SPECULAR = 0.18;
	EMISSION = rim_color.rgb * rim + aura_tint.rgb * aura_strength * smoothstep(0.45, 0.95, 1.0 - ndotv) * 0.65 + vec3(1.0) * hit_flash * 0.9;
}

void light() {
	// Keskin 2-bantlı mat Japon anime cel-shading (plastik parlama yok!)
	float ndotl = dot(NORMAL, LIGHT);
	float band = smoothstep(-0.04, 0.06, ndotl) * ATTENUATION;
	vec3 lit = mix(shadow_tint.rgb, vec3(1.0), band);
	DIFFUSE_LIGHT += ALBEDO * lit * LIGHT_COLOR / PI;
}
