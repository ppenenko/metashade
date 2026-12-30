#version 450
float test_reverse_ops_precedence(float a, float b, vec3 v1, vec3 v2)
{
	float r1 = 1.0 - (a + b);
	float r2 = 1.0 - (a - b);
	float r3 = 1.0 / (a * b);
	float r4 = 1.0 / (a / b);
	float r5 = 1.0 / (a + b);
	float r6 = 1.0 - (-a);
	float r7 = 1.0 - (-(a + b));
	float r8 = a - (-b);
	float r9 = 2.0 * (1.0 - a);
	float r10 = (1.0 - a) * (1.0 + b);
	vec3 vr1 = 1.0 - (v1 + v2);
	vec3 vr2 = 1.0 / (v1 * v2);
	vec3 vr3 = 1.0 - (-v1);
	vec3 vr4 = (a + b) - (v1 + v2);
	return ((((((((((((r1 + r2) + r3) + r4) + r5) + r6) + r7) + r8) + r9) + r10) + vr1.x) + vr2.x) + vr3.x) + vr4.x;
}

void main()
{
}

