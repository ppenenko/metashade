#version 450
struct BSDF
{
	vec3 response;
	vec3 throughput;
};

BSDF testDefaultInit(vec3 a, vec3 b)
{
	// All-defaulted construction
	BSDF default_bsdf = BSDF(vec3(0), vec3(1));
	// Partial override (response only)
	BSDF override_response = BSDF(a, vec3(1));
	// Partial override (throughput only, scalar broadcast)
	BSDF override_throughput = BSDF(vec3(0), vec3(0.5));
	// Full override with explicit kwargs
	BSDF full_override = BSDF(a, b);
	// Mutate member after default construction
	default_bsdf.response = (override_response.response + override_throughput.throughput) + full_override.throughput;
	return default_bsdf;
}

void main()
{
}

