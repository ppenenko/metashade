#version 450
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
vec3 blackbody(float temperature_k)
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
	return vec3(r, g, b) / max_c;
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
vec3 wavelength_to_rgb(float wavelength_nm)
{
	if (wavelength_nm < 380.0)
	{
		return vec3(0.0);
	}
	if (wavelength_nm > 780.0)
	{
		return vec3(0.0);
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
	return vec3(r, g, b);
}

void main()
{
}

