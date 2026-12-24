float test_casts_and_bitcasts(float f, float2 f2, float3 f3, float4 f4, int i, uint u)
{
	float fu = float(u);
	float fi = float(i);
	uint ui = uint(i);
	uint uf = uint(f);
	int iu = int(u);
	int if_val = int(f);
	uint bits = asuint(f);
	float f_roundtrip = asfloat(bits);
	uint2 u2 = asuint(f2);
	float2 f2_rt = asfloat(u2);
	uint3 u3 = asuint(f3);
	float3 f3_rt = asfloat(u3);
	uint4 u4 = asuint(f4);
	float4 f4_rt = asfloat(u4);
	return ((((((((fu + fi) + float(ui)) + float(uf)) + float(iu)) + float(if_val)) + f_roundtrip) + f2_rt.x) + f3_rt.y) + f4_rt.z;
}

void main()
{
}

