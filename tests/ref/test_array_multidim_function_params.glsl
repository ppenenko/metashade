#version 450
void add_grid(vec3 src[2][3], out vec3 dst[2][3], inout vec3 acc[2][3])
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
	vec3 g0[2][3] = vec3[2][3](vec3[3](vec3(1.0), vec3(2.0), vec3(3.0)), vec3[3](vec3(4.0), vec3(5.0), vec3(6.0)));
	vec3 g1[2][3];
	vec3 g2[2][3] = g0;
	add_grid(g0, g1, g2);
}

