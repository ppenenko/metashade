float test_casts_and_bitcasts(float f, float2 f2, float3 f3, float4 f4, int i, int2 i2, uint u)
{
	float fu = float(u);
	float fi = float(i);
	uint ui = uint(i);
	uint uf = uint(f);
	int iu = int(u);
	int if_val = int(f);
	float2 f2_from_i2 = float2(i2);
	uint f_to_u = asuint(f);
	int f_to_i = asint(f);
	float u_to_f = asfloat(f_to_u);
	float i_to_f = asfloat(f_to_i);
	uint i_to_u = asuint(i);
	int u_to_i = asint(u);
	uint2 u2 = asuint(f2);
	float2 f2_rt = asfloat(u2);
	int2 i2_from_u2 = asint(u2);
	uint2 u2_from_i2 = asuint(i2_from_u2);
	uint3 u3 = asuint(f3);
	float3 f3_rt = asfloat(u3);
	int4 i4 = asint(f4);
	float4 f4_rt = asfloat(i4);
	return (((((((((((((fu + fi) + float(ui)) + float(uf)) + float(iu)) + float(if_val)) + f2_from_i2.x) + u_to_f) + i_to_f) + float(i_to_u)) + float(u_to_i)) + f2_rt.x) + float(u2_from_i2.y)) + f3_rt.y) + f4_rt.z;
}

void main()
{
}

