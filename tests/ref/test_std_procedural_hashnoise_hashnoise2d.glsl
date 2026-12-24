#version 450
// 2D uncorrelated hash noise in [0, 1], matching OSL's hashnoise(x, y).
// 
// Args:
// texcoord: 2D input coordinates
//
float hashnoise2d(vec2 texcoord)
{
	uint a = 3735928580u + floatBitsToUint(texcoord.x);
	uint b = 3735928580u + floatBitsToUint(texcoord.y);
	uint c = 3735928580u;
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

