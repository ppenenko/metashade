struct BSDF
{
	float3 response;
	float3 throughput;
};

[[vk::binding(0, 0)]]
cbuffer cb : register(b0)
{
	BSDF g_bsdf;
};

void main()
{
}

