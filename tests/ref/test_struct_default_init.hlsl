struct BSDF
{
	float3 response;
	float3 throughput;
};

BSDF testDefaultInit(float3 a, float3 b)
{
	// All-defaulted construction
	BSDF default_bsdf = {0.xxx, 1.xxx};
	// Partial override (response only)
	BSDF override_response = {a, 1.xxx};
	// Partial override (throughput only, scalar broadcast)
	BSDF override_throughput = {0.xxx, 0.5.xxx};
	// Full override with explicit kwargs
	BSDF full_override = {a, b};
	// Mutate member after default construction
	default_bsdf.response = (override_response.response + override_throughput.throughput) + full_override.throughput;
	return default_bsdf;
}

void main()
{
}

