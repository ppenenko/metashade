#version 450
float sum_1d()
{
	float arr[3];
	arr[0] = 1.0;
	arr[1] = 2.0;
	arr[2] = 3.0;
	float total = 0.0;
	for (int i = 0; i < 3; i += 1)
	{
		arr[i] += 1.0;
		total += arr[i];
	}
	return total;
}

void main()
{
}

