#version 450
// Dual-mode function exercising In(Float, constexpr=True) folding and ~invert.
//
float scale_and_bias(float x, float scale, bool invert)
{
	float gain = (scale * 2.0) + 0.5;
	float res = gain * x;
	if (!invert)
	{
		return res;
	}
	else
	{
		return -res;
	}
}

// Dual-mode function exercising In(Float, constexpr=True) folding and ~invert.
//
float scale_and_bias_scale_1p5_invert_true(float x)
{
	float gain = 3.5;
	float res = gain * x;
	return -res;
}

float direct_bound(float x)
{
	return x * 2.0;
}

float direct_unbound(float x, bool flag)
{
	if (flag)
	{
		return x * 2.0;
	}
	else
	{
		return x;
	}
}

void main()
{
	float a = scale_and_bias(2.0, 1.0, false);
	float b = scale_and_bias_scale_1p5_invert_true(2.0);
	float c = direct_bound(3.0);
	float d = direct_unbound(3.0, false);
}

