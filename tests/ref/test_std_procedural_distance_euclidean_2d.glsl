#version 450
// Euclidean (L2) distance between two 2D points.
// 
// Args:
// a: First 2D point
// b: Second 2D point
// 
// Returns:
// Euclidean distance ``sqrt((a.x - b.x)^2 + (a.y - b.y)^2)``
//
float distance_euclidean_2d(vec2 a, vec2 b)
{
	vec2 d = a - b;
	return sqrt(dot(d, d));
}

void main()
{
}

