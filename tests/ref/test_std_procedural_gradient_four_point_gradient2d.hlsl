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
float3 four_point_gradient2d(float2 texcoord, float3 top_left, float3 top_right, float3 bottom_left, float3 bottom_right, float u_center, float v_center)
{
	float tx = pow(saturate(texcoord.x), pow(50.0, u_center - 0.5));
	float ty = pow(saturate(texcoord.y), pow(50.0, v_center - 0.5));
	float3 left = lerp(bottom_left, top_left, ty);
	float3 right = lerp(bottom_right, top_right, ty);
	return lerp(left, right, tx);
}

void main()
{
}

