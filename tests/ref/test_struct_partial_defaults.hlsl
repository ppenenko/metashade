struct Material
{
	float3 albedo;
	float roughness;
	float metallic;
	bool double_sided;
};

Material testPartialDefaults(float3 color)
{
	// Supply only required member; defaults fill the rest
	Material m1 = {color, 0.5, 0.0, false};
	// Supply required member and override one default
	Material m2 = {color, 0.5, 1.0, false};
	// Override all members
	Material m3 = {color, 0.25, 0.8, true};
	m1.roughness = m2.metallic + m3.roughness;
	return m1;
}

void main()
{
}

