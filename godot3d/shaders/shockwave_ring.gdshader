shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;

uniform vec4 ring_color : source_color = vec4(0.45, 0.92, 1.0, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.2;
uniform float intensity : hint_range(0.5, 6.0) = 3.2;

void fragment() {
	float ndotv = clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0);
	float rim = pow(1.0 - ndotv, 2.2);
	float fade = clamp(1.0 - progress, 0.0, 1.0);
	ALBEDO = ring_color.rgb * intensity * (0.4 + 0.9 * rim);
	ALPHA = rim * fade * 0.92;
}
