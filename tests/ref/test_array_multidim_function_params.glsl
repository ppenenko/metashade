#version 450
void add_grid(vec4 src[2][3], out vec4 dst[2][3], inout vec4 acc[2][3])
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
	vec4 g0[2][3] = vec4[2][3](vec4[3](vec4(1.0), vec4(2.0), vec4(3.0)), vec4[3](vec4(4.0), vec4(5.0), vec4(6.0)));
	vec4 g1[2][3];
	vec4 g2[2][3] = g0;
	add_grid(g0, g1, g2);
}

