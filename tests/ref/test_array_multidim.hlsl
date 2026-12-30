float3 array_multidim()
{
	float3 m[2][3];
	float3 m2[2][3] = {{1.0.xxx, 2.0.xxx, 3.0.xxx}, {4.0.xxx, 5.0.xxx, 6.0.xxx}};
	float3 r0[3] = {1.0.xxx, 2.0.xxx, 3.0.xxx};
	float3 r1[3] = {4.0.xxx, 5.0.xxx, 6.0.xxx};
	float3 m3[2][3] = {r0, r1};
	for (int i = 0; i < 2; i += 1)
	{
		for (int j = 0; j < 3; j += 1)
		{
			m[i][j] = m2[i][j] + m3[i][j];
		}
	}
	m[0][1] += 1.0.xxx;
	float3 row[3] = m2[0];
	m[1] = row;
	float cube[2][2][2] = {{{1.0, 2.0}, {3.0, 4.0}}, {{5.0, 6.0}, {7.0, 8.0}}};
	cube[1][0][1] += 1.0;
	return (m[0][1] + m[1][2]) + cube[1][0][1].xxx;
}

void main()
{
}

