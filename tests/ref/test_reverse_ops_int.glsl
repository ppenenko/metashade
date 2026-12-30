#version 450
int test_reverse_ops_int()
{
	int a = 2;
	int r_add = 1 + a;
	int r_sub = 1 - a;
	int r_mul = 2 * a;
	int r_div = 10 / a;
	return ((r_add + r_sub) + r_mul) + r_div;
}

void main()
{
}

