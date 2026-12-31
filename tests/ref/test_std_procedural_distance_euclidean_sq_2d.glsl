#version 450
// Squared Euclidean (L2^2) distance between two 2D points.
// 
// Avoids the square root when only distance ordering or comparisons are
// needed, such as nearest-feature selection in Worley/Voronoi noise.
// 
// Args:
// a: First 2D point
// b: Second 2D point
// 
// Returns:
// Squared Euclidean distance ``(a.x - b.x)^2 + (a.y - b.y)^2``
//
float distance_euclidean_sq_2d(vec2 a, vec2 b)
{
	vec2 d = a - b;
	return dot(d, d);
}

void main()
{
}

