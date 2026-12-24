// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
float3 eval_surface_thin_walled_false_closure_type_0(float3 base_color, float ior)
{
	float3 result = 0.0.xxx;
	result = base_color;
	return result;
}

// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
float3 eval_surface_thin_walled_true_closure_type_1(float3 base_color, float ior)
{
	float3 result = 0.0.xxx;
	result = base_color * 0.75;
	return result;
}

// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
float3 eval_surface_thin_walled_false_closure_type_1(float3 base_color, float ior)
{
	float3 result = 0.0.xxx;
	float f0 = (ior - 1.0) / (ior + 1.0);
	result = base_color * (1.0 - (f0 * f0));
	return result;
}

// Dual-mode surface evaluator modeled after thin_walled + closure_type.
//
float3 eval_surface_thin_walled_true(float3 base_color, float ior, int closure_type)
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
float3 eval_indirect_custom(float3 base_color, float ior, bool thin_walled)
{
	float3 result = 0.0.xxx;
	result = base_color * 0.5;
	return result;
}

void main()
{
	float3 c = 0.5.xxx;
	float ior = 1.5;
	float3 r0 = eval_surface_thin_walled_false_closure_type_0(c, ior);
	float3 r1 = eval_surface_thin_walled_true_closure_type_1(c, ior);
	float3 r2 = eval_surface_thin_walled_false_closure_type_1(c, ior);
	float3 r3 = eval_surface_thin_walled_true(c, ior, 1);
	float3 r4 = eval_indirect_custom(c, ior, false);
}

