#version 450
float test_casts_and_bitcasts(float f, vec2 f2, vec3 f3, vec4 f4, int i, uint u)
{
	float fu = float(u);
	float fi = float(i);
	uint ui = uint(i);
	uint uf = uint(f);
	int iu = int(u);
	int if_val = int(f);
	uint bits = floatBitsToUint(f);
	float f_roundtrip = uintBitsToFloat(bits);
	uvec2 u2 = floatBitsToUint(f2);
	vec2 f2_rt = uintBitsToFloat(u2);
	uvec3 u3 = floatBitsToUint(f3);
	vec3 f3_rt = uintBitsToFloat(u3);
	uvec4 u4 = floatBitsToUint(f4);
	vec4 f4_rt = uintBitsToFloat(u4);
	return ((((((((fu + fi) + float(ui)) + float(uf)) + float(iu)) + float(if_val)) + f_roundtrip) + f2_rt.x) + f3_rt.y) + f4_rt.z;
}

void main()
{
}

