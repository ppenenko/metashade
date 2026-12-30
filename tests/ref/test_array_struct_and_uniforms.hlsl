[[vk::binding(0, 0)]]
cbuffer cb : register(b0)
{
	float4 g_arr[2];
	float4 g_grid[2][2];
};

struct Palette
{
	float4 colors[2];
	float4 grid[2][2];
};

struct Entry
{
	float4 val;
	float weight;
};

void fill_palette(out Palette p)
{
	p.colors = g_arr;
	p.grid = g_grid;
	p.colors[0].xyz = 1.0.xxx;
	p.grid[1][0].xy += 0.5.xx;
}

float4 use_structs()
{
	Palette p = {{1.0.xxxx, 2.0.xxxx}, g_grid};
	Entry entries[2];
	entries[0].val = p.colors[0];
	entries[0].weight = 1.0;
	entries[0].weight += 0.5;
	entries[0].val.xyz += 0.25.xxx;
	entries[1] = entries[0];
	return (entries[1].val * entries[1].weight) + g_arr[1];
}

void main()
{
}

