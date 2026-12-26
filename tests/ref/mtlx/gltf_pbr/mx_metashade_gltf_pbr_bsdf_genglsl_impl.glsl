#include "mx_dielectric_bsdf.glsl"
#include "mx_generalized_schlick_bsdf.glsl"
#include "mx_layer_bsdf.glsl"
#include "mx_mix_bsdf.glsl"
#include "mx_oren_nayar_diffuse_bsdf.glsl"
#include "mx_roughness_anisotropy.glsl"
#include "mx_sheen_bsdf.glsl"
// Conditionally rotate a tangent vector by *rotation* radians.
// 
// Uses Rodrigues' rotation formula matching MaterialX's ``rotate3d``
// sign convention (negating *rotation* to match glTF's
// ``anisotropy_rotation`` direction).  Private helper avoids
// duplicate-definition errors when the material's own nodegraph also
// uses ``rotate3d`` (see https://github.com/metashade/metashade/issues/230)
// or when combined with Standard Surface.
//
vec3 _mx_metashade_gltf_pbr_rotate_tangent(vec3 tangent, float rotation, vec3 axis)
{
	if (abs(rotation) > 0.0)
	{
		vec3 axis_n = normalize(axis);
		float rad = -rotation;
		float s = sin(rad);
		float c = cos(rad);
		vec3 rotated = ((tangent * c) + (cross(tangent, axis_n) * s)) + ((axis_n * dot(axis_n, tangent)) * (1.0 - c));
		return normalize(rotated);
	}
	return tangent;
}

void mx_metashade_gltf_pbr_bsdf(ClosureData closureData, vec3 base_color, float metallic, float roughness, vec3 normal, vec3 tangent, float transmission, float specular, vec3 specular_color, float ior, float iridescence, float iridescence_ior, float iridescence_thickness, vec3 sheen_color, float sheen_roughness, float clearcoat, float clearcoat_roughness, vec3 clearcoat_normal, float anisotropy_strength, float anisotropy_rotation, inout BSDF bsdf)
{
	// 
	// Roughness (squared, with anisotropy)
	float alpha_roughness = roughness * roughness;
	float strength_2 = anisotropy_strength * anisotropy_strength;
	float at = mix(alpha_roughness, 1.0, strength_2);
	float clamped_at = clamp(at, 1e-05, 1.0);
	float clamped_ab = clamp(alpha_roughness, 1e-05, 1.0);
	vec2 roughness_uv = vec2(clamped_at, clamped_ab);
	// 
	// Anisotropy tangent rotation
	vec3 selected_tangent = _mx_metashade_gltf_pbr_rotate_tangent(tangent, anisotropy_rotation, normal);
	// 
	// Base layer: dielectric vs metal
	bsdf = BSDF(vec3(0), vec3(1));
	// 
	// Dielectric branch
	if (metallic < 1.0)
	{
		// Compute F0 and F90 of dielectric component
		float ior_div = (1.0 - ior) / (1.0 + ior);
		float dielectric_f0_from_ior = ior_div * ior_div;
		vec3 dielectric_f0 = min(specular_color * dielectric_f0_from_ior, vec3(1.0)) * specular;
		vec3 dielectric_f90 = vec3(1.0) * specular;
		// 
		// Diffuse / transmission mix
		BSDF dielectric_base_bsdf = BSDF(vec3(0), vec3(1));
		if (transmission < 1.0)
		{
			mx_oren_nayar_diffuse_bsdf(closureData, 1.0, base_color, 0.0, normal, false, dielectric_base_bsdf);
		}
		if (transmission > 0.0)
		{
			BSDF transmission_bsdf = BSDF(vec3(0), vec3(1));
			mx_dielectric_bsdf(closureData, 1.0, base_color, ior, roughness_uv, false, 0.0, 1.5, normal, selected_tangent, 0, 1, transmission_bsdf);
			mx_mix_bsdf(closureData, transmission_bsdf, dielectric_base_bsdf, transmission, dielectric_base_bsdf);
		}
		// 
		// Dielectric reflection (with optional thin-film iridescence)
		BSDF reflection_bsdf = BSDF(vec3(0), vec3(1));
		if (iridescence < 1.0)
		{
			mx_generalized_schlick_bsdf(closureData, 1.0, dielectric_f0, vec3(1.0), dielectric_f90, 5.0, roughness_uv, false, 0.0, 1.5, normal, selected_tangent, 0, 0, reflection_bsdf);
		}
		if (iridescence > 0.0)
		{
			BSDF tf_reflection_bsdf = BSDF(vec3(0), vec3(1));
			mx_generalized_schlick_bsdf(closureData, 1.0, dielectric_f0, vec3(1.0), dielectric_f90, 5.0, roughness_uv, false, iridescence_thickness, iridescence_ior, normal, selected_tangent, 0, 0, tf_reflection_bsdf);
			mx_mix_bsdf(closureData, tf_reflection_bsdf, reflection_bsdf, iridescence, reflection_bsdf);
		}
		mx_layer_bsdf(closureData, reflection_bsdf, dielectric_base_bsdf, bsdf);
	}
	// 
	// Metal branch (with optional thin-film iridescence)
	if (metallic > 0.0)
	{
		BSDF metal_bsdf = BSDF(vec3(0), vec3(1));
		if (iridescence < 1.0)
		{
			mx_generalized_schlick_bsdf(closureData, 1.0, base_color, vec3(1.0), vec3(1.0), 5.0, roughness_uv, false, 0.0, 1.5, normal, selected_tangent, 0, 0, metal_bsdf);
		}
		if (iridescence > 0.0)
		{
			BSDF tf_metal_bsdf = BSDF(vec3(0), vec3(1));
			mx_generalized_schlick_bsdf(closureData, 1.0, base_color, vec3(1.0), vec3(1.0), 5.0, roughness_uv, false, iridescence_thickness, iridescence_ior, normal, selected_tangent, 0, 0, tf_metal_bsdf);
			mx_mix_bsdf(closureData, tf_metal_bsdf, metal_bsdf, iridescence, metal_bsdf);
		}
		mx_mix_bsdf(closureData, metal_bsdf, bsdf, metallic, bsdf);
	}
	// 
	// Sheen layer
	{
		float sheen_intensity = max(max(sheen_color.r, sheen_color.g), sheen_color.b);
		if (sheen_intensity > 0.0)
		{
			float sheen_roughness_sq = sheen_roughness * sheen_roughness;
			vec3 sheen_color_normalized = sheen_color / sheen_intensity;
			BSDF sheen_bsdf_out = BSDF(vec3(0), vec3(1));
			mx_sheen_bsdf(closureData, sheen_intensity, sheen_color_normalized, sheen_roughness_sq, normal, 0, sheen_bsdf_out);
			mx_layer_bsdf(closureData, sheen_bsdf_out, bsdf, bsdf);
		}
	}
	// 
	// Clearcoat layer
	if (clearcoat > 0.0)
	{
		vec2 clearcoat_roughness_uv;
		mx_roughness_anisotropy(clearcoat_roughness, 0.0, clearcoat_roughness_uv);
		BSDF clearcoat_bsdf = BSDF(vec3(0), vec3(1));
		mx_dielectric_bsdf(closureData, clearcoat, vec3(1.0), 1.5, clearcoat_roughness_uv, false, 0.0, 1.5, clearcoat_normal, tangent, 0, 0, clearcoat_bsdf);
		mx_layer_bsdf(closureData, clearcoat_bsdf, bsdf, bsdf);
	}
}

