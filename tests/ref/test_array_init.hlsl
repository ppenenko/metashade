float array_init()
{
	float a[3] = {1.0, 2.0, 3.0};
	float3 v[2] = {1.0.xxx, 2.0.xxx};
	float b[3] = a;
	float d[3] = b;
	float c[3];
	c = d;
	c[0] += 1.0;
	c[1] -= 0.5;
	c[2] *= 2.0;
	c[0] /= 2.0;
	return ((c[0] + c[1]) + c[2]) + v[0].x;
}

void main()
{
}

