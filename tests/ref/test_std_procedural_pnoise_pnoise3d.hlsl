// 3D periodic Perlin noise in [0, 1], matching OSL's pnoise(P, Pperiod).
// 
// Args:
// position: 3D input position
// period: 3D repetition period along each axis
//
float pnoise3d(float3 position, float3 period)
{
	int px = int(floor(period.x));
	if (px < 1)
	{
		px = 1;
	}
	float floor_x = floor(position.x);
	float fx = position.x - floor_x;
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
	uint x0 = asuint(rx);
	uint x1 = asuint(rx1);
	int py = int(floor(period.y));
	if (py < 1)
	{
		py = 1;
	}
	float floor_y = floor(position.y);
	float fy = position.y - floor_y;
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
	uint y0 = asuint(ry);
	uint y1 = asuint(ry1);
	int pz = int(floor(period.z));
	if (pz < 1)
	{
		pz = 1;
	}
	float floor_z = floor(position.z);
	float fz = position.z - floor_z;
	int iz = int(floor_z);
	int rz = iz - ((iz / pz) * pz);
	if (rz < 0)
	{
		rz += pz;
	}
	int rz1 = rz + 1;
	if (rz1 >= pz)
	{
		rz1 = 0;
	}
	uint z0 = asuint(rz);
	uint z1 = asuint(rz1);
	float u = ((fx * fx) * fx) * ((fx * ((fx * 6.0) - 15.0)) + 10.0);
	float v = ((fy * fy) * fy) * ((fy * ((fy * 6.0) - 15.0)) + 10.0);
	float w = ((fz * fz) * fz) * ((fz * ((fz * 6.0) - 15.0)) + 10.0);
	float total = 0.0;
	for (int oz = 0; oz < 2; oz += 1)
	{
		uint cz = z0;
		float dz = fz;
		float wz = 1.0 - w;
		if (oz != 0)
		{
			cz = z1;
			dz = fz - 1.0;
			wz = w;
		}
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
			float wyz = wy * wz;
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
				uint a = 3735928584u + cx;
				uint b = 3735928584u + cy;
				uint c = 3735928584u + cz;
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
				uint h = c & 15u;
				float gu = dx;
				if (h >= 8u)
				{
					gu = dy;
				}
				float gv = dz;
				if (h < 4u)
				{
					gv = dy;
				}
				if ((h & 13u) == 12u)
				{
					gv = dx;
				}
				if ((h & 1u) != 0u)
				{
					gu = -gu;
				}
				if ((h & 2u) != 0u)
				{
					gv = -gv;
				}
				total += (wx * wyz) * (gu + gv);
			}
		}
	}
	float result = total * 0.982;
	return (result + 1.0) * 0.5;
}

void main()
{
}

