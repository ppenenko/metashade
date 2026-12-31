#version 450
// C2-continuous quintic Hermite interpolation between edge0 and edge1.
// 
// Uses Ken Perlin's improved fade polynomial ``6*t^5 - 15*t^4 + 10*t^3``
// (evaluated in Horner form ``t^3 * (t * (6*t - 15) + 10)``), whose first
// and second derivatives vanish at both endpoints. Falls back to
// ``step(edge0, x)`` when ``edge0 == edge1``.
// 
// Args:
// edge0: Lower (or starting) edge value where output reaches 0
// edge1: Upper (or ending) edge value where output reaches 1
// x: Input value
// 
// Returns:
// Quintic-smoothed value in ``[0, 1]``
//
float smoothstep_quintic(float edge0, float edge1, float x)
{
	if (edge0 == edge1)
	{
		return step(edge0, x);
	}
	float t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0);
	return ((t * t) * t) * ((t * ((t * 6.0) - 15.0)) + 10.0);
}

void main()
{
}

