#version 450
// Periodic unit-period sawtooth wave in [0, 1).
// 
// Ramps linearly from ``0.0`` to ``1.0`` over each unit interval:
// ``x - floor(x)``.
// 
// Args:
// x: Input phase (period 1)
// 
// Returns:
// Sawtooth wave value in ``[0, 1)``
//
float wave_sawtooth(float x)
{
	return x - floor(x);
}

void main()
{
}

