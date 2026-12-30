float4 test_reverse_ops_vectors_hg(float2 v2, float4 v4, float4 rgba, int2 iv2, int3 iv3, int4 iv4, int i)
{
	float2 r2 = ((1.0 + v2) - (1.0 / v2)) + (2.0 * v2);
	float4 r4 = ((1.0 + v4) - (1.0 / v4)) + (2.0 * v4);
	int2 ri2 = 1 + iv2;
	int3 ri3 = ((1 - iv3) + (10 / iv3)) + (i + iv3);
	int4 ri4 = 2 * iv4;
	float4 out_rgba = (1.0 - rgba) * 2.0;
	return out_rgba;
}

void main()
{
}

