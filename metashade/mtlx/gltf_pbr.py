# Copyright 2026 Pavlo Penenko
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Metashade reimplementation of the MaterialX glTF PBR surface shader.

Two-layer architecture:

1. A BSDF-outputting source-code node (``metashade_gltf_pbr_bsdf``) that
   receives ``ClosureData`` injection from the shader generator and
   calls pbrlib BSDFs (Oren-Nayar diffuse, dielectric transmission and
   clearcoat, generalized Schlick reflection and metal with thin-film
   iridescence, and Conty-Kulla sheen).

2. A thin nodegraph (``NG_metashade_gltf_pbr``) that wires the BSDF,
   emission, and glTF alpha-mode opacity to the stock ``surface``
   constructor, overriding ``ND_gltf_pbr_surfaceshader``.
"""

from __future__ import annotations

from dataclasses import dataclass

import MaterialX as mx

from metashade.mtlx.generate import GlslGeneratorContext
from metashade.mtlx.mtlx_reflection import acquire_function
from metashade.mtlx.dtypes import (
    mtlx_to_metashade_dtype,
    register_mtlx_closure_structs,
)

_FUNC_NAME_BASE = "mx_metashade_gltf_pbr"
_FUNC_NAME_TYPE = "_bsdf"
FUNC_NAME = _FUNC_NAME_BASE + _FUNC_NAME_TYPE
BSDF_CATEGORY = FUNC_NAME.removeprefix("mx_")
SURFACESHADER_FILENAME = f"{_FUNC_NAME_BASE}_surfaceshader.mtlx"

_ASWF_SURFACESHADER_NODEDEF = "ND_gltf_pbr_surfaceshader"
_NODEGRAPH_NAME = "NG_metashade_gltf_pbr"


@dataclass(frozen=True)
class InputMetadata:
    mtlx_type: str
    doc: str
    default_value: str = ""
    defaultgeomprop: str = ""


# ---------------------------------------------------------------------------
# Generated helper functions (emitted via sh.instantiate)
# ---------------------------------------------------------------------------

def _mx_metashade_gltf_pbr_rotate_tangent(
    sh, tangent: Float3, rotation: Float, axis: Float3,
) -> Float3:
    """Conditionally rotate a tangent vector by *rotation* radians.

    Uses Rodrigues' rotation formula matching MaterialX's ``rotate3d``
    sign convention (negating *rotation* to match glTF's
    ``anisotropy_rotation`` direction).  Private helper avoids
    duplicate-definition errors when the material's own nodegraph also
    uses ``rotate3d`` (see https://github.com/metashade/metashade/issues/230)
    or when combined with Standard Surface.
    """
    with sh.if_(rotation.abs() > 0.0):
        sh.axis_n = axis.normalize()
        sh.rad = -rotation
        sh.s = sh.rad.sin()
        sh.c = sh.rad.cos()
        sh.rotated = (
            tangent * sh.c
            + tangent.cross(sh.axis_n) * sh.s
            + sh.axis_n * sh.axis_n.dot(tangent) * (sh.Float(1.0) - sh.c)
        )
        sh.return_(sh.rotated.normalize())
    sh.return_(tangent)


def _read_aswf_inputs(aswf_lib_doc: mx.Document) -> dict[str, InputMetadata]:
    """Read the stock ``ND_gltf_pbr_surfaceshader`` input metadata."""
    aswf_surfaceshader = aswf_lib_doc.getNodeDef(_ASWF_SURFACESHADER_NODEDEF)
    if aswf_surfaceshader is None:
        raise RuntimeError(
            f"Could not find {_ASWF_SURFACESHADER_NODEDEF} in the ASWF libraries"
        )

    inputs: dict[str, InputMetadata] = {}
    for inp in aswf_surfaceshader.getActiveInputs():
        inputs[inp.getName()] = InputMetadata(
            mtlx_type=inp.getType(),
            doc=inp.getDocString(),
            default_value=inp.getValueString(),
            defaultgeomprop=inp.getAttribute("defaultgeomprop"),
        )
    return inputs


def _create_bsdf_function(sh, inputs: dict[str, InputMetadata]):
    params = {"closureData": sh.ClosureData}

    for name, metadata in inputs.items():
        if name not in _BSDF_INPUTS:
            continue

        dtype = mtlx_to_metashade_dtype(metadata.mtlx_type, sh)
        assert dtype is not None, (
            f"Unmappable type for {name}: {metadata.mtlx_type}"
        )
        params[name] = dtype

    params["bsdf"] = sh.InOut(sh.BSDF)
    return sh.function(FUNC_NAME)(**params)


def generate_bsdf(
    ctx: GlslGeneratorContext,
    aswf_lib_doc: mx.Document,
):
    """Generate the glTF PBR BSDF source-code node.

    Args:
        ctx: A production generator context (or any subclass such as
             ``GlslTestContext``).  Only the ``_sh`` generator and
             ``add_node_impl`` method are used.
        aswf_lib_doc: A MaterialX document with the standard library loaded.
    """
    sh = ctx._sh
    inputs = _read_aswf_inputs(aswf_lib_doc)

    register_mtlx_closure_structs(sh)
    _acquire_aswf_sourcecode_nodes(sh, aswf_lib_doc, _ASWF_IMPORTS)
    sh.instantiate(_mx_metashade_gltf_pbr_rotate_tangent)

    with _create_bsdf_function(sh, inputs):
        sh // ""
        sh // "Roughness (squared, with anisotropy)"
        sh.alpha_roughness = sh.roughness * sh.roughness
        sh.strength_2 = sh.anisotropy_strength * sh.anisotropy_strength
        sh.at = sh.strength_2.lerp(sh.alpha_roughness, sh.Float(1.0))
        sh.clamped_at = sh.at.clamp(0.00001, 1.0)
        sh.clamped_ab = sh.alpha_roughness.clamp(0.00001, 1.0)
        sh.roughness_uv = sh.Float2([sh.clamped_at, sh.clamped_ab])

        sh // ""
        sh // "Anisotropy tangent rotation"
        sh.selected_tangent = sh._mx_metashade_gltf_pbr_rotate_tangent(
            tangent=sh.tangent,
            rotation=sh.anisotropy_rotation,
            axis=sh.normal,
        )

        sh // ""
        sh // "Base layer: dielectric vs metal"
        sh.bsdf = sh.BSDF(response=sh.Float3(0), throughput=sh.Float3(1))

        sh // ""
        sh // "Dielectric branch"
        with sh.if_(sh.metallic < 1.0):
            sh // "Compute F0 and F90 of dielectric component"
            sh.ior_div = (sh.Float(1.0) - sh.ior) / (sh.Float(1.0) + sh.ior)
            sh.dielectric_f0_from_ior = sh.ior_div * sh.ior_div
            sh.dielectric_f0 = (
                (sh.specular_color * sh.dielectric_f0_from_ior)
                .min(sh.RgbF(1.0))
                * sh.specular
            )
            sh.dielectric_f90 = sh.RgbF(1.0) * sh.specular

            sh // ""
            sh // "Diffuse / transmission mix"
            sh.dielectric_base_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            with sh.if_(sh.transmission < 1.0):
                sh.mx_oren_nayar_diffuse_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color=sh.base_color,
                    roughness=0.0,
                    normal=sh.normal,
                    energy_compensation=False,
                    bsdf=sh.dielectric_base_bsdf,
                )
            with sh.if_(sh.transmission > 0.0):
                sh.transmission_bsdf = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_dielectric_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    tint=sh.base_color,
                    ior=sh.ior,
                    roughness=sh.roughness_uv,
                    retroreflective=False,
                    thinfilm_thickness=0.0,
                    thinfilm_ior=1.5,
                    normal=sh.normal,
                    tangent=sh.selected_tangent,
                    distribution=_DISTRIBUTION_GGX,
                    scatter_mode=_SCATTER_T,
                    bsdf=sh.transmission_bsdf,
                )
                sh.mx_mix_bsdf(
                    closureData=sh.closureData,
                    fg=sh.transmission_bsdf,
                    bg=sh.dielectric_base_bsdf,
                    mix=sh.transmission,
                    bsdf=sh.dielectric_base_bsdf,
                )

            sh // ""
            sh // "Dielectric reflection (with optional thin-film iridescence)"
            sh.reflection_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            with sh.if_(sh.iridescence < 1.0):
                sh.mx_generalized_schlick_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color0=sh.dielectric_f0,
                    color82=sh.RgbF(1.0),
                    color90=sh.dielectric_f90,
                    exponent=5.0,
                    roughness=sh.roughness_uv,
                    retroreflective=False,
                    thinfilm_thickness=0.0,
                    thinfilm_ior=1.5,
                    normal=sh.normal,
                    tangent=sh.selected_tangent,
                    distribution=_DISTRIBUTION_GGX,
                    scatter_mode=_SCATTER_R,
                    bsdf=sh.reflection_bsdf,
                )
            with sh.if_(sh.iridescence > 0.0):
                sh.tf_reflection_bsdf = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_generalized_schlick_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color0=sh.dielectric_f0,
                    color82=sh.RgbF(1.0),
                    color90=sh.dielectric_f90,
                    exponent=5.0,
                    roughness=sh.roughness_uv,
                    retroreflective=False,
                    thinfilm_thickness=sh.iridescence_thickness,
                    thinfilm_ior=sh.iridescence_ior,
                    normal=sh.normal,
                    tangent=sh.selected_tangent,
                    distribution=_DISTRIBUTION_GGX,
                    scatter_mode=_SCATTER_R,
                    bsdf=sh.tf_reflection_bsdf,
                )
                sh.mx_mix_bsdf(
                    closureData=sh.closureData,
                    fg=sh.tf_reflection_bsdf,
                    bg=sh.reflection_bsdf,
                    mix=sh.iridescence,
                    bsdf=sh.reflection_bsdf,
                )

            sh.mx_layer_bsdf(
                closureData=sh.closureData,
                top=sh.reflection_bsdf,
                base=sh.dielectric_base_bsdf,
                bsdf=sh.bsdf,
            )

        sh // ""
        sh // "Metal branch (with optional thin-film iridescence)"
        with sh.if_(sh.metallic > 0.0):
            sh.metal_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            with sh.if_(sh.iridescence < 1.0):
                sh.mx_generalized_schlick_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color0=sh.base_color,
                    color82=sh.RgbF(1.0),
                    color90=sh.RgbF(1.0),
                    exponent=5.0,
                    roughness=sh.roughness_uv,
                    retroreflective=False,
                    thinfilm_thickness=0.0,
                    thinfilm_ior=1.5,
                    normal=sh.normal,
                    tangent=sh.selected_tangent,
                    distribution=_DISTRIBUTION_GGX,
                    scatter_mode=_SCATTER_R,
                    bsdf=sh.metal_bsdf,
                )
            with sh.if_(sh.iridescence > 0.0):
                sh.tf_metal_bsdf = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_generalized_schlick_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color0=sh.base_color,
                    color82=sh.RgbF(1.0),
                    color90=sh.RgbF(1.0),
                    exponent=5.0,
                    roughness=sh.roughness_uv,
                    retroreflective=False,
                    thinfilm_thickness=sh.iridescence_thickness,
                    thinfilm_ior=sh.iridescence_ior,
                    normal=sh.normal,
                    tangent=sh.selected_tangent,
                    distribution=_DISTRIBUTION_GGX,
                    scatter_mode=_SCATTER_R,
                    bsdf=sh.tf_metal_bsdf,
                )
                sh.mx_mix_bsdf(
                    closureData=sh.closureData,
                    fg=sh.tf_metal_bsdf,
                    bg=sh.metal_bsdf,
                    mix=sh.iridescence,
                    bsdf=sh.metal_bsdf,
                )

            sh.mx_mix_bsdf(
                closureData=sh.closureData,
                fg=sh.metal_bsdf,
                bg=sh.bsdf,
                mix=sh.metallic,
                bsdf=sh.bsdf,
            )

        sh // ""
        sh // "Sheen layer"
        with sh.block():
            sh.sheen_intensity = (
                sh.sheen_color.r.max(sh.sheen_color.g).max(sh.sheen_color.b)
            )
            with sh.if_(sh.sheen_intensity > 0.0):
                sh.sheen_roughness_sq = sh.sheen_roughness * sh.sheen_roughness
                sh.sheen_color_normalized = sh.sheen_color / sh.sheen_intensity
                sh.sheen_bsdf_out = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_sheen_bsdf(
                    closureData=sh.closureData,
                    weight=sh.sheen_intensity,
                    color=sh.sheen_color_normalized,
                    roughness=sh.sheen_roughness_sq,
                    normal=sh.normal,
                    mode=_SHEEN_MODE_CONTY_KULLA,
                    bsdf=sh.sheen_bsdf_out,
                )
                sh.mx_layer_bsdf(
                    closureData=sh.closureData,
                    top=sh.sheen_bsdf_out,
                    base=sh.bsdf,
                    bsdf=sh.bsdf,
                )

        sh // ""
        sh // "Clearcoat layer"
        with sh.if_(sh.clearcoat > 0.0):
            sh.clearcoat_roughness_uv = sh.Float2()
            sh.mx_roughness_anisotropy(
                roughness=sh.clearcoat_roughness,
                anisotropy=0.0,
                out_=sh.clearcoat_roughness_uv,
            )
            sh.clearcoat_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_dielectric_bsdf(
                closureData=sh.closureData,
                weight=sh.clearcoat,
                tint=sh.RgbF(1.0),
                ior=1.5,
                roughness=sh.clearcoat_roughness_uv,
                retroreflective=False,
                thinfilm_thickness=0.0,
                thinfilm_ior=1.5,
                normal=sh.clearcoat_normal,
                tangent=sh.tangent,
                distribution=_DISTRIBUTION_GGX,
                scatter_mode=_SCATTER_R,
                bsdf=sh.clearcoat_bsdf,
            )
            sh.mx_layer_bsdf(
                closureData=sh.closureData,
                top=sh.clearcoat_bsdf,
                base=sh.bsdf,
                bsdf=sh.bsdf,
            )

    ctx.add_node_impl(
        func_name=FUNC_NAME,
        mx_doc_string="Metashade glTF PBR BSDF",
        input_metadata=inputs,
    )


def generate_surfaceshader_nodegraph(
    aswf_lib_doc: mx.Document,
) -> mx.Document:
    """Build the surfaceshader nodegraph overriding ``ND_gltf_pbr_surfaceshader``.

    Wires ``metashade_gltf_pbr_bsdf``, glTF emission (``emissive`` *
    ``emissive_strength``), and glTF alpha-mode opacity (OPAQUE / MASK /
    BLEND) into the stock ``surface`` constructor.

    Returns a :class:`mx.Document` ready to be written with
    :func:`mx.writeToXmlFile`.
    """
    inputs = _read_aswf_inputs(aswf_lib_doc)
    doc = mx.createDocument()

    nodegraph = doc.addNodeGraph(_NODEGRAPH_NAME)
    nodegraph.setNodeDefString(_ASWF_SURFACESHADER_NODEDEF)

    bsdf_node = nodegraph.addNode(BSDF_CATEGORY, "gltf_pbr_bsdf", "BSDF")
    for name, metadata in inputs.items():
        if name in _BSDF_INPUTS:
            bsdf_node.addInput(name, metadata.mtlx_type).setInterfaceName(name)

    # Emission
    emission_color = nodegraph.addNode("multiply", "emission_color", "color3")
    emission_color.addInput("in1", "color3").setInterfaceName("emissive")
    emission_color.addInput("in2", "float").setInterfaceName(
        "emissive_strength"
    )

    emission_edf = nodegraph.addNode("uniform_edf", "emission_edf", "EDF")
    emission_edf.addInput("color", "color3").setNodeName("emission_color")

    # Alpha (OPAQUE=0, MASK=1, BLEND=2)
    opacity_mask_cutoff = nodegraph.addNode(
        "ifgreatereq", "opacity_mask_cutoff", "float"
    )
    opacity_mask_cutoff.addInput("value1", "float").setInterfaceName("alpha")
    opacity_mask_cutoff.addInput("value2", "float").setInterfaceName(
        "alpha_cutoff"
    )
    opacity_mask_cutoff.addInput("in1", "float").setValueString("1")
    opacity_mask_cutoff.addInput("in2", "float").setValueString("0")

    opacity_mask = nodegraph.addNode("ifequal", "opacity_mask", "float")
    opacity_mask.addInput("value1", "integer").setInterfaceName("alpha_mode")
    opacity_mask.addInput("value2", "integer").setValueString("1")
    opacity_mask.addInput("in1", "float").setNodeName("opacity_mask_cutoff")
    opacity_mask.addInput("in2", "float").setInterfaceName("alpha")

    opacity = nodegraph.addNode("ifequal", "opacity", "float")
    opacity.addInput("value1", "integer").setInterfaceName("alpha_mode")
    opacity.addInput("value2", "integer").setValueString("0")
    opacity.addInput("in1", "float").setValueString("1")
    opacity.addInput("in2", "float").setNodeName("opacity_mask")

    # Surface constructor
    surface = nodegraph.addNode("surface", "surface_ctor", "surfaceshader")
    surface.addInput("bsdf", "BSDF").setNodeName("gltf_pbr_bsdf")
    surface.addInput("edf", "EDF").setNodeName("emission_edf")
    surface.addInput("opacity", "float").setNodeName("opacity")

    nodegraph.addOutput("out", "surfaceshader").setNodeName("surface_ctor")

    return doc


# ---------------------------------------------------------------------------
# Codegen constants
# ---------------------------------------------------------------------------

# MaterialX GLSL enum constants (from mx_closure_type.glsl / pbrlib)
_SCATTER_R = 0
_SCATTER_T = 1
_DISTRIBUTION_GGX = 0
_SHEEN_MODE_CONTY_KULLA = 0

_ASWF_IMPORTS = frozenset({
    "roughness_anisotropy",
    "oren_nayar_diffuse_bsdf",
    "dielectric_bsdf",
    "generalized_schlick_bsdf",
    "sheen_bsdf",
    "layer_bsdf",
    "mix_bsdf",
})

_BSDF_INPUTS = frozenset({
    "base_color", "metallic", "roughness",
    "normal", "tangent",
    "transmission", "specular", "specular_color", "ior",
    "iridescence", "iridescence_ior", "iridescence_thickness",
    "sheen_color", "sheen_roughness",
    "clearcoat", "clearcoat_roughness", "clearcoat_normal",
    "anisotropy_strength", "anisotropy_rotation",
})


def _acquire_aswf_sourcecode_nodes(sh, aswf_lib_doc, node_names):
    """Resolve, include, and acquire pbrlib sourcecode nodes.

    Nodes are grouped by header file.  Both the ``#include`` directives
    and the function acquisitions within each header are emitted in
    sorted order for deterministic output.
    """
    all_impls = aswf_lib_doc.getImplementations()
    by_file: dict[str, list[tuple[str, object]]] = {}
    for name in node_names:
        impl = next(
            (i for i in all_impls
             if i.getNodeDefString().endswith(name)
             and i.getTarget() == "genglsl"),
            None,
        )
        assert impl is not None, (
            f"Could not find genglsl impl for {name}"
        )
        file_path = impl.getAttribute("file")
        by_file.setdefault(file_path, []).append((name, impl))

    for file_path in sorted(by_file):
        sh.include(file_path)
        for _, impl in sorted(by_file[file_path]):
            acquire_function(sh, impl)
