#version 450
// Periodic unit-period square wave in {0, 1} with configurable duty cycle.
// 
// Returns ``1.0`` when ``x - floor(x) < duty`` and ``0.0`` otherwise,
// evaluated branchlessly as ``1.0 - step(duty, x - floor(x))``.
// 
// Args:
// x: Input phase (period 1)
// duty: High-state fraction per period in ``[0, 1]`` (default ``0.5``)
// 
// Returns:
// Square wave value (``1.0`` or ``0.0``)
//
float wave_square(float x, float duty)
{
	float t = x - floor(x);
	return 1.0 - step(duty, t);
}

void main()
{
}

