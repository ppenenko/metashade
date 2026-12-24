#version 450
float test_casts_and_bitcasts(float f, vec2 f2, vec3 f3, vec4 f4, int i, ivec2 i2, uint u)
{
	float fu = float(u);
	float fi = float(i);
	uint ui = uint(i);
	uint uf = uint(f);
	int iu = int(u);
	int if_val = int(f);
	vec2 f2_from_i2 = vec2(i2);
	uint f_to_u = floatBitsToUint(f);
	int f_to_i = floatBitsToInt(f);
	float u_to_f = uintBitsToFloat(f_to_u);
	float i_to_f = intBitsToFloat(f_to_i);
	uint i_to_u = uint(i);
	int u_to_i = int(u);
	uvec2 u2 = floatBitsToUint(f2);
	vec2 f2_rt = uintBitsToFloat(u2);
	ivec2 i2_from_u2 = ivec2(u2);
	uvec2 u2_from_i2 = uvec2(i2_from_u2);
	uvec3 u3 = floatBitsToUint(f3);
	vec3 f3_rt = uintBitsToFloat(u3);
	ivec4 i4 = floatBitsToInt(f4);
	vec4 f4_rt = intBitsToFloat(i4);
	return (((((((((((((fu + fi) + float(ui)) + float(uf)) + float(iu)) + float(if_val)) + f2_from_i2.x) + u_to_f) + i_to_f) + float(i_to_u)) + float(u_to_i)) + f2_rt.x) + float(u2_from_i2.y)) + f3_rt.y) + f4_rt.z;
}

void main()
{
}

