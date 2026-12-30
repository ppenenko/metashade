#version 450
struct BSDF
{
	vec3 response;
	vec3 throughput;
};

layout (set = 0, binding = 0) uniform cb
{
	BSDF g_bsdf;
};

void main()
{
}

