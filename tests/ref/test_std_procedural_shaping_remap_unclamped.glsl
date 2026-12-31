#version 450
// Unclamped linear remap from [in_min, in_max] to [out_min, out_max].
// 
// Extrapolates linearly outside ``[in_min, in_max]`` (like Houdini VEX
// ``efit`` and MaterialX ``remap``). Returns ``out_min`` when
// ``in_min == in_max``.
// 
// Args:
// x: Input value
// in_min: Start of input range
// in_max: End of input range
// out_min: Start of output range
// out_max: End of output range
// 
// Returns:
// Linearly remapped (and possibly extrapolated) value
//
float remap_unclamped(float x, float in_min, float in_max, float out_min, float out_max)
{
	if (in_min == in_max)
	{
		return out_min;
	}
	float t = (x - in_min) / (in_max - in_min);
	return mix(out_min, out_max, t);
}

void main()
{
}

