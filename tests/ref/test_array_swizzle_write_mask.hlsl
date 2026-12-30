float4 array_swizzle(int idx)
{
	float4 arr[2] = {1.0.xxxx, 2.0.xxxx};
	float3 xyz = arr[0].xyz;
	float2 xy = arr[idx].xy;
	float w = arr[1].w;
	arr[0].xyz = 3.0.xxx;
	arr[idx].xy = arr[0].zw;
	arr[1].x = 4.0;
	arr[0].xyz += xyz;
	arr[idx].xy *= xy;
	arr[1].w -= w;
	float4 m[2][2];
	m[0][1] = 1.0.xxxx;
	m[0][1].xy = 2.0.xx;
	m[0][1].zw += 3.0.xx;
	float4 colors[2];
	colors[0] = 1.0.xxxx;
	colors[0].rgb = 0.5.xxx;
	colors[0].rgb += 0.25.xxx;
	return ((arr[0] + arr[1]) + m[0][1]) + float4(colors[0].rgb, 1.0);
}

void main()
{
}

