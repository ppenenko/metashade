#version 450
// 2D periodic Perlin noise in [0, 1], matching OSL's pnoise(x, y, px, py).
// 
// Args:
// texcoord: 2D input coordinates
// period: 2D repetition period along each axis
//
float pnoise2d(vec2 texcoord, vec2 period)
{
	int px = int(floor(period.x));
	if (px < 1)
	{
		px = 1;
	}
	float floor_x = floor(texcoord.x);
	float fx = texcoord.x - floor_x;
	int ix = int(floor_x);
	int rx = ix - ((ix / px) * px);
	if (rx < 0)
	{
		rx += px;
	}
	int rx1 = rx + 1;
	if (rx1 >= px)
	{
		rx1 = 0;
	}
	uint x0 = uint(rx);
	uint x1 = uint(rx1);
	int py = int(floor(period.y));
	if (py < 1)
	{
		py = 1;
	}
	float floor_y = floor(texcoord.y);
	float fy = texcoord.y - floor_y;
	int iy = int(floor_y);
	int ry = iy - ((iy / py) * py);
	if (ry < 0)
	{
		ry += py;
	}
	int ry1 = ry + 1;
	if (ry1 >= py)
	{
		ry1 = 0;
	}
	uint y0 = uint(ry);
	uint y1 = uint(ry1);
	float u = ((fx * fx) * fx) * ((fx * ((fx * 6.0) - 15.0)) + 10.0);
	float v = ((fy * fy) * fy) * ((fy * ((fy * 6.0) - 15.0)) + 10.0);
	float total = 0.0;
	for (int oy = 0; oy < 2; oy += 1)
	{
		uint cy = y0;
		float dy = fy;
		float wy = 1.0 - v;
		if (oy != 0)
		{
			cy = y1;
			dy = fy - 1.0;
			wy = v;
		}
		for (int ox = 0; ox < 2; ox += 1)
		{
			uint cx = x0;
			float dx = fx;
			float wx = 1.0 - u;
			if (ox != 0)
			{
				cx = x1;
				dx = fx - 1.0;
				wx = u;
			}
			uint a = 3735928580u + cx;
			uint b = 3735928580u + cy;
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
			uint h = c & 7u;
			float gu = dx;
			float gv = dy;
			if (h >= 4u)
			{
				gu = dy;
				gv = dx;
			}
			gv *= 2.0;
			if ((h & 1u) != 0u)
			{
				gu = -gu;
			}
			if ((h & 2u) != 0u)
			{
				gv = -gv;
			}
			total += (wx * wy) * (gu + gv);
		}
	}
	float result = total * 0.6616;
	return (result + 1.0) * 0.5;
}

void main()
{
}

