#version 450
vec4 array_multidim()
{
	vec4 m[2][3];
	vec4 m2[2][3] = vec4[2][3](vec4[3](vec4(1.0), vec4(2.0), vec4(3.0)), vec4[3](vec4(4.0), vec4(5.0), vec4(6.0)));
	vec4 r0[3] = vec4[3](vec4(1.0), vec4(2.0), vec4(3.0));
	vec4 r1[3] = vec4[3](vec4(4.0), vec4(5.0), vec4(6.0));
	vec4 m3[2][3] = vec4[2][3](r0, r1);
	for (int i = 0; i < 2; i += 1)
	{
		for (int j = 0; j < 3; j += 1)
		{
			m[i][j] = m2[i][j] + m3[i][j];
		}
	}
	m[0][1] += vec4(1.0);
	vec4 row[3] = m2[0];
	m[1] = row;
	float cube[2][2][2] = float[2][2][2](float[2][2](float[2](1.0, 2.0), float[2](3.0, 4.0)), float[2][2](float[2](5.0, 6.0), float[2](7.0, 8.0)));
	cube[1][0][1] += 1.0;
	return (m[0][1] + m[1][2]) + vec4(cube[1][0][1]);
}

void main()
{
}

