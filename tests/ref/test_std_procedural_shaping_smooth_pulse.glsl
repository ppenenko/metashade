#version 450
// Smooth trapezoidal pulse between [edge0, edge1] and [edge2, edge3].
// 
// Rises smoothly over ``[edge0, edge1]`` and falls over ``[edge2, edge3]``,
// evaluated as ``smoothstep(edge0, edge1, x) - smoothstep(edge2, edge3, x)``.
// 
// Args:
// edge0: Start of rising transition
// edge1: End of rising transition (plateau begins)
// edge2: Start of falling transition (plateau ends)
// edge3: End of falling transition
// x: Input value
// 
// Returns:
// Smooth window value in ``[0, 1]`` for
// ``edge0 <= edge1 <= edge2 <= edge3``
//
float smooth_pulse(float edge0, float edge1, float edge2, float edge3, float x)
{
	return smoothstep(edge0, edge1, x) - smoothstep(edge2, edge3, x);
}

void main()
{
}

