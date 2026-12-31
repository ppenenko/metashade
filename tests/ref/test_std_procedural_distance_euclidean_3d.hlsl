// Euclidean (L2) distance between two 3D points.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// 
// Returns:
// Euclidean distance
// ``sqrt((a.x - b.x)^2 + (a.y - b.y)^2 + (a.z - b.z)^2)``
//
float distance_euclidean_3d(float3 a, float3 b)
{
	float3 d = a - b;
	return sqrt(dot(d, d));
}

void main()
{
}

