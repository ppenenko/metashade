#version 450
float accumulate(float src[3], out float dst[3], inout float acc[3])
{
	dst = src;
	float total = 0.0;
	for (int i = 0; i < 3; i += 1)
	{
		acc[i] += src[i];
		total += acc[i];
	}
	return total;
}

void _copy_and_scale_array(float src[3], out float dst[3], inout float acc[3])
{
	for (int i = 0; i < 3; i += 1)
	{
		dst[i] = src[i] * 2.0;
		acc[i] += dst[i];
	}
}

void main()
{
	float a[3] = float[3](1.0, 2.0, 3.0);
	float b[3];
	float c[3] = float[3](0.0, 0.0, 0.0);
	float s = accumulate(a, b, c);
	_copy_and_scale_array(a, b, c);
}

