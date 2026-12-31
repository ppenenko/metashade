// Color of the Mandelbrot set of z^2 + c, centered on texcoord 0.5.
// 
// Points in the set are black, and escaping points cycle through a
// trigonometric palette with the number of iterations before they escape.
// 
// Args:
// texcoord: Point in the complex plane, before scaling
// center_x: Real coordinate at texcoord 0.5
// center_y: Imaginary coordinate at texcoord 0.5
// scale: Extent of the complex plane per unit of texcoord
// max_iterations: Maximum number of iterations of z^2 + c
// phase: Offset of the color palette
//
vec3 mandelbrot2d(vec2 texcoord, float center_x, float center_y, float scale, int max_iterations, float phase)
{
	float cx = ((texcoord.x - 0.5) * scale) + center_x;
	float cy = ((texcoord.y - 0.5) * scale) + center_y;
	float zx = 0.0;
	float zy = 0.0;
	float count = 0.0;
	for (int i = 0; i < max_iterations; i += 1)
	{
		if (((zx * zx) + (zy * zy)) < 4.0)
		{
			float next_zx = ((zx * zx) - (zy * zy)) + cx;
			zy = ((zx * zy) * 2.0) + cy;
			zx = next_zx;
			count += 1.0;
		}
	}
	if (((zx * zx) + (zy * zy)) < 4.0)
	{
		return vec3(0.0);
	}
	float hue = (count * 0.23) + phase;
	return vec3((sin(hue) * 0.5) + 0.5, (sin(hue + 2.09439) * 0.5) + 0.5, (sin(hue + 4.18879) * 0.5) + 0.5);
}

void mx_mandelbrot2d_color3(vec2 texcoord, float center_x, float center_y, float scale, int max_iterations, float phase, out vec3 out_)
{
	out_ = mandelbrot2d(texcoord, center_x, center_y, scale, max_iterations, phase);
}

