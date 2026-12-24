uint test_uint_ops(uint a, uint b)
{
	uint c = 3735928559u + 13u;
	c += a;
	c -= b;
	c *= 3u;
	c /= 2u;
	uint rot = (c << 4u) | (c >> 28u);
	c ^= rot;
	c &= 4294902015u;
	c |= 1u;
	c <<= 2u;
	c >>= 1u;
	uint inv1 = ~c;
	uint inv2 = ~(a + b);
	uint inv3 = ~(~a);
	if (inv1 > inv2)
	{
		c = c ^ inv3;
	}
	uint2 u2a = 0u.xx;
	uint2 u2b = uint2(3735928559u, 1u);
	uint2 u2c = (u2a ^ u2b) & u2b;
	u2c |= u2b;
	uint3 u3 = uint3(1u, 2u, 3u);
	uint4 u4 = uint4(4u, 5u, 6u, 7u);
	u4 = ~u4;
	return ((c + u2c.x) + u3.z) + u4.w;
}

void main()
{
}

