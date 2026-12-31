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

// Apply a Lift / Gamma / Gain color modifier: lift + pow(max(rgb, 0), gamma) * gain.
// 
// Faithful to Autodesk 3ds Max LiftGammaGain.osl by Zap Andersson.
// Negative input channels are clamped to 0.0 before pow() for well-defined
// behavior across HLSL, GLSL, and OSL.
// 
// Args:
// rgb: Input color
// lift: Additive shadow offset (black level)
// gamma: Power exponent applied to input channels
// gain: Multiplicative highlight scale (white level)
// 
// Returns:
// Graded RGB color
//
float3 lift_gamma_gain(float3 rgb, float lift, float gamma, float gain)
{
	return lift.xxx + (pow(max(rgb, 0.0.xxx), gamma.xxx) * gain);
}

// Remap an input color across Shadows, Midtones, and Highlights.
// 
// Faithful to Autodesk 3ds Max TriTone.osl by Zap Andersson. Each channel
// interpolates linearly from shadows to midtones on [0, midtone_lum] and
// from midtones to highlights on [midtone_lum, 1].
// 
// Args:
// rgb: Input color
// shadows: Output color for input values at or below 0.0
// midtones: Output color at midtone_lum
// highlights: Output color for input values at or above 1.0
// midtone_lum: Pivot value in (0, 1) where midtones apply
// 
// Returns:
// Tri-tone graded RGB color
//
float3 tri_tone(float3 rgb, float3 shadows, float3 midtones, float3 highlights, float midtone_lum)
{
	float mid = clamp(midtone_lum, 1e-06, 0.999999);
	float3 below = saturate(rgb / mid);
	float3 above = saturate((rgb - mid.xxx) / (1.0 - mid));
	return lerp(shadows, lerp(midtones, highlights, above), below);
}

// Approximate linear Rec.709 RGB color of a blackbody radiator.
// 
// Uses Krystek's (1985) smooth analytic rational fit to the CIE 1960 UCS
// Planckian locus (1000 K to 40000 K), converts to CIE XYZ and linear
// Rec.709 / sRGB, clamps negative out-of-gamut components to zero, and
// normalizes by the maximum channel so the output lies in [0, 1].
// 
// Args:
// temperature_k: Blackbody temperature in Kelvin (clamped to [1000, 40000])
// 
// Returns:
// Normalized linear Rec.709 RGB chromaticity in [0, 1]
//
float3 blackbody(float temperature_k)
{
	float t = clamp(temperature_k, 1000.0, 40000.0) * 0.001;
	float t2 = t * t;
	float u = (((t2 * 0.128641212) + (t * 0.154118254)) + 0.860117757) / (((t2 * 0.708145163) + (t * 0.842420235)) + 1.0);
	float v = (((t2 * 0.0420481691) + (t * 0.0422806245)) + 0.317398726) / (((t2 * 0.161456053) - (t * 0.0289741816)) + 1.0);
	float x = (u * 1.5) / v;
	float z = ((2.0 - (u * 0.5)) - (v * 5.0)) / v;
	float r = max(((x * 3.2404542) - 1.5371385) - (z * 0.4985314), 0.0);
	float g = max(((x * -0.969266) + 1.8760108) + (z * 0.041556), 0.0);
	float b = max(((x * 0.0556434) - 0.2040259) + (z * 1.0572252), 0.0);
	float max_c = max(max(max(r, g), b), 1e-06);
	return float3(r, g, b) / max_c;
}

// Convert a monochromatic light wavelength (380-780 nm) to linear Rec.709 RGB.
// 
// Evaluates the Wyman, Sloan & Shirley (2013) piecewise Gaussian analytic
// approximation to the CIE 1931 2-degree XYZ color matching functions,
// transforms to linear Rec.709 / sRGB (D65), and clamps negative
// out-of-gamut channels to zero. Returns black outside [380, 780] nm.
// 
// Args:
// wavelength_nm: Wavelength in nanometers (visible range 380-780 nm)
// 
// Returns:
// Non-negative linear Rec.709 RGB tristimulus color
//
float3 wavelength_to_rgb(float wavelength_nm)
{
	if (wavelength_nm < 380.0)
	{
		return 0.0.xxx;
	}
	if (wavelength_nm > 780.0)
	{
		return 0.0.xxx;
	}
	float tx1 = (wavelength_nm - 442.0) * 0.0374;
	if (wavelength_nm < 442.0)
	{
		tx1 = (wavelength_nm - 442.0) * 0.0624;
	}
	float tx2 = (wavelength_nm - 599.8) * 0.0323;
	if (wavelength_nm < 599.8)
	{
		tx2 = (wavelength_nm - 599.8) * 0.0264;
	}
	float tx3 = (wavelength_nm - 501.1) * 0.0382;
	if (wavelength_nm < 501.1)
	{
		tx3 = (wavelength_nm - 501.1) * 0.049;
	}
	float x = ((exp(-((tx1 * tx1) * 0.5)) * 0.362) + (exp(-((tx2 * tx2) * 0.5)) * 1.056)) - (exp(-((tx3 * tx3) * 0.5)) * 0.065);
	float ty1 = (wavelength_nm - 568.8) * 0.0247;
	if (wavelength_nm < 568.8)
	{
		ty1 = (wavelength_nm - 568.8) * 0.0213;
	}
	float ty2 = (wavelength_nm - 530.9) * 0.0322;
	if (wavelength_nm < 530.9)
	{
		ty2 = (wavelength_nm - 530.9) * 0.0613;
	}
	float y = (exp(-((ty1 * ty1) * 0.5)) * 0.821) + (exp(-((ty2 * ty2) * 0.5)) * 0.286);
	float tz1 = (wavelength_nm - 437.0) * 0.0278;
	if (wavelength_nm < 437.0)
	{
		tz1 = (wavelength_nm - 437.0) * 0.0845;
	}
	float tz2 = (wavelength_nm - 459.0) * 0.0725;
	if (wavelength_nm < 459.0)
	{
		tz2 = (wavelength_nm - 459.0) * 0.0385;
	}
	float z = (exp(-((tz1 * tz1) * 0.5)) * 1.217) + (exp(-((tz2 * tz2) * 0.5)) * 0.681);
	float r = max(((x * 3.2404542) - (y * 1.5371385)) - (z * 0.4985314), 0.0);
	float g = max(((x * -0.969266) + (y * 1.8760108)) + (z * 0.041556), 0.0);
	float b = max(((x * 0.0556434) - (y * 0.2040259)) + (z * 1.0572252), 0.0);
	return float3(r, g, b);
}

float3 color_pipeline(float3 rgb, float temp_k, float wave_nm)
{
	float lum = luminance(rgb);
	float3 hsv = rgb_to_hsv(rgb);
	float3 c1 = hsv_to_rgb(hsv);
	float3 hsl = rgb_to_hsl(c1);
	float3 c2 = hsl_to_rgb(hsl);
	float3 c3 = lift_gamma_gain(c2, 0.0, 1.0, 1.0);
	float3 c4 = tri_tone(c3, float3(0.0, 0.0, 0.0), float3(0.3, 0.12, 0.06), float3(1.0, 1.0, 1.0), 0.2);
	float3 bb = blackbody(temp_k);
	float3 wl = wavelength_to_rgb(wave_nm);
	return ((c4 + bb) + wl) * lum;
}

void main()
{
}

