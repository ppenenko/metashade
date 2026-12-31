// 2D procedural halftone dot-grid pattern with rotation and soft edges.
// 
// Args:
// texcoord: 2D texture coordinates
// frequency: Number of halftone cells per unit of texcoord
// angle: Rotation angle of the dot grid in degrees
// dot_radius: Dot radius in cell units (0.5 fills the cell width)
// softness: Width of the smooth transition around the dot boundary
// dot_color: Foreground color of the dots
// background_color: Background color between the dots
//
vec3 halftone2d(vec2 texcoord, float frequency, float angle, float dot_radius, float softness, vec3 dot_color, vec3 background_color)
{
	float rad = radians(angle);
	float cos_a = cos(rad);
	float sin_a = sin(rad);
	float gx = ((texcoord.x * cos_a) - (texcoord.y * sin_a)) * frequency;
	float gy = ((texcoord.x * sin_a) + (texcoord.y * cos_a)) * frequency;
	float dx = (gx - floor(gx)) - 0.5;
	float dy = (gy - floor(gy)) - 0.5;
	float dist = sqrt((dx * dx) + (dy * dy));
	float half_soft = clamp(softness * 0.5, 1e-05, 0.5);
	float factor = smoothstep(dot_radius - half_soft, dot_radius + half_soft, dist);
	return mix(dot_color, background_color, factor);
}

void mx_halftone2d_color3(vec2 texcoord, float frequency, float angle, float dot_radius, float softness, vec3 dot_color, vec3 background_color, out vec3 out_)
{
	out_ = halftone2d(texcoord, frequency, angle, dot_radius, softness, dot_color, background_color);
}

