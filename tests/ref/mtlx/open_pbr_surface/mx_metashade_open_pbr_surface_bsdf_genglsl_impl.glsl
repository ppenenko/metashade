#include "mx_anisotropic_vdf.glsl"
#include "mx_dielectric_bsdf.glsl"
#include "mx_generalized_schlick_bsdf.glsl"
#include "mx_layer_bsdf.glsl"
#include "mx_layer_vdf.glsl"
#include "mx_mix_bsdf.glsl"
#include "mx_multiply_bsdf_color3.glsl"
#include "mx_oren_nayar_diffuse_bsdf.glsl"
#include "mx_sheen_bsdf.glsl"
#include "mx_subsurface_bsdf.glsl"
#include "mx_translucent_bsdf.glsl"
// Compute anisotropic surface roughness per the OpenPBR specification.
//
vec2 _mx_metashade_open_pbr_anisotropy(float roughness, float anisotropy)
{
	float aniso_invert = 1.0 - anisotropy;
	float denom = (aniso_invert * aniso_invert) + 1.0;
	float rough_sq = roughness * roughness;
	float alpha_x = rough_sq * sqrt(2.0 / denom);
	float alpha_y = aniso_invert * alpha_x;
	return vec2(alpha_x, alpha_y);
}

void mx_metashade_open_pbr_surface_bsdf(ClosureData closureData, float base_weight, vec3 base_color, float base_diffuse_roughness, float base_metalness, float specular_weight, vec3 specular_color, float specular_roughness, float specular_ior, float specular_roughness_anisotropy, float transmission_weight, vec3 transmission_color, float transmission_depth, vec3 transmission_scatter, float transmission_scatter_anisotropy, float subsurface_weight, vec3 subsurface_color, float subsurface_radius, vec3 subsurface_radius_scale, float subsurface_scatter_anisotropy, float fuzz_weight, vec3 fuzz_color, float fuzz_roughness, float coat_weight, vec3 coat_color, float coat_roughness, float coat_roughness_anisotropy, float coat_ior, float coat_darkening, float thin_film_weight, float thin_film_thickness, float thin_film_ior, bool geometry_thin_walled, vec3 geometry_normal, vec3 geometry_coat_normal, vec3 geometry_tangent, vec3 geometry_coat_tangent, inout BSDF bsdf)
{
	// 
	// Roughening due to coat
	vec2 main_roughness;
	{
		float coat_roughness_to_power_4 = pow(coat_roughness, 4.0);
		float specular_roughness_to_power_4 = pow(specular_roughness, 4.0);
		float coat_affected_specular_roughness = pow(min((coat_roughness_to_power_4 * 2.0) + specular_roughness_to_power_4, 1.0), 0.25);
		float effective_specular_roughness = mix(specular_roughness, coat_affected_specular_roughness, coat_weight);
		main_roughness = _mx_metashade_open_pbr_anisotropy(effective_specular_roughness, specular_roughness_anisotropy);
	}
	// 
	// Diffuse BSDF (Oren-Nayar with EON energy compensation)
	{
		vec3 base_color_nonnegative = max(base_color, 0.0);
		BSDF diffuse_bsdf = BSDF(vec3(0), vec3(1));
		mx_oren_nayar_diffuse_bsdf(closureData, base_weight, base_color_nonnegative, base_diffuse_roughness, geometry_normal, true, diffuse_bsdf);
		bsdf = diffuse_bsdf;
	}
	// 
	// Subsurface scattering (opaque dielectric base)
	{
		vec3 subsurface_color_nonnegative = max(subsurface_color, 0.0);
		BSDF selected_subsurface = BSDF(vec3(0), vec3(1));
		if (geometry_thin_walled)
		{
			BSDF sss_thin_refl = BSDF(vec3(0), vec3(1));
			mx_oren_nayar_diffuse_bsdf(closureData, 1.0, subsurface_color_nonnegative, base_diffuse_roughness, geometry_normal, false, sss_thin_refl);
			BSDF sss_thin_trans = BSDF(vec3(0), vec3(1));
			mx_translucent_bsdf(closureData, 1.0, subsurface_color_nonnegative, geometry_normal, sss_thin_trans);
			float sss_thin_mix = (subsurface_scatter_anisotropy * 0.5) + 0.5;
			mx_mix_bsdf(closureData, sss_thin_trans, sss_thin_refl, sss_thin_mix, selected_subsurface);
		}
		else
		{
			vec3 subsurface_radius_scaled = subsurface_radius_scale * subsurface_radius;
			mx_subsurface_bsdf(closureData, 1.0, subsurface_color_nonnegative, subsurface_radius_scaled, subsurface_scatter_anisotropy, geometry_normal, selected_subsurface);
		}
		mx_mix_bsdf(closureData, selected_subsurface, bsdf, subsurface_weight, bsdf);
	}
	// 
	// Thin-film thickness (micrometers -> nanometers)
	float thin_film_thickness_nm = thin_film_thickness * 1000.0;
	// 
	// Dielectric base
	{
		// IOR ratio inversion to avoid coat TIR artifacts
		float specular_to_coat_ior_ratio = specular_ior / coat_ior;
		float specular_to_coat_ior_ratio_tir_fix = coat_ior / specular_ior;
		if (specular_to_coat_ior_ratio > 1.0)
		{
			specular_to_coat_ior_ratio_tir_fix = specular_to_coat_ior_ratio;
		}
		float eta_s = mix(specular_ior, specular_to_coat_ior_ratio_tir_fix, coat_weight);
		float eta_s_minus_one = eta_s - 1.0;
		float eta_s_plus_one = eta_s + 1.0;
		float specular_F0_sqrt = eta_s_minus_one / eta_s_plus_one;
		float specular_F0 = specular_F0_sqrt * specular_F0_sqrt;
		float scaled_specular_F0 = clamp(specular_weight * specular_F0, 0.0, 0.99999);
		float modulated_eta_s_epsilon = sign(eta_s_minus_one) * sqrt(scaled_specular_F0);
		float modulated_eta_s = (1.0 + modulated_eta_s_epsilon) / (1.0 - modulated_eta_s_epsilon);
		// 
		// Dielectric base VDF (Beer's law absorption and scattering)
		vec3 volume_absorption = vec3(0.0);
		vec3 volume_scattering = vec3(0.0);
		vec3 transmission_tint = transmission_color;
		if (transmission_depth > 0.0)
		{
			vec3 extinction_coeff = -log(transmission_color) / vec3(transmission_depth);
			vec3 scattering_coeff = transmission_scatter / vec3(transmission_depth);
			vec3 absorption_coeff = extinction_coeff - scattering_coeff;
			float absorption_coeff_min = min(min(absorption_coeff.x, absorption_coeff.y), absorption_coeff.z);
			if (absorption_coeff_min < 0.0)
			{
				absorption_coeff -= vec3(absorption_coeff_min);
			}
			volume_absorption = absorption_coeff;
			volume_scattering = scattering_coeff;
			transmission_tint = vec3(1.0);
		}
		VDF dielectric_volume = VDF(vec3(0), vec3(1));
		mx_anisotropic_vdf(closureData, volume_absorption, volume_scattering, transmission_scatter_anisotropy, dielectric_volume);
		// 
		// Dielectric transmission over interior volume
		BSDF dielectric_transmission = BSDF(vec3(0), vec3(1));
		mx_dielectric_bsdf(closureData, 1.0, transmission_tint, modulated_eta_s, main_roughness, false, 0.0, 1.5, geometry_normal, geometry_tangent, 0, 1, dielectric_transmission);
		BSDF dielectric_volume_transmission = BSDF(vec3(0), vec3(1));
		mx_layer_vdf(closureData, dielectric_transmission, dielectric_volume, dielectric_volume_transmission);
		mx_mix_bsdf(closureData, dielectric_volume_transmission, bsdf, transmission_weight, bsdf);
		// 
		// Dielectric reflection (with thin-film blend)
		BSDF dielectric_reflection = BSDF(vec3(0), vec3(1));
		mx_dielectric_bsdf(closureData, 1.0, specular_color, modulated_eta_s, main_roughness, false, 0.0, 1.5, geometry_normal, geometry_tangent, 0, 0, dielectric_reflection);
		if (thin_film_weight > 0.0)
		{
			BSDF dielectric_reflection_tf = BSDF(vec3(0), vec3(1));
			mx_dielectric_bsdf(closureData, 1.0, specular_color, modulated_eta_s, main_roughness, false, thin_film_thickness_nm, thin_film_ior, geometry_normal, geometry_tangent, 0, 0, dielectric_reflection_tf);
			mx_mix_bsdf(closureData, dielectric_reflection_tf, dielectric_reflection, thin_film_weight, dielectric_reflection);
		}
		mx_layer_bsdf(closureData, dielectric_reflection, bsdf, bsdf);
	}
	// 
	// Metal layer (generalized Schlick F82-tint with thin-film blend)
	{
		vec3 metal_reflectivity = base_color * base_weight;
		BSDF metal_bsdf = BSDF(vec3(0), vec3(1));
		mx_generalized_schlick_bsdf(closureData, specular_weight, metal_reflectivity, specular_color, vec3(1.0), 5.0, main_roughness, false, 0.0, 1.5, geometry_normal, geometry_tangent, 0, 0, metal_bsdf);
		if (thin_film_weight > 0.0)
		{
			BSDF metal_bsdf_tf = BSDF(vec3(0), vec3(1));
			mx_generalized_schlick_bsdf(closureData, specular_weight, metal_reflectivity, specular_color, vec3(1.0), 5.0, main_roughness, false, thin_film_thickness_nm, thin_film_ior, geometry_normal, geometry_tangent, 0, 0, metal_bsdf_tf);
			mx_mix_bsdf(closureData, metal_bsdf_tf, metal_bsdf, thin_film_weight, metal_bsdf);
		}
		mx_mix_bsdf(closureData, metal_bsdf, bsdf, base_metalness, bsdf);
	}
	// 
	// Coat darkening, absorption, and layer
	{
		// Internal diffuse reflection coefficient Kcoat
		float coat_ior_to_F0_sqrt = (coat_ior - 1.0) / (coat_ior + 1.0);
		float coat_ior_to_F0 = coat_ior_to_F0_sqrt * coat_ior_to_F0_sqrt;
		float one_minus_coat_F0 = 1.0 - coat_ior_to_F0;
		float Kcoat = 1.0 - (one_minus_coat_F0 / (coat_ior * coat_ior));
		// Base albedo estimate Ebase and darkening factor
		vec3 Emetal = base_color * specular_weight;
		vec3 Edielectric = mix(base_color, subsurface_color, subsurface_weight);
		vec3 Ebase = mix(Edielectric, Emetal, base_metalness);
		vec3 base_darkening = vec3(1.0 - Kcoat) / (vec3(1.0) - (Ebase * Kcoat));
		vec3 modulated_base_darkening = mix(vec3(1.0), base_darkening, coat_weight * coat_darkening);
		mx_multiply_bsdf_color3(closureData, bsdf, modulated_base_darkening, bsdf);
		// 
		// Coat absorption tint
		vec3 coat_attenuation = mix(vec3(1.0), coat_color, coat_weight);
		mx_multiply_bsdf_color3(closureData, bsdf, coat_attenuation, bsdf);
		// 
		// Coat BSDF (dielectric reflection)
		vec2 coat_roughness_vec = _mx_metashade_open_pbr_anisotropy(coat_roughness, coat_roughness_anisotropy);
		BSDF coat_bsdf = BSDF(vec3(0), vec3(1));
		mx_dielectric_bsdf(closureData, coat_weight, vec3(1.0), coat_ior, coat_roughness_vec, false, 0.0, 1.5, geometry_coat_normal, geometry_coat_tangent, 0, 0, coat_bsdf);
		mx_layer_bsdf(closureData, coat_bsdf, bsdf, bsdf);
	}
	// 
	// Fuzz layer (Zeltner sheen on top of coat)
	{
		BSDF fuzz_bsdf = BSDF(vec3(0), vec3(1));
		mx_sheen_bsdf(closureData, fuzz_weight, fuzz_color, fuzz_roughness, geometry_normal, 1, fuzz_bsdf);
		mx_layer_bsdf(closureData, fuzz_bsdf, bsdf, bsdf);
	}
}

