// 2D Gabor noise matching OSL's unfiltered noise("gabor", x, y, ...).
// 
// Args:
// texcoord: 2D input coordinates
// anisotropic: 0 for isotropic, 1 for anisotropic, 2 for hybrid
// direction: Anisotropy direction vector
// bandwidth: Spectral bandwidth in octaves (clamped to [0.01, 100])
// impulses: Average impulses per kernel (clamped to [1, 32])
//
float gabor2d(vec2 texcoord, int anisotropic, vec3 direction, float bandwidth, float impulses)
{
	vec3 p = vec3(texcoord.x, texcoord.y, 0.0);
	float bw = clamp(bandwidth, 0.01, 100.0);
	float two_to_bw = exp2(bw);
	float a = (2.0 * ((two_to_bw - 1.0) / (two_to_bw + 1.0))) * 2.128934;
	float radius = sqrt(-log(0.02) / 3.141592653589793) / a;
	float radius2 = radius * radius;
	float radius3 = radius2 * radius;
	float radius_inv = 1.0 / radius;
	float clamped_impulses = clamp(impulses, 1.0, 32.0);
	float lambda_ = clamped_impulses / (radius3 * 4.188779732810879);
	float sqrt_lambda_inv = 1.0 / sqrt(lambda_);
	float poisson_g = exp(-(lambda_ * radius3));
	float neg_pi_a2 = -3.141592653589793 * (a * a);
	vec3 x_g = p * radius_inv;
	vec3 floor_x_g = floor(x_g);
	vec3 x_c = x_g - floor_x_g;
	float sum = 0.0;
	for (int k = -1; k < 2; k += 1)
	{
		for (int j = -1; j < 2; j += 1)
		{
			for (int i = -1; i < 2; i += 1)
			{
				vec3 c = vec3(float(i), float(j), float(k));
				vec3 c_i = floor_x_g + c;
				vec3 x_c_i = x_c - c;
				uvec3 c_i_u = uvec3(ivec3(floor(c_i)));
				uint hash_a = 3735928588u + c_i_u.x;
				uint hash_b = 3735928588u + c_i_u.y;
				uint hash_c = 3735928588u + c_i_u.z;
				hash_a -= hash_c;
				hash_a ^= (hash_c << 4u) | (hash_c >> 28u);
				hash_c += hash_b;
				hash_b -= hash_a;
				hash_b ^= (hash_a << 6u) | (hash_a >> 26u);
				hash_a += hash_c;
				hash_c -= hash_b;
				hash_c ^= (hash_b << 8u) | (hash_b >> 24u);
				hash_b += hash_a;
				hash_a -= hash_c;
				hash_a ^= (hash_c << 16u) | (hash_c >> 16u);
				hash_c += hash_b;
				hash_b -= hash_a;
				hash_b ^= (hash_a << 19u) | (hash_a >> 13u);
				hash_a += hash_c;
				hash_c -= hash_b;
				hash_c ^= (hash_b << 4u) | (hash_b >> 28u);
				hash_b += hash_a;
				hash_c ^= hash_b;
				hash_c -= (hash_b << 14u) | (hash_b >> 18u);
				hash_a ^= hash_c;
				hash_a -= (hash_c << 11u) | (hash_c >> 21u);
				hash_b ^= hash_a;
				hash_b -= (hash_a << 25u) | (hash_a >> 7u);
				hash_c ^= hash_b;
				hash_c -= (hash_b << 16u) | (hash_b >> 16u);
				hash_a ^= hash_c;
				hash_a -= (hash_c << 4u) | (hash_c >> 28u);
				hash_b ^= hash_a;
				hash_b -= (hash_a << 14u) | (hash_a >> 18u);
				hash_c ^= hash_b;
				hash_c -= (hash_b << 24u) | (hash_b >> 8u);
				uint rng_seed = hash_c;
				if (rng_seed == 0u)
				{
					rng_seed = 1u;
				}
				int n_impulses = 0;
				rng_seed *= 3039177861u;
				float poisson_t = float(rng_seed) / 4294967296.0;
				while (poisson_t > poisson_g)
				{
					n_impulses += 1;
					rng_seed *= 3039177861u;
					poisson_t *= float(rng_seed) / 4294967296.0;
				}
				for (int impulse_idx = 0; impulse_idx < n_impulses; impulse_idx += 1)
				{
					rng_seed *= 3039177861u;
					float z_rng = float(rng_seed) / 4294967296.0;
					rng_seed *= 3039177861u;
					float y_rng = float(rng_seed) / 4294967296.0;
					rng_seed *= 3039177861u;
					float x_rng = float(rng_seed) / 4294967296.0;
					vec3 x_i_c = vec3(x_rng, y_rng, z_rng);
					vec3 x_k_i = radius * (x_c_i - x_i_c);
					vec3 omega = vec3(0.0);
					if (anisotropic == 1)
					{
						omega = direction;
					}
					else
					{
						if (anisotropic == 0)
						{
							rng_seed *= 3039177861u;
							float omega_t = (float(rng_seed) / 4294967296.0) * 6.283185307179586;
							rng_seed *= 3039177861u;
							float cos_omega_p = ((float(rng_seed) / 4294967296.0) * 2.0) - 1.0;
							float sin_omega_p = sqrt(max(1.0 - (cos_omega_p * cos_omega_p), 0.0));
							omega = normalize(vec3(cos(omega_t) * sin_omega_p, sin(omega_t) * sin_omega_p, cos_omega_p));
						}
						else
						{
							float omega_r = length(direction);
							rng_seed *= 3039177861u;
							float omega_t = (float(rng_seed) / 4294967296.0) * 6.283185307179586;
							omega = omega_r * vec3(cos(omega_t), sin(omega_t), 0.0);
						}
					}
					rng_seed *= 3039177861u;
					float phi = (float(rng_seed) / 4294967296.0) * 6.283185307179586;
					float dist2 = dot(x_k_i, x_k_i);
					if (dist2 < radius2)
					{
						float g = exp(neg_pi_a2 * dist2);
						float h = cos((dot(omega, x_k_i) * 6.283185307179586) + phi);
						sum += g * h;
					}
				}
			}
		}
	}
	float result = sum * sqrt_lambda_inv;
	float gabor_variance = 1.0 / (5.656854249492381 * ((a * a) * a));
	float scale = (1.0 / (3.0 * sqrt(gabor_variance))) * 0.5;
	return result * scale;
}

void mx_gabor2d_float(vec2 texcoord, int anisotropic, vec3 direction, float bandwidth, float impulses, out float out_)
{
	out_ = gabor2d(texcoord, anisotropic, direction, bandwidth, impulses);
}

// 3D Gabor noise matching OSL's unfiltered noise("gabor", point, ...).
// 
// Args:
// position: 3D input position
// anisotropic: 0 for isotropic, 1 for anisotropic, 2 for hybrid
// direction: Anisotropy direction vector
// bandwidth: Spectral bandwidth in octaves (clamped to [0.01, 100])
// impulses: Average impulses per kernel (clamped to [1, 32])
//
float gabor3d(vec3 position, int anisotropic, vec3 direction, float bandwidth, float impulses)
{
	float bw = clamp(bandwidth, 0.01, 100.0);
	float two_to_bw = exp2(bw);
	float a = (2.0 * ((two_to_bw - 1.0) / (two_to_bw + 1.0))) * 2.128934;
	float radius = sqrt(-log(0.02) / 3.141592653589793) / a;
	float radius2 = radius * radius;
	float radius3 = radius2 * radius;
	float radius_inv = 1.0 / radius;
	float clamped_impulses = clamp(impulses, 1.0, 32.0);
	float lambda_ = clamped_impulses / (radius3 * 4.188779732810879);
	float sqrt_lambda_inv = 1.0 / sqrt(lambda_);
	float poisson_g = exp(-(lambda_ * radius3));
	float neg_pi_a2 = -3.141592653589793 * (a * a);
	vec3 x_g = position * radius_inv;
	vec3 floor_x_g = floor(x_g);
	vec3 x_c = x_g - floor_x_g;
	float sum = 0.0;
	for (int k = -1; k < 2; k += 1)
	{
		for (int j = -1; j < 2; j += 1)
		{
			for (int i = -1; i < 2; i += 1)
			{
				vec3 c = vec3(float(i), float(j), float(k));
				vec3 c_i = floor_x_g + c;
				vec3 x_c_i = x_c - c;
				uvec3 c_i_u = uvec3(ivec3(floor(c_i)));
				uint hash_a = 3735928588u + c_i_u.x;
				uint hash_b = 3735928588u + c_i_u.y;
				uint hash_c = 3735928588u + c_i_u.z;
				hash_a -= hash_c;
				hash_a ^= (hash_c << 4u) | (hash_c >> 28u);
				hash_c += hash_b;
				hash_b -= hash_a;
				hash_b ^= (hash_a << 6u) | (hash_a >> 26u);
				hash_a += hash_c;
				hash_c -= hash_b;
				hash_c ^= (hash_b << 8u) | (hash_b >> 24u);
				hash_b += hash_a;
				hash_a -= hash_c;
				hash_a ^= (hash_c << 16u) | (hash_c >> 16u);
				hash_c += hash_b;
				hash_b -= hash_a;
				hash_b ^= (hash_a << 19u) | (hash_a >> 13u);
				hash_a += hash_c;
				hash_c -= hash_b;
				hash_c ^= (hash_b << 4u) | (hash_b >> 28u);
				hash_b += hash_a;
				hash_c ^= hash_b;
				hash_c -= (hash_b << 14u) | (hash_b >> 18u);
				hash_a ^= hash_c;
				hash_a -= (hash_c << 11u) | (hash_c >> 21u);
				hash_b ^= hash_a;
				hash_b -= (hash_a << 25u) | (hash_a >> 7u);
				hash_c ^= hash_b;
				hash_c -= (hash_b << 16u) | (hash_b >> 16u);
				hash_a ^= hash_c;
				hash_a -= (hash_c << 4u) | (hash_c >> 28u);
				hash_b ^= hash_a;
				hash_b -= (hash_a << 14u) | (hash_a >> 18u);
				hash_c ^= hash_b;
				hash_c -= (hash_b << 24u) | (hash_b >> 8u);
				uint rng_seed = hash_c;
				if (rng_seed == 0u)
				{
					rng_seed = 1u;
				}
				int n_impulses = 0;
				rng_seed *= 3039177861u;
				float poisson_t = float(rng_seed) / 4294967296.0;
				while (poisson_t > poisson_g)
				{
					n_impulses += 1;
					rng_seed *= 3039177861u;
					poisson_t *= float(rng_seed) / 4294967296.0;
				}
				for (int impulse_idx = 0; impulse_idx < n_impulses; impulse_idx += 1)
				{
					rng_seed *= 3039177861u;
					float z_rng = float(rng_seed) / 4294967296.0;
					rng_seed *= 3039177861u;
					float y_rng = float(rng_seed) / 4294967296.0;
					rng_seed *= 3039177861u;
					float x_rng = float(rng_seed) / 4294967296.0;
					vec3 x_i_c = vec3(x_rng, y_rng, z_rng);
					vec3 x_k_i = radius * (x_c_i - x_i_c);
					vec3 omega = vec3(0.0);
					if (anisotropic == 1)
					{
						omega = direction;
					}
					else
					{
						if (anisotropic == 0)
						{
							rng_seed *= 3039177861u;
							float omega_t = (float(rng_seed) / 4294967296.0) * 6.283185307179586;
							rng_seed *= 3039177861u;
							float cos_omega_p = ((float(rng_seed) / 4294967296.0) * 2.0) - 1.0;
							float sin_omega_p = sqrt(max(1.0 - (cos_omega_p * cos_omega_p), 0.0));
							omega = normalize(vec3(cos(omega_t) * sin_omega_p, sin(omega_t) * sin_omega_p, cos_omega_p));
						}
						else
						{
							float omega_r = length(direction);
							rng_seed *= 3039177861u;
							float omega_t = (float(rng_seed) / 4294967296.0) * 6.283185307179586;
							omega = omega_r * vec3(cos(omega_t), sin(omega_t), 0.0);
						}
					}
					rng_seed *= 3039177861u;
					float phi = (float(rng_seed) / 4294967296.0) * 6.283185307179586;
					float dist2 = dot(x_k_i, x_k_i);
					if (dist2 < radius2)
					{
						float g = exp(neg_pi_a2 * dist2);
						float h = cos((dot(omega, x_k_i) * 6.283185307179586) + phi);
						sum += g * h;
					}
				}
			}
		}
	}
	float result = sum * sqrt_lambda_inv;
	float gabor_variance = 1.0 / (5.656854249492381 * ((a * a) * a));
	float scale = (1.0 / (3.0 * sqrt(gabor_variance))) * 0.5;
	return result * scale;
}

void mx_gabor3d_float(vec3 position, int anisotropic, vec3 direction, float bandwidth, float impulses, out float out_)
{
	out_ = gabor3d(position, anisotropic, direction, bandwidth, impulses);
}

