#version 450
float madd(float a, float b, float c)
{
	return (a * b) + c;
}

void scale_out(float x, out float out_val)
{
	out_val = x * 2.0;
}

void main()
{
	float a = 1.0;
	float b = 2.0;
	float c = 3.0;
	float r0 = madd(a, b, c);
	float r1 = madd(a, b, c);
	float r2 = madd(a, b, c);
	float r3 = madd(a, b, 1.0);
	float r4 = madd(2.0, 3.0, 1.0);
	float out_v = 0.0;
	scale_out(r0, out_v);
}

