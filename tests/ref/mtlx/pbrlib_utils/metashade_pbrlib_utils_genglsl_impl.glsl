// Converts artistic parameterization reflectivity and edge_color to complex IOR values (Gulbrandsen 2014).
//
void mx_metashade_artistic_ior(vec3 reflectivity, vec3 edge_color, out vec3 ior, out vec3 extinction)
{
	vec3 one = vec3(1.0);
	vec3 r = clamp(reflectivity, 0.0, 0.99);
	vec3 g = clamp(edge_color, 0.0, 1.0);
	vec3 r_sqrt = sqrt(r);
	vec3 n_min = (one - r) / (one + r);
	vec3 n_max = (one + r_sqrt) / (one - r_sqrt);
	vec3 n = mix(n_max, n_min, g);
	ior = n;
	vec3 np1 = n + one;
	vec3 nm1 = n - one;
	vec3 k2 = (((np1 * np1) * r) - (nm1 * nm1)) / (one - r);
	k2 = max(k2, vec3(0.0));
	extinction = sqrt(k2);
}

// Returns the radiant emittance chromaticity of a blackbody radiator at the given temperature in Kelvin.
//
void mx_metashade_blackbody(float temperature, out vec3 result)
{
	float temp = clamp(temperature, 800.0, 25000.0);
	float t = 1000.0 / temp;
	float t2 = t * t;
	float t3 = t2 * t;
	float xc = 0.0;
	if (temp < 4000.0)
	{
		xc = (((-0.2661239 * t3) - (0.234358 * t2)) + (0.8776956 * t)) + 0.17991;
	}
	else
	{
		xc = (((-3.0258469 * t3) + (2.1070379 * t2)) + (0.2226347 * t)) + 0.24039;
	}
	float xc2 = xc * xc;
	float xc3 = xc2 * xc;
	float yc = 0.0;
	if (temp < 2222.0)
	{
		yc = (((-1.1063814 * xc3) - (1.3481102 * xc2)) + (2.18555832 * xc)) - 0.20219683;
	}
	else
	{
		if (temp < 4000.0)
		{
			yc = (((-0.9549476 * xc3) - (1.37418593 * xc2)) + (2.09137015 * xc)) - 0.16748867;
		}
		else
		{
			yc = (((3.081758 * xc3) - (5.8733867 * xc2)) + (3.75112997 * xc)) - 0.37001483;
		}
	}
	if (yc <= 0.0)
	{
		result = vec3(1.0);
		return;
	}
	float X = xc / yc;
	float Z = ((1.0 - xc) - yc) / yc;
	vec3 rgb = vec3(((3.2406 * X) - 1.5372) - (0.4986 * Z), ((-0.9689 * X) + 1.8758) + (0.0415 * Z), ((0.0557 * X) - 0.204) + (1.057 * Z));
	result = max(rgb, vec3(0.0));
}

// Calculates anisotropic surface roughness from scalar roughness and anisotropy.
//
void mx_metashade_roughness_anisotropy(float roughness, float anisotropy, out vec2 result)
{
	float roughness_sqr = clamp(roughness * roughness, 1e-08, 1.0);
	if (anisotropy > 0.0)
	{
		float aspect = sqrt(1.0 - clamp(anisotropy, 0.0, 0.98));
		result.x = min(roughness_sqr / aspect, 1.0);
		result.y = roughness_sqr * aspect;
	}
	else
	{
		result.x = roughness_sqr;
		result.y = roughness_sqr;
	}
}

// Calculates anisotropic surface roughness from dual surface roughness.
//
void mx_metashade_roughness_dual(vec2 roughness, out vec2 result)
{
	float rx = clamp(roughness.x * roughness.x, 1e-08, 1.0);
	result.x = rx;
	if (roughness.y < 0.0)
	{
		result.y = rx;
	}
	else
	{
		result.y = clamp(roughness.y * roughness.y, 1e-08, 1.0);
	}
}

// Calculates hair absorption from melanin parameters.
//
void mx_metashade_deon_hair_absorption_from_melanin(float melanin_concentration, float melanin_redness, vec3 eumelanin_color, vec3 pheomelanin_color, out vec3 absorption)
{
	float melanin = -log(max(1.0 - melanin_concentration, 0.0001));
	float eumelanin = melanin * (1.0 - melanin_redness);
	float pheomelanin = melanin * melanin_redness;
	vec3 eu_abs = -log(eumelanin_color);
	vec3 ph_abs = -log(pheomelanin_color);
	vec3 raw = max((eumelanin * eu_abs) + (pheomelanin * ph_abs), vec3(0.0));
	absorption = vec3(raw.r, raw.g, raw.b);
}

// Calculates hair absorption from a color and azimuthal roughness.
//
void mx_metashade_chiang_hair_absorption_from_color(vec3 in_color, float azimuthal_roughness, out vec3 absorption)
{
	float b2 = azimuthal_roughness * azimuthal_roughness;
	float b4 = b2 * b2;
	float b_fac = ((((5.969 - (0.215 * azimuthal_roughness)) + (2.532 * b2)) - ((10.73 * b2) * azimuthal_roughness)) + (5.574 * b4)) + ((0.245 * b4) * azimuthal_roughness);
	vec3 clamped = min(max(in_color, vec3(0.001)), vec3(1.0));
	vec3 sigma = log(clamped) / b_fac;
	vec3 sigma2 = sigma * sigma;
	absorption = vec3(sigma2.r, sigma2.g, sigma2.b);
}

// Calculates hair roughness for R, TT, and TRT lobes.
//
void mx_metashade_chiang_hair_roughness(float longitudinal, float azimuthal, float scale_TT, float scale_TRT, out vec2 roughness_R, out vec2 roughness_TT, out vec2 roughness_TRT)
{
	float lr = clamp(longitudinal, 0.001, 1.0);
	float ar = clamp(azimuthal, 0.001, 1.0);
	float v = ((0.726 * lr) + ((0.812 * lr) * lr)) + (3.7 * pow(lr, 20.0));
	v = v * v;
	float s = ((0.265 * ar) + ((1.194 * ar) * ar)) + (5.372 * pow(ar, 22.0));
	roughness_R = vec2(v, s);
	roughness_TT = vec2((v * scale_TT) * scale_TT, s);
	roughness_TRT = vec2((v * scale_TRT) * scale_TRT, s);
}

