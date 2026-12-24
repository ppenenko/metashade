#version 450
// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
vec3 eval_surface_thin_walled_false_closure_type_0(vec3 base_color, float ior)
{
	vec3 result = vec3(0.0);
	result = base_color;
	return result;
}

// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
vec3 eval_surface_thin_walled_true_closure_type_1(vec3 base_color, float ior)
{
	vec3 result = vec3(0.0);
	result = base_color * 0.75;
	return result;
}

// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
vec3 eval_surface_thin_walled_false_closure_type_1(vec3 base_color, float ior)
{
	vec3 result = vec3(0.0);
	float f0 = (ior - 1.0) / (ior + 1.0);
	result = base_color * (1.0 - (f0 * f0));
	return result;
}

// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
vec3 eval_surface_thin_walled_true(vec3 base_color, float ior, int closure_type)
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
			result = base_color * 0.75;
		}
		else
		{
			result = base_color * 0.5;
		}
	}
	return result;
}

// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
vec3 eval_indirect_custom(vec3 base_color, float ior, bool thin_walled)
{
	vec3 result = vec3(0.0);
	result = base_color * 0.5;
	return result;
}

void main()
{
	vec3 c = vec3(0.5);
	float ior = 1.5;
	vec3 r0 = eval_surface_thin_walled_false_closure_type_0(c, ior);
	vec3 r1 = eval_surface_thin_walled_true_closure_type_1(c, ior);
	vec3 r2 = eval_surface_thin_walled_false_closure_type_1(c, ior);
	vec3 r3 = eval_surface_thin_walled_true(c, ior, 1);
	vec3 r4 = eval_indirect_custom(c, ior, false);
}

