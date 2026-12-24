// 3D unsigned simplex noise in [0, 1], matching OSL's noise("usimplex", point).
// 
// Args:
// position: 3D input position
//
float usimplex3d(float3 position)
{
	float s = ((position.x + position.y) + position.z) * 0.333333333;
	int i = int(floor(position.x + s));
	int j = int(floor(position.y + s));
	int k = int(floor(position.z + s));
	float t = float((i + j) + k) * 0.166666667;
	float x0 = position.x - (float(i) - t);
	float y0 = position.y - (float(j) - t);
	float z0 = position.z - (float(k) - t);
	int i1 = 0;
	int j1 = 0;
	int k1 = 0;
	int i2 = 0;
	int j2 = 0;
	int k2 = 0;
	if (x0 >= y0)
	{
		if (y0 >= z0)
		{
			i1 = 1;
			i2 = 1;
			j2 = 1;
		}
		else
		{
			if (x0 >= z0)
			{
				i1 = 1;
				i2 = 1;
				k2 = 1;
			}
			else
			{
				k1 = 1;
				i2 = 1;
				k2 = 1;
			}
		}
	}
	else
	{
		if (y0 < z0)
		{
			k1 = 1;
			j2 = 1;
			k2 = 1;
		}
		else
		{
			if (x0 < z0)
			{
				j1 = 1;
				j2 = 1;
				k2 = 1;
			}
			else
			{
				j1 = 1;
				i2 = 1;
				j2 = 1;
			}
		}
	}
	float x1 = (x0 - float(i1)) + 0.166666667;
	float y1 = (y0 - float(j1)) + 0.166666667;
	float z1 = (z0 - float(k1)) + 0.166666667;
	float x2 = (x0 - float(i2)) + 0.333333334;
	float y2 = (y0 - float(j2)) + 0.333333334;
	float z2 = (z0 - float(k2)) + 0.333333334;
	float x3 = (x0 - 1.0) + 0.500000001;
	float y3 = (y0 - 1.0) + 0.500000001;
	float z3 = (z0 - 1.0) + 0.500000001;
	float n = 0.0;
	float t0 = ((0.5 - (x0 * x0)) - (y0 * y0)) - (z0 * z0);
	if (t0 >= 0.0)
	{
		uint a = asuint(k);
		uint b = 0u;
		uint c = 3735928559u;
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
		a = asuint(i);
		b = asuint(j);
		c ^= 3735928559u;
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
		uint shift = (c & 15u) << 1u;
		float gx = float((1376405062u >> shift) & 3u) - 1.0;
		float gy = float((623384857u >> shift) & 3u) - 1.0;
		float gz = float((173342890u >> shift) & 3u) - 1.0;
		float tsq = t0 * t0;
		n += (tsq * tsq) * (((gx * x0) + (gy * y0)) + (gz * z0));
	}
	float t1 = ((0.5 - (x1 * x1)) - (y1 * y1)) - (z1 * z1);
	if (t1 >= 0.0)
	{
		uint a = asuint(k + k1);
		uint b = 0u;
		uint c = 3735928559u;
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
		a = asuint(i + i1);
		b = asuint(j + j1);
		c ^= 3735928559u;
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
		uint shift = (c & 15u) << 1u;
		float gx = float((1376405062u >> shift) & 3u) - 1.0;
		float gy = float((623384857u >> shift) & 3u) - 1.0;
		float gz = float((173342890u >> shift) & 3u) - 1.0;
		float tsq = t1 * t1;
		n += (tsq * tsq) * (((gx * x1) + (gy * y1)) + (gz * z1));
	}
	float t2 = ((0.5 - (x2 * x2)) - (y2 * y2)) - (z2 * z2);
	if (t2 >= 0.0)
	{
		uint a = asuint(k + k2);
		uint b = 0u;
		uint c = 3735928559u;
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
		a = asuint(i + i2);
		b = asuint(j + j2);
		c ^= 3735928559u;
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
		uint shift = (c & 15u) << 1u;
		float gx = float((1376405062u >> shift) & 3u) - 1.0;
		float gy = float((623384857u >> shift) & 3u) - 1.0;
		float gz = float((173342890u >> shift) & 3u) - 1.0;
		float tsq = t2 * t2;
		n += (tsq * tsq) * (((gx * x2) + (gy * y2)) + (gz * z2));
	}
	float t3 = ((0.5 - (x3 * x3)) - (y3 * y3)) - (z3 * z3);
	if (t3 >= 0.0)
	{
		uint a = asuint(k + 1);
		uint b = 0u;
		uint c = 3735928559u;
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
		a = asuint(i + 1);
		b = asuint(j + 1);
		c ^= 3735928559u;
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
		uint shift = (c & 15u) << 1u;
		float gx = float((1376405062u >> shift) & 3u) - 1.0;
		float gy = float((623384857u >> shift) & 3u) - 1.0;
		float gz = float((173342890u >> shift) & 3u) - 1.0;
		float tsq = t3 * t3;
		n += (tsq * tsq) * (((gx * x3) + (gy * y3)) + (gz * z3));
	}
	return ((n * 68.0) + 1.0) * 0.5;
}

void main()
{
}

