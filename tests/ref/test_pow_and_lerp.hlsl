float3 test_pow_and_lerp(float3 c0, float3 c1, float3 v0, float3 v1, float t, float gamma)
{
	float3 c_pow = pow(c0, gamma);
	float3 c_mix = lerp(c_pow, c1, t);
	float3 v_pow = pow(v0, 2.2);
	float3 v_mix = lerp(v0, v1, v_pow);
	float s_mix = lerp(gamma, 1.0, t);
	return c_mix * (s_mix + v_mix.x);
}

void main()
{
}

