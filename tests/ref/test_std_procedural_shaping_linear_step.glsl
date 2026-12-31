#version 450
// Linear ramp from 0 to 1 between edge0 and edge1, clamped to [0, 1].
// 
// Matches OSL ``stdosl.h`` ``linearstep`` semantics (named ``linear_step``
// to avoid redefining OSL's built-in ``linearstep``): handles both
// ``edge0 < edge1`` and inverted ``edge0 > edge1``, and falls back to
// ``step(edge0, x)`` when ``edge0 == edge1``.
// 
// Args:
// edge0: Lower (or starting) edge value where output reaches 0
// edge1: Upper (or ending) edge value where output reaches 1
// x: Input value
// 
// Returns:
// Clamped linear interpolation parameter in ``[0, 1]``
//
float linear_step(float edge0, float edge1, float x)
{
	if (edge0 != edge1)
	{
		return clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0);
	}
	return step(edge0, x);
}

void main()
{
}

