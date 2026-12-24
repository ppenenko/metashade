// 2D unsigned simplex noise in [0, 1], matching OSL's noise("usimplex", x, y).
// 
// Args:
// texcoord: 2D input coordinates
//
float usimplex2d(float2 texcoord)
{
	float s = (texcoord.x + texcoord.y) * 0.366025403;
	int i = int(floor(texcoord.x + s));
	int j = int(floor(texcoord.y + s));
	float t = float(i + j) * 0.211324865;
	float x0 = texcoord.x - (float(i) - t);
	float y0 = texcoord.y - (float(j) - t);
	int i1 = 0;
	int j1 = 1;
	if (x0 > y0)
	{
		i1 = 1;
		j1 = 0;
	}
	float x1 = (x0 - float(i1)) + 0.211324865;
	float y1 = (y0 - float(j1)) + 0.211324865;
	float x2 = (x0 - 1.0) + 0.42264973;
	float y2 = (y0 - 1.0) + 0.42264973;
	float n = 0.0;
	float t0 = (0.5 - (x0 * x0)) - (y0 * y0);
	if (t0 >= 0.0)
	{
		uint a = asuint(i);
		uint b = asuint(j);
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
		uint shift = (c & 7u) << 1u;
		float gx = float((38024u >> shift) & 3u) - 1.0;
		float gy = float((8852u >> shift) & 3u) - 1.0;
		float tsq = t0 * t0;
		n += (tsq * tsq) * ((gx * x0) + (gy * y0));
	}
	float t1 = (0.5 - (x1 * x1)) - (y1 * y1);
	if (t1 >= 0.0)
	{
		uint a = asuint(i + i1);
		uint b = asuint(j + j1);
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
		uint shift = (c & 7u) << 1u;
		float gx = float((38024u >> shift) & 3u) - 1.0;
		float gy = float((8852u >> shift) & 3u) - 1.0;
		float tsq = t1 * t1;
		n += (tsq * tsq) * ((gx * x1) + (gy * y1));
	}
	float t2 = (0.5 - (x2 * x2)) - (y2 * y2);
	if (t2 >= 0.0)
	{
		uint a = asuint(i + 1);
		uint b = asuint(j + 1);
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
		uint shift = (c & 7u) << 1u;
		float gx = float((38024u >> shift) & 3u) - 1.0;
		float gy = float((8852u >> shift) & 3u) - 1.0;
		float tsq = t2 * t2;
		n += (tsq * tsq) * ((gx * x2) + (gy * y2));
	}
	return ((n * 64.0) + 1.0) * 0.5;
}

void main()
{
}

