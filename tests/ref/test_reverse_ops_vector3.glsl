#version 450
vec3 test_reverse_ops_vector3(float s, vec3 v, vec3 col, vec3 dir_v, vec3 pt, float LdotH)
{
	vec3 v_add = 1.0 + v;
	vec3 v_sub = 1.0 - v;
	vec3 v_mul = 2.0 * v;
	vec3 v_div = 1.0 / v;
	vec3 sv_add = s + v;
	vec3 sv_sub = s - v;
	vec3 sv_mul = s * v;
	vec3 sv_div = s / v;
	vec3 vs_add = v + 1.0;
	vec3 vs_sub = v - 1.0;
	vec3 vs_mul = v * 2.0;
	vec3 vs_div = v / 2.0;
	vec3 inv_dir = 1.0 - dir_v;
	vec3 shifted_pt = 1.0 + pt;
	vec3 fresnel = col + ((1.0 - col) * pow(1.0 - LdotH, 5.0));
	vec3 c_ops = (1.0 + col) * (2.0 / col);
	return fresnel + c_ops;
}

void main()
{
}

