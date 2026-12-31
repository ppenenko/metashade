[[vk::binding(0, 0)]]
cbuffer cb : register(b0)
{
	float4 g_f4A;
	float4 g_f4B;
	float3 g_f3C;
};

float4 func(float4 a, float3 c)
{
	return a + float4(c, 1.0);
}

struct PsOut
{
	float4 color : SV_TARGET;
};

PsOut main()
{
	float4 c = func(g_f4A, g_f3C);
	PsOut result;
	result.color = c;
	return result;
}

