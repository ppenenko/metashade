#version 450
// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
vec3 eval_surface(vec3 base_color, float ior, bool thin_walled, int closure_type)
{
	vec3 result = vec3(0.0);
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
	vec3 c = vec3(0.5);
	vec3 r0 = eval_surface(c, 1.5, false, 0);
	vec3 r1 = eval_surface(c, 1.5, true, 1);
}

