#version 450
// Squared Euclidean (L2^2) distance between two 3D points.
// 
// Avoids the square root when only distance ordering or comparisons are
// needed, such as nearest-feature selection in 3D Worley/Voronoi noise.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// 
// Returns:
// Squared Euclidean distance
// ``(a.x - b.x)^2 + (a.y - b.y)^2 + (a.z - b.z)^2``
//
float distance_euclidean_sq_3d(vec3 a, vec3 b)
{
	vec3 d = a - b;
	return dot(d, d);
}

void main()
{
}

