#include "libraries/stdlib/genglsl/lib/mx_noise.glsl"
// Antialiased step function using screen-space partial derivatives.
//
float _mx_metashade_aastep(float threshold, float value)
{
	float afwidth = length(vec2(dFdx(value), dFdy(value))) * 0.7071067811865476;
	return smoothstep(threshold - afwidth, threshold + afwidth, value);
}

// A left-to-right bilinear value ramp.
//
void mx_metashade_ramplr_float(float valuel, float valuer, vec2 texcoord, out float out_)
{
	out_ = mix(valuel, valuer, clamp(texcoord.x, 0.0, 1.0));
}

// A left-to-right bilinear value ramp.
//
void mx_metashade_ramplr_color3(vec3 valuel, vec3 valuer, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valuel, valuer, clamp(texcoord.x, 0.0, 1.0));
}

// A left-to-right bilinear value ramp.
//
void mx_metashade_ramplr_color4(vec4 valuel, vec4 valuer, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valuel, valuer, clamp(texcoord.x, 0.0, 1.0));
}

// A left-to-right bilinear value ramp.
//
void mx_metashade_ramplr_vector2(vec2 valuel, vec2 valuer, vec2 texcoord, out vec2 out_)
{
	out_ = mix(valuel, valuer, clamp(texcoord.x, 0.0, 1.0));
}

// A left-to-right bilinear value ramp.
//
void mx_metashade_ramplr_vector3(vec3 valuel, vec3 valuer, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valuel, valuer, clamp(texcoord.x, 0.0, 1.0));
}

// A left-to-right bilinear value ramp.
//
void mx_metashade_ramplr_vector4(vec4 valuel, vec4 valuer, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valuel, valuer, clamp(texcoord.x, 0.0, 1.0));
}

// A top-to-bottom bilinear value ramp.
//
void mx_metashade_ramptb_float(float valuet, float valueb, vec2 texcoord, out float out_)
{
	out_ = mix(valueb, valuet, clamp(texcoord.y, 0.0, 1.0));
}

// A top-to-bottom bilinear value ramp.
//
void mx_metashade_ramptb_color3(vec3 valuet, vec3 valueb, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valueb, valuet, clamp(texcoord.y, 0.0, 1.0));
}

// A top-to-bottom bilinear value ramp.
//
void mx_metashade_ramptb_color4(vec4 valuet, vec4 valueb, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valueb, valuet, clamp(texcoord.y, 0.0, 1.0));
}

// A top-to-bottom bilinear value ramp.
//
void mx_metashade_ramptb_vector2(vec2 valuet, vec2 valueb, vec2 texcoord, out vec2 out_)
{
	out_ = mix(valueb, valuet, clamp(texcoord.y, 0.0, 1.0));
}

// A top-to-bottom bilinear value ramp.
//
void mx_metashade_ramptb_vector3(vec3 valuet, vec3 valueb, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valueb, valuet, clamp(texcoord.y, 0.0, 1.0));
}

// A top-to-bottom bilinear value ramp.
//
void mx_metashade_ramptb_vector4(vec4 valuet, vec4 valueb, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valueb, valuet, clamp(texcoord.y, 0.0, 1.0));
}

// A left-right split matte, split at a specified u value.
//
void mx_metashade_splitlr_float(float valuel, float valuer, float center, vec2 texcoord, out float out_)
{
	out_ = mix(valuel, valuer, _mx_metashade_aastep(center, texcoord.x));
}

// A left-right split matte, split at a specified u value.
//
void mx_metashade_splitlr_color3(vec3 valuel, vec3 valuer, float center, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valuel, valuer, _mx_metashade_aastep(center, texcoord.x));
}

// A left-right split matte, split at a specified u value.
//
void mx_metashade_splitlr_color4(vec4 valuel, vec4 valuer, float center, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valuel, valuer, _mx_metashade_aastep(center, texcoord.x));
}

// A left-right split matte, split at a specified u value.
//
void mx_metashade_splitlr_vector2(vec2 valuel, vec2 valuer, float center, vec2 texcoord, out vec2 out_)
{
	out_ = mix(valuel, valuer, _mx_metashade_aastep(center, texcoord.x));
}

// A left-right split matte, split at a specified u value.
//
void mx_metashade_splitlr_vector3(vec3 valuel, vec3 valuer, float center, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valuel, valuer, _mx_metashade_aastep(center, texcoord.x));
}

// A left-right split matte, split at a specified u value.
//
void mx_metashade_splitlr_vector4(vec4 valuel, vec4 valuer, float center, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valuel, valuer, _mx_metashade_aastep(center, texcoord.x));
}

// A top-bottom split matte, split at a specified v value.
//
void mx_metashade_splittb_float(float valuet, float valueb, float center, vec2 texcoord, out float out_)
{
	out_ = mix(valueb, valuet, _mx_metashade_aastep(center, texcoord.y));
}

// A top-bottom split matte, split at a specified v value.
//
void mx_metashade_splittb_color3(vec3 valuet, vec3 valueb, float center, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valueb, valuet, _mx_metashade_aastep(center, texcoord.y));
}

// A top-bottom split matte, split at a specified v value.
//
void mx_metashade_splittb_color4(vec4 valuet, vec4 valueb, float center, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valueb, valuet, _mx_metashade_aastep(center, texcoord.y));
}

// A top-bottom split matte, split at a specified v value.
//
void mx_metashade_splittb_vector2(vec2 valuet, vec2 valueb, float center, vec2 texcoord, out vec2 out_)
{
	out_ = mix(valueb, valuet, _mx_metashade_aastep(center, texcoord.y));
}

// A top-bottom split matte, split at a specified v value.
//
void mx_metashade_splittb_vector3(vec3 valuet, vec3 valueb, float center, vec2 texcoord, out vec3 out_)
{
	out_ = mix(valueb, valuet, _mx_metashade_aastep(center, texcoord.y));
}

// A top-bottom split matte, split at a specified v value.
//
void mx_metashade_splittb_vector4(vec4 valuet, vec4 valueb, float center, vec2 texcoord, out vec4 out_)
{
	out_ = mix(valueb, valuet, _mx_metashade_aastep(center, texcoord.y));
}

// "Fast Random Rotation Matrices" by James Arvo, Graphics Gems 3, p. 117.
//
vec3 _mx_metashade_rotate_flake(vec3 p, vec3 i)
{
	float theta = 6.283185307179586 * i.x;
	float phi = 6.283185307179586 * i.y;
	float z = i.z * 2.0;
	float r = sqrt(z);
	float vx = sin(phi) * r;
	float vy = cos(phi) * r;
	float vz = sqrt(2.0 - z);
	float s_theta = sin(theta);
	float c_theta = cos(theta);
	float sx = (vx * c_theta) - (vy * s_theta);
	float sy = (vx * s_theta) + (vy * c_theta);
	return vec3(((((vx * sx) - c_theta) * p.x) + (((vy * sx) + s_theta) * p.y)) + ((vz * sx) * p.z), ((((vx * sy) - s_theta) * p.x) + (((vy * sy) - c_theta) * p.y)) + ((vz * sy) * p.z), (((vx * vz) * p.x) + ((vy * vz) * p.y)) + ((1.0 - z) * p.z));
}

// Compute a flake probability for a given flake coverage density x.
//
float _mx_metashade_flake_density_to_probability(float x)
{
	float xx = x * x;
	float num = (-26.19771808 * xx) + (26.39663835 * x);
	float den = ((((85.53857017 * xx) * x) + (-102.35069432 * xx)) + (-101.42634862 * x)) + 118.45082288;
	return num / den;
}

// 3D procedural flake pattern core shared by flake2d and flake3d.
//
void _mx_metashade_flake(float size, float roughness, float coverage, vec3 position, vec3 normal_, vec3 tangent, vec3 bitangent, out int id, out float rand, out float presence, out vec3 flakenormal)
{
	float probability = _mx_metashade_flake_density_to_probability(clamp(coverage, 0.0, 1.0));
	float flake_diameter = 1.5 / sqrt(3.0);
	vec3 scaled_pos = position / vec3(size);
	vec3 base_pos = floor(scaled_pos);
	float flake_priority = 0.0;
	vec3 flake_cell = vec3(0.0);
	for (int i = -1; i < 2; i += 1)
	{
		for (int j = -1; j < 2; j += 1)
		{
			for (int k = -1; k < 2; k += 1)
			{
				vec3 cell_pos = base_pos + vec3(float(i), float(j), float(k));
				vec3 pp = (scaled_pos - cell_pos) - vec3(0.5);
				if (dot(pp, pp) < ((flake_diameter * flake_diameter) * 3.0))
				{
					float cell_prob = mx_cell_noise_float(cell_pos);
					if (cell_prob <= probability)
					{
						float priority = mx_cell_noise_float(vec4(cell_pos, 3.0));
						if (priority >= flake_priority)
						{
							vec3 rot = mx_cell_noise_vec3(cell_pos);
							pp = _mx_metashade_rotate_flake(pp, rot);
							if (abs(pp.x) <= flake_diameter)
							{
								if (abs(pp.y) <= flake_diameter)
								{
									if (abs(pp.z) <= flake_diameter)
									{
										flake_priority = priority;
										flake_cell = cell_pos;
									}
								}
							}
						}
					}
				}
			}
		}
	}
	if (flake_priority <= 0.0)
	{
		id = 0;
		rand = 0.0;
		presence = 0.0;
		flakenormal = normal_;
		return;
	}
	vec3 flake_noise = mx_cell_noise_vec3(vec4(flake_cell, 2.0));
	float xi0 = flake_noise.x;
	float xi1 = flake_noise.y;
	rand = flake_noise.z;
	id = int(rand * 16777215.0);
	presence = flake_priority;
	float phi = 6.283185307179586 * xi0;
	float tan_theta = ((roughness * roughness) * sqrt(xi1)) / sqrt(1.0 - xi1);
	float sin_theta = tan_theta / sqrt(1.0 + (tan_theta * tan_theta));
	float cos_theta = sqrt(1.0 - (sin_theta * sin_theta));
	flakenormal = normalize((((tangent * cos(phi)) * sin_theta) + ((bitangent * sin(phi)) * sin_theta)) + (normal_ * cos_theta));
}

// 2D flake pattern generator.
//
void mx_metashade_flake2d(float size, float roughness, float coverage, vec2 texcoord, vec3 normal_, vec3 tangent, vec3 bitangent, out int id, out float rand, out float presence, out vec3 flakenormal)
{
	vec3 position = vec3(texcoord.x, texcoord.y, 0.0);
	_mx_metashade_flake(size, roughness, coverage, position, normal_, tangent, bitangent, id, rand, presence, flakenormal);
}

// 3D flake pattern generator.
//
void mx_metashade_flake3d(float size, float roughness, float coverage, vec3 position, vec3 normal_, vec3 tangent, vec3 bitangent, out int id, out float rand, out float presence, out vec3 flakenormal)
{
	_mx_metashade_flake(size, roughness, coverage, position, normal_, tangent, bitangent, id, rand, presence, flakenormal);
}

