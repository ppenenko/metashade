#version 450
// Clamped linear remap from [in_min, in_max] to [out_min, out_max].
// 
// Matches Houdini VEX ``fit`` and 3ds Max ``FloatRange.osl`` (clamped mode):
// clamps the normalized input parameter to ``[0, 1]`` before interpolating
// between ``out_min`` and ``out_max``. When ``in_min == in_max``, returns
// ``out_min`` for ``x < in_min`` and ``out_max`` for ``x >= in_min``.
// 
// Args:
// x: Input value
// in_min: Start of input range
// in_max: End of input range
// out_min: Start of output range
// out_max: End of output range
// 
// Returns:
// Remapped value clamped to the interval between ``out_min`` and
// ``out_max``
//
float remap(float x, float in_min, float in_max, float out_min, float out_max)
{
	if (in_min == in_max)
	{
		return mix(out_min, out_max, step(in_min, x));
	}
	float t = clamp((x - in_min) / (in_max - in_min), 0.0, 1.0);
	return mix(out_min, out_max, t);
}

void main()
{
}

