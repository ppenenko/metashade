float3 test_reverse_ops_vector3(float s, float3 v, float3 col, float3 dir_v, float3 pt, float LdotH)
{
	float3 v_add = 1.0 + v;
	float3 v_sub = 1.0 - v;
	float3 v_mul = 2.0 * v;
	float3 v_div = 1.0 / v;
	float3 sv_add = s + v;
	float3 sv_sub = s - v;
	float3 sv_mul = s * v;
	float3 sv_div = s / v;
	float3 vs_add = v + 1.0;
	float3 vs_sub = v - 1.0;
	float3 vs_mul = v * 2.0;
	float3 vs_div = v / 2.0;
	float3 inv_dir = 1.0 - dir_v;
	float3 shifted_pt = 1.0 + pt;
	float3 fresnel = col + ((1.0 - col) * pow(1.0 - LdotH, 5.0));
	float3 c_ops = (1.0 + col) * (2.0 / col);
	return fresnel + c_ops;
}

void main()
{
}

