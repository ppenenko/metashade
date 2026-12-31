// 2D procedural checkerboard pattern alternating between two colors.
// 
// Args:
// texcoord: 2D texture coordinates
// scale: Size of each checker square in texcoord units
// color1: Color of even checker squares
// color2: Color of odd checker squares
//
float3 checker2d(float2 texcoord, float scale, float3 color1, float3 color2)
{
	float cell_sum = floor(texcoord.x / scale) + floor(texcoord.y / scale);
	float parity = cell_sum - (floor(cell_sum * 0.5) * 2.0);
	if (parity < 0.5)
	{
		return color1;
	}
	return color2;
}

void main()
{
}

