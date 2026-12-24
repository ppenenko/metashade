#version 450
int nested_while(int rows, int cols)
{
	int r = 0;
	int total = 0;
	while (r < rows)
	{
		int c = 0;
		while (c < cols)
		{
			total += (r * cols) + c;
			c += 1;
		}
		r += 1;
	}
	return total;
}

void main()
{
}

