#version 450
float nested_mix(float x, bool rt_flag)
{
	float acc = 0.0;
	if (rt_flag)
	{
		acc += x;
	}
	else
	{
		acc -= x;
	}
	if (rt_flag)
	{
		acc += 10.0;
	}
	int dead_tmp = 1;
	if (dead_tmp == 1)
	{
		acc += 1.0;
	}
	return acc;
}

void main()
{
	float v = nested_mix(1.0, true);
}

