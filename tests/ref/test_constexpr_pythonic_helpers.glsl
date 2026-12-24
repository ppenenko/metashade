#version 450
float structural_dispatch_use_fast_true(float x)
{
	return x * 2.0;
}

float structural_dispatch_use_fast_false(float x)
{
	return (x * x) + 1.0;
}

float structural_dispatch(float x, bool use_fast)
{
	if (use_fast)
	{
		return x * 2.0;
	}
	else
	{
		return (x * x) + 1.0;
	}
}

void main()
{
	float a = structural_dispatch_use_fast_true(3.0);
	float b = structural_dispatch_use_fast_false(3.0);
	float c = structural_dispatch(3.0, true);
}

