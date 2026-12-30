#version 450
vec3 test_pow_and_lerp(vec3 c0, vec3 c1, vec3 v0, vec3 v1, float t, float gamma)
{
	vec3 c_pow = pow(c0, vec3(gamma));
	vec3 c_mix = mix(c_pow, c1, t);
	vec3 v_pow = pow(v0, vec3(2.2));
	vec3 v_mix = mix(v0, v1, v_pow);
	float s_mix = mix(gamma, 1.0, t);
	return c_mix * (s_mix + v_mix.x);
}

void main()
{
}

