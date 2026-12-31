// Bilinear 4-corner color gradient with adjustable midpoint bias.
// 
// Args:
// texcoord: 2D texture coordinates in [0, 1]
// top_left: Color at the top-left corner (0, 1)
// top_right: Color at the top-right corner (1, 1)
// bottom_left: Color at the bottom-left corner (0, 0)
// bottom_right: Color at the bottom-right corner (1, 0)
// u_center: Horizontal midpoint bias in [0, 1] (0.5 is linear)
// v_center: Vertical midpoint bias in [0, 1] (0.5 is linear)
//
vec3 four_point_gradient2d(vec2 texcoord, vec3 top_left, vec3 top_right, vec3 bottom_left, vec3 bottom_right, float u_center, float v_center)
{
	float tx = pow(clamp(texcoord.x, 0.0, 1.0), pow(50.0, u_center - 0.5));
	float ty = pow(clamp(texcoord.y, 0.0, 1.0), pow(50.0, v_center - 0.5));
	vec3 left = mix(bottom_left, top_left, ty);
	vec3 right = mix(bottom_right, top_right, ty);
	return mix(left, right, tx);
}

void mx_four_point_gradient2d_color3(vec2 texcoord, vec3 top_left, vec3 top_right, vec3 bottom_left, vec3 bottom_right, float u_center, float v_center, out vec3 out_)
{
	out_ = four_point_gradient2d(texcoord, top_left, top_right, bottom_left, bottom_right, u_center, v_center);
}

