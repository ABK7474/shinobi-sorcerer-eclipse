shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;

uniform vec4 core_color : source_color = vec4(1.0, 0.96, 0.9, 1.0);
uniform vec4 mid_color : source_color = vec4(0.25, 0.80, 1.0, 1.0);
uniform vec4 edge_color : source_color = vec4(0.08, 0.35, 1.0, 1.0);
uniform float speed : hint_range(0.5, 12.0) = 4.5;
uniform float intensity : hint_range(0.5, 6.0) = 1.45;
uniform float swirl_scale : hint_range(1.0, 12.0) = 5.5;

void vertex() {
	float t = TIME * speed;
	float disp = sin(VERTEX.x * swirl_scale + t) * cos(VERTEX.y * swirl_scale - t * 1.2) * sin(VERTEX.z * swirl_scale + t * 0.8);
	VERTEX += NORMAL * disp * 0.055;
}

void fragment() {
	float ndotv = clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndotv, 2.1);
	float t = TIME * speed;
	float swirl = 0.5 + 0.5 * sin(UV.x * 20.0 + t * 2.5 + sin(UV.y * 14.0 - t));
	vec3 col = mix(core_color.rgb, mid_color.rgb, clamp(1.0 - ndotv * 0.65, 0.0, 1.0));
	col = mix(col, edge_color.rgb, fres * 0.85);
	col *= (0.55 + 0.55 * swirl) * min(intensity, 1.85);
	ALBEDO = col;
	ALPHA = clamp(0.42 + 0.52 * fres + 0.28 * swirl, 0.0, 0.94);
}
