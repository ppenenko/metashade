// Compute linear Rec.709 / sRGB relative luminance of an RGB color.
// 
// Args:
// rgb: Linear Rec.709 RGB color
// 
// Returns:
// Relative luminance Y = 0.2126*R + 0.7152*G + 0.0722*B
//
float luminance(float3 rgb)
{
	return ((rgb.r * 0.2126) + (rgb.g * 0.7152)) + (rgb.b * 0.0722);
}

// Convert an RGB color to HSV (hue, saturation, value).
// 
// Args:
// rgb: Input RGB color
// 
// Returns:
// Float3(h, s, v) with hue h in [0, 1), saturation s in [0, 1],
// and value v = max(r, g, b)
//
float3 rgb_to_hsv(float3 rgb)
{
	float cmax = max(max(rgb.r, rgb.g), rgb.b);
	float cmin = min(min(rgb.r, rgb.g), rgb.b);
	float delta = cmax - cmin;
	float h = 0.0;
	float s = 0.0;
	if (cmax > 0.0)
	{
		s = delta / cmax;
	}
	if (delta > 0.0)
	{
		if (cmax == rgb.r)
		{
			h = (rgb.g - rgb.b) / delta;
		}
		else
		{
			if (cmax == rgb.g)
			{
				h = ((rgb.b - rgb.r) / delta) + 2.0;
			}
			else
			{
				h = ((rgb.r - rgb.g) / delta) + 4.0;
			}
		}
		h = h / 6.0;
		h = h - floor(h);
	}
	return float3(h, s, cmax);
}

// Convert an HSV triple (hue, saturation, value) to an RGB color.
// 
// Args:
// hsv: Float3(h, s, v) with hue h wrapped modulo 1
// 
// Returns:
// Converted RGB color
//
float3 hsv_to_rgb(float3 hsv)
{
	float h6 = (hsv.x - floor(hsv.x)) * 6.0;
	float3 hue_rgb = float3(saturate(abs(h6 - 3.0) - 1.0), saturate(2.0 - abs(h6 - 2.0)), saturate(2.0 - abs(h6 - 4.0)));
	return lerp(1.0.xxx, hue_rgb, hsv.y) * hsv.z;
}

// Convert an RGB color to HSL (hue, saturation, lightness).
// 
// Args:
// rgb: Input RGB color
// 
// Returns:
// Float3(h, s, l) with hue h in [0, 1), saturation s in [0, 1],
// and lightness l = 0.5 * (max(r, g, b) + min(r, g, b))
//
float3 rgb_to_hsl(float3 rgb)
{
	float cmax = max(max(rgb.r, rgb.g), rgb.b);
	float cmin = min(min(rgb.r, rgb.g), rgb.b);
	float delta = cmax - cmin;
	float l = (cmax + cmin) * 0.5;
	float h = 0.0;
	float s = 0.0;
	if (delta > 0.0)
	{
		float denom = 1.0 - abs((l * 2.0) - 1.0);
		if (denom > 0.0)
		{
			s = delta / denom;
		}
		if (cmax == rgb.r)
		{
			h = (rgb.g - rgb.b) / delta;
		}
		else
		{
			if (cmax == rgb.g)
			{
				h = ((rgb.b - rgb.r) / delta) + 2.0;
			}
			else
			{
				h = ((rgb.r - rgb.g) / delta) + 4.0;
			}
		}
		h = h / 6.0;
		h = h - floor(h);
	}
	return float3(h, s, l);
}

// Convert an HSL triple (hue, saturation, lightness) to an RGB color.
// 
// Args:
// hsl: Float3(h, s, l) with hue h wrapped modulo 1
// 
// Returns:
// Converted RGB color
//
float3 hsl_to_rgb(float3 hsl)
{
	float h6 = (hsl.x - floor(hsl.x)) * 6.0;
	float3 hue_rgb = float3(saturate(abs(h6 - 3.0) - 1.0), saturate(2.0 - abs(h6 - 2.0)), saturate(2.0 - abs(h6 - 4.0)));
	float chroma = (1.0 - abs((hsl.z * 2.0) - 1.0)) * hsl.y;
	float l = hsl.z;
	return ((hue_rgb - 0.5.xxx) * chroma) + l.xxx;
}

void main()
{
}

