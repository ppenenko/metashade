#version 450
vec4 test_reverse_ops_vectors_hg(vec2 v2, vec4 v4, vec4 rgba, ivec2 iv2, ivec3 iv3, ivec4 iv4, int i)
{
	vec2 r2 = ((1.0 + v2) - (1.0 / v2)) + (2.0 * v2);
	vec4 r4 = ((1.0 + v4) - (1.0 / v4)) + (2.0 * v4);
	ivec2 ri2 = 1 + iv2;
	ivec3 ri3 = ((1 - iv3) + (10 / iv3)) + (i + iv3);
	ivec4 ri4 = 2 * iv4;
	vec4 out_rgba = (1.0 - rgba) * 2.0;
	return out_rgba;
}

void main()
{
}

