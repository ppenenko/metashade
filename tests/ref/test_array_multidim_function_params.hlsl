void add_grid(float3 src[2][3], out float3 dst[2][3], inout float3 acc[2][3])
{
	dst = src;
	for (int i = 0; i < 2; i += 1)
	{
		for (int j = 0; j < 3; j += 1)
		{
			acc[i][j] += src[i][j];
		}
	}
}

void main()
{
	float3 g0[2][3] = {{1.0.xxx, 2.0.xxx, 3.0.xxx}, {4.0.xxx, 5.0.xxx, 6.0.xxx}};
	float3 g1[2][3];
	float3 g2[2][3] = g0;
	add_grid(g0, g1, g2);
}

