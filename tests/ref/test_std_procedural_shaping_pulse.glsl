#version 450
// Hard rectangular pulse returning 1 on [edge0, edge1) and 0 elsewhere.
// 
// Evaluated as ``step(edge0, x) - step(edge1, x)``.
// 
// Args:
// edge0: Rising edge where pulse turns on
// edge1: Falling edge where pulse turns off (``edge1 >= edge0``)
// x: Input value
// 
// Returns:
// ``1.0`` when ``edge0 <= x < edge1``, ``0.0`` otherwise
//
float pulse(float edge0, float edge1, float x)
{
	return step(edge0, x) - step(edge1, x);
}

void main()
{
}

