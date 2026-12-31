#version 450
// Apply a Lift / Gamma / Gain color modifier: lift + pow(max(rgb, 0), gamma) * gain.
// 
// Faithful to Autodesk 3ds Max LiftGammaGain.osl by Zap Andersson.
// Negative input channels are clamped to 0.0 before pow() for well-defined
// behavior across HLSL, GLSL, and OSL.
// 
// Args:
// rgb: Input color
// lift: Additive shadow offset (black level)
// gamma: Power exponent applied to input channels
// gain: Multiplicative highlight scale (white level)
// 
// Returns:
// Graded RGB color
//
vec3 lift_gamma_gain(vec3 rgb, float lift, float gamma, float gain)
{
	return vec3(lift) + (pow(max(rgb, vec3(0.0)), vec3(gamma)) * gain);
}

// Remap an input color across Shadows, Midtones, and Highlights.
// 
// Faithful to Autodesk 3ds Max TriTone.osl by Zap Andersson. Each channel
// interpolates linearly from shadows to midtones on [0, midtone_lum] and
// from midtones to highlights on [midtone_lum, 1].
// 
// Args:
// rgb: Input color
// shadows: Output color for input values at or below 0.0
// midtones: Output color at midtone_lum
// highlights: Output color for input values at or above 1.0
// midtone_lum: Pivot value in (0, 1) where midtones apply
// 
// Returns:
// Tri-tone graded RGB color
//
vec3 tri_tone(vec3 rgb, vec3 shadows, vec3 midtones, vec3 highlights, float midtone_lum)
{
	float mid = clamp(midtone_lum, 1e-06, 0.999999);
	vec3 below = clamp(rgb / mid, 0.0, 1.0);
	vec3 above = clamp((rgb - vec3(mid)) / (1.0 - mid), 0.0, 1.0);
	return mix(shadows, mix(midtones, highlights, above), below);
}

void main()
{
}

