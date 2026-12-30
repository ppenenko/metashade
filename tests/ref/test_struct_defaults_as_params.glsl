#version 450
struct BSDF
{
	vec3 response;
	vec3 throughput;
};

struct Material
{
	vec3 albedo;
	float roughness;
};

void evalBsdf(BSDF inp, out BSDF out_b, inout BSDF inout_b, Material mat)
{
	BSDF tmp = BSDF(vec3(0), vec3(1));
	out_b.response = tmp.response + (inp.response * mat.albedo);
	out_b.throughput = tmp.throughput;
	inout_b.response = inout_b.response + out_b.response;
}

BSDF runEval()
{
	BSDF b_in = BSDF(vec3(0), vec3(1));
	BSDF b_out = BSDF(vec3(0), vec3(1));
	BSDF b_inout = BSDF(vec3(0.5), vec3(1));
	Material mat = Material(vec3(1), 0.5);
	evalBsdf(b_in, b_out, b_inout, mat);
	return b_inout;
}

void main()
{
}

