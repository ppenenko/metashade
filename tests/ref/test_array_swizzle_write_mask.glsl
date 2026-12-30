#version 450
vec4 array_swizzle(int idx)
{
	vec4 arr[2] = vec4[2](vec4(1.0), vec4(2.0));
	vec3 xyz = arr[0].xyz;
	vec2 xy = arr[idx].xy;
	float w = arr[1].w;
	arr[0].xyz = vec3(3.0);
	arr[idx].xy = arr[0].zw;
	arr[1].x = 4.0;
	arr[0].xyz += xyz;
	arr[idx].xy *= xy;
	arr[1].w -= w;
	vec4 m[2][2];
	m[0][1] = vec4(1.0);
	m[0][1].xy = vec2(2.0);
	m[0][1].zw += vec2(3.0);
	vec4 colors[2];
	colors[0] = vec4(1.0);
	colors[0].rgb = vec3(0.5);
	colors[0].rgb += vec3(0.25);
	return ((arr[0] + arr[1]) + m[0][1]) + vec4(colors[0].rgb, 1.0);
}

void main()
{
}

