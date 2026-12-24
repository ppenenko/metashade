#version 450
float test_int_bitwise(int a, int b, float f)
{
	int x = (a & b) | (a ^ 7);
	x ^= b;
	x &= 255;
	x |= 1;
	x <<= 2;
	x >>= 1;
	int y = ~x;
	int z = int(f) + y;
	return float(z);
}

void main()
{
}

