struct BSDF
{
	float3 response;
	float3 throughput;
};

struct Material
{
	float3 albedo;
	float roughness;
};

void evalBsdf(BSDF inp, out BSDF out_b, inout BSDF inout_b, Material mat)
{
	BSDF tmp = {0.xxx, 1.xxx};
	out_b.response = tmp.response + (inp.response * mat.albedo);
	out_b.throughput = tmp.throughput;
	inout_b.response = inout_b.response + out_b.response;
}

BSDF runEval()
{
	BSDF b_in = {0.xxx, 1.xxx};
	BSDF b_out = {0.xxx, 1.xxx};
	BSDF b_inout = {0.5.xxx, 1.xxx};
	Material mat = {1.xxx, 0.5};
	evalBsdf(b_in, b_out, b_inout, mat);
	return b_inout;
}

void main()
{
}

