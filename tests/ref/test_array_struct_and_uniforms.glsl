#version 450
layout (set = 0, binding = 0) uniform cb
{
	vec4 g_arr[2];
	vec4 g_grid[2][2];
};

struct Palette
{
	vec4 colors[2];
	vec4 grid[2][2];
};

struct Entry
{
	vec4 val;
	float weight;
};

void fill_palette(out Palette p)
{
	p.colors = g_arr;
	p.grid = g_grid;
	p.colors[0].xyz = vec3(1.0);
	p.grid[1][0].xy += vec2(0.5);
}

vec4 use_structs()
{
	Palette p = Palette(vec4[2](vec4(1.0), vec4(2.0)), g_grid);
	Entry entries[2];
	entries[0].val = p.colors[0];
	entries[0].weight = 1.0;
	entries[0].weight += 0.5;
	entries[0].val.xyz += vec3(0.25);
	entries[1] = entries[0];
	return (entries[1].val * entries[1].weight) + g_arr[1];
}

void main()
{
}

