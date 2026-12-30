#version 450
float test_reverse_ops_float()
{
	float a = 2.0;
	float r_add = 1.0 + a;
	float r_sub = 1.0 - a;
	float r_mul = 2.0 * a;
	float r_div = 1.0 / a;
	float r_int_lhs = 1 + a;
	return (((r_add + r_sub) + r_mul) + r_div) + r_int_lhs;
}

void main()
{
}

