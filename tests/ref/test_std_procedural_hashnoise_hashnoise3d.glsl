#version 450
// 3D uncorrelated hash noise in [0, 1], matching OSL's hashnoise(point).
// 
// Args:
// position: 3D input position
//
float hashnoise3d(vec3 position)
{
	uint a = 3735928584u + floatBitsToUint(position.x);
	uint b = 3735928584u + floatBitsToUint(position.y);
	uint c = 3735928584u + floatBitsToUint(position.z);
	c ^= b;
	c -= (b << 14u) | (b >> 18u);
	a ^= c;
	a -= (c << 11u) | (c >> 21u);
	b ^= a;
	b -= (a << 25u) | (a >> 7u);
	c ^= b;
	c -= (b << 16u) | (b >> 16u);
	a ^= c;
	a -= (c << 4u) | (c >> 28u);
	b ^= a;
	b -= (a << 14u) | (a >> 18u);
	c ^= b;
	c -= (b << 24u) | (b >> 8u);
	return float(c) * 2.3283064370807974e-10;
}

void main()
{
}

