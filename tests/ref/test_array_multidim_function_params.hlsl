void add_grid(float4 src[2][3], out float4 dst[2][3], inout float4 acc[2][3])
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
	float4 g0[2][3] = {{1.0.xxxx, 2.0.xxxx, 3.0.xxxx}, {4.0.xxxx, 5.0.xxxx, 6.0.xxxx}};
	float4 g1[2][3];
	float4 g2[2][3] = g0;
	add_grid(g0, g1, g2);
}

