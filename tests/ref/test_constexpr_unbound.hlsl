// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
float3 eval_surface(float3 base_color, float ior, bool thin_walled, int closure_type)
{
	float3 result = 0.0.xxx;
	if (closure_type == 0)
	{
		result = base_color;
	}
	else
	{
		if (closure_type == 1)
		{
			if (thin_walled)
			{
				result = base_color * 0.75;
			}
			else
			{
				float f0 = (ior - 1.0) / (ior + 1.0);
				result = base_color * (1.0 - (f0 * f0));
			}
		}
		else
		{
			result = base_color * 0.5;
		}
	}
	return result;
}

void main()
{
	float3 c = 0.5.xxx;
	float3 r0 = eval_surface(c, 1.5, false, 0);
	float3 r1 = eval_surface(c, 1.5, true, 1);
}

