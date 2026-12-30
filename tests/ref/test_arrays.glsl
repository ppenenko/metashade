#version 450
vec4 _func()
{
	vec4 arr[2];
	arr[0] = vec4(1.0);
	arr[1] = vec4(0.0);
	vec4 f4A = arr[0] + arr[1];
	return f4A;
}

void main()
{
}

