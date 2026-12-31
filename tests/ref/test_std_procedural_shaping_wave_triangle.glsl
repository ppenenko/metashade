#version 450
// Periodic unit-period triangle wave in [0, 1].
// 
// Starts at ``0.0`` at integer ``x``, rises linearly to ``1.0`` at half
// integers, and falls linearly back to ``0.0`` at the next integer:
// ``1 - |2 * fract(x) - 1|``.
// 
// Args:
// x: Input phase (period 1)
// 
// Returns:
// Triangle wave value in ``[0, 1]``
//
float wave_triangle(float x)
{
	float t = x - floor(x);
	return 1.0 - abs((t * 2.0) - 1.0);
}

void main()
{
}

