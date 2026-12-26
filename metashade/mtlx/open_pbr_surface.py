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
Metashade reimplementation of the MaterialX OpenPBR Surface BSDF.

Two-layer architecture:

1. A BSDF-outputting source-code node (``metashade_open_pbr_surface_bsdf``)
   that receives ``ClosureData`` injection from the shader generator and
   calls MaterialX pbrlib BSDFs and VDFs.

2. A thin nodegraph (``NG_metashade_open_pbr_surface``) overriding
   ``ND_open_pbr_surface_surfaceshader`` that wires the BSDF, coat-modulated
   emission EDF, opacity, and thin-walled flag to the stock ``surface``
   constructor.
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

_FUNC_NAME_BASE = "mx_metashade_open_pbr_surface"
_FUNC_NAME_TYPE = "_bsdf"
FUNC_NAME = _FUNC_NAME_BASE + _FUNC_NAME_TYPE
BSDF_CATEGORY = FUNC_NAME.removeprefix("mx_")

_ASWF_SURFACESHADER_NODEDEF = "ND_open_pbr_surface_surfaceshader"
_NODEGRAPH_NAME = "NG_metashade_open_pbr_surface"
SURFACESHADER_FILENAME = f"{_FUNC_NAME_BASE}_surfaceshader.mtlx"

# MaterialX GLSL enum constants (from pbrlib_defs.mtlx / pbrlib)
_SCATTER_R = 0
_SCATTER_T = 1
_DISTRIBUTION_GGX = 0
_SHEEN_MODE_ZELTNER = 1

_ASWF_IMPORTS = frozenset({
    "anisotropic_vdf",
    "dielectric_bsdf",
    "generalized_schlick_bsdf",
    "layer_bsdf",
    "layer_vdf",
    "mix_bsdf",
    "multiply_bsdfC",
    "oren_nayar_diffuse_bsdf",
    "sheen_bsdf",
    "subsurface_bsdf",
    "translucent_bsdf",
})

# Inputs consumed by the BSDF source-code node.  Excludes nodegraph-only
# inputs (emission_luminance, emission_color, geometry_opacity) and inputs
# unused by MaterialX's stock NG_open_pbr_surface_surfaceshader
# (transmission_dispersion_scale, transmission_dispersion_abbe_number).
_BSDF_INPUTS = frozenset({
    "base_weight", "base_color", "base_diffuse_roughness", "base_metalness",
    "specular_weight", "specular_color", "specular_roughness",
    "specular_ior", "specular_roughness_anisotropy",
    "transmission_weight", "transmission_color", "transmission_depth",
    "transmission_scatter", "transmission_scatter_anisotropy",
    "subsurface_weight", "subsurface_color", "subsurface_radius",
    "subsurface_radius_scale", "subsurface_scatter_anisotropy",
    "fuzz_weight", "fuzz_color", "fuzz_roughness",
    "coat_weight", "coat_color", "coat_roughness",
    "coat_roughness_anisotropy", "coat_ior", "coat_darkening",
    "thin_film_weight", "thin_film_thickness", "thin_film_ior",
    "geometry_thin_walled", "geometry_normal", "geometry_coat_normal",
    "geometry_tangent", "geometry_coat_tangent",
})


@dataclass(frozen=True)
class InputMetadata:
    mtlx_type: str
    doc: str
    default_value: str = ""
    defaultgeomprop: str = ""


# ---------------------------------------------------------------------------
# Generated helper functions (emitted via sh.instantiate)
# ---------------------------------------------------------------------------

def _mx_metashade_open_pbr_anisotropy(
    sh, roughness: Float, anisotropy: Float,
) -> Float2:
    """Compute anisotropic surface roughness per the OpenPBR specification."""
    sh.aniso_invert = sh.Float(1.0) - anisotropy
    sh.denom = sh.aniso_invert * sh.aniso_invert + 1.0
    sh.rough_sq = roughness * roughness
    sh.alpha_x = sh.rough_sq * (sh.Float(2.0) / sh.denom).sqrt()
    sh.alpha_y = sh.aniso_invert * sh.alpha_x
    sh.return_(sh.Float2([sh.alpha_x, sh.alpha_y]))


def _load_aswf_inputs(aswf_lib_doc: mx.Document) -> dict[str, InputMetadata]:
    """Read active input metadata from stock ``ND_open_pbr_surface_surfaceshader``."""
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


def _acquire_aswf_sourcecode_nodes(sh, aswf_lib_doc, node_names):
    """Resolve, include, and acquire pbrlib sourcecode nodes.

    Nodes are grouped by header file.  Both the ``#include`` directives
    and the function acquisitions within each header are emitted in
    sorted order for deterministic output.
    """
    all_impls = aswf_lib_doc.getImplementations()
    by_file: dict[str, list[tuple[str, object]]] = {}
    for name in node_names:
        expected_nodedef = f"ND_{name}"
        impl = next(
            (i for i in all_impls
             if i.getNodeDefString() == expected_nodedef
             and i.getTarget() == "genglsl"),
            None,
        )
        assert impl is not None, (
            f"Could not find genglsl impl for {expected_nodedef}"
        )
        file_path = impl.getAttribute("file")
        by_file.setdefault(file_path, []).append((name, impl))

    for file_path in sorted(by_file):
        sh.include(file_path)
        for _, impl in sorted(by_file[file_path]):
            acquire_function(sh, impl)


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
) -> None:
    """Generate the OpenPBR Surface BSDF source-code node.

    Args:
        ctx: A production generator context (or any subclass such as
             ``GlslTestContext``).  Only the ``_sh`` generator and
             ``add_node_impl`` method are used.
        aswf_lib_doc: A MaterialX document with the standard library loaded.
    """
    sh = ctx._sh
    inputs = _load_aswf_inputs(aswf_lib_doc)

    register_mtlx_closure_structs(sh)
    _acquire_aswf_sourcecode_nodes(sh, aswf_lib_doc, _ASWF_IMPORTS)
    sh.instantiate(_mx_metashade_open_pbr_anisotropy)

    with _create_bsdf_function(sh, inputs):
        sh // ""
        sh // "Roughening due to coat"
        sh.main_roughness = sh.Float2()
        with sh.block():
            sh.coat_roughness_to_power_4 = sh.coat_roughness.pow(4.0)
            sh.specular_roughness_to_power_4 = sh.specular_roughness.pow(4.0)
            sh.coat_affected_specular_roughness = (
                (sh.coat_roughness_to_power_4 * 2.0
                 + sh.specular_roughness_to_power_4)
                .min(1.0)
                .pow(0.25)
            )
            sh.effective_specular_roughness = sh.coat_weight.lerp(
                sh.specular_roughness, sh.coat_affected_specular_roughness,
            )
            sh.main_roughness = sh._mx_metashade_open_pbr_anisotropy(
                roughness=sh.effective_specular_roughness,
                anisotropy=sh.specular_roughness_anisotropy,
            )

        sh // ""
        sh // "Diffuse BSDF (Oren-Nayar with EON energy compensation)"
        with sh.block():
            sh.base_color_nonnegative = sh.base_color.max(0.0)
            sh.diffuse_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_oren_nayar_diffuse_bsdf(
                closureData=sh.closureData,
                weight=sh.base_weight,
                color=sh.base_color_nonnegative,
                roughness=sh.base_diffuse_roughness,
                normal=sh.geometry_normal,
                energy_compensation=True,
                bsdf=sh.diffuse_bsdf,
            )
            sh.bsdf = sh.diffuse_bsdf

        sh // ""
        sh // "Subsurface scattering (opaque dielectric base)"
        with sh.block():
            sh.subsurface_color_nonnegative = sh.subsurface_color.max(0.0)
            sh.selected_subsurface = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            with sh.if_(sh.geometry_thin_walled):
                sh.sss_thin_refl = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_oren_nayar_diffuse_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color=sh.subsurface_color_nonnegative,
                    roughness=sh.base_diffuse_roughness,
                    normal=sh.geometry_normal,
                    energy_compensation=False,
                    bsdf=sh.sss_thin_refl,
                )
                sh.sss_thin_trans = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_translucent_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color=sh.subsurface_color_nonnegative,
                    normal=sh.geometry_normal,
                    bsdf=sh.sss_thin_trans,
                )
                sh.sss_thin_mix = sh.subsurface_scatter_anisotropy * 0.5 + 0.5
                sh.mx_mix_bsdf(
                    closureData=sh.closureData,
                    fg=sh.sss_thin_trans,
                    bg=sh.sss_thin_refl,
                    mix=sh.sss_thin_mix,
                    bsdf=sh.selected_subsurface,
                )
            with sh.else_():
                sh.subsurface_radius_scaled = (
                    sh.subsurface_radius_scale * sh.subsurface_radius
                )
                sh.mx_subsurface_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    color=sh.subsurface_color_nonnegative,
                    radius=sh.subsurface_radius_scaled,
                    anisotropy=sh.subsurface_scatter_anisotropy,
                    normal=sh.geometry_normal,
                    bsdf=sh.selected_subsurface,
                )

            sh.mx_mix_bsdf(
                closureData=sh.closureData,
                fg=sh.selected_subsurface,
                bg=sh.bsdf,
                mix=sh.subsurface_weight,
                bsdf=sh.bsdf,
            )

        sh // ""
        sh // "Thin-film thickness (micrometers -> nanometers)"
        sh.thin_film_thickness_nm = sh.thin_film_thickness * 1000.0

        sh // ""
        sh // "Dielectric base"
        with sh.block():
            sh // "IOR ratio inversion to avoid coat TIR artifacts"
            sh.specular_to_coat_ior_ratio = sh.specular_ior / sh.coat_ior
            sh.specular_to_coat_ior_ratio_tir_fix = sh.Float(
                sh.coat_ior / sh.specular_ior
            )
            with sh.if_(sh.specular_to_coat_ior_ratio > 1.0):
                sh.specular_to_coat_ior_ratio_tir_fix = (
                    sh.specular_to_coat_ior_ratio
                )
            sh.eta_s = sh.coat_weight.lerp(
                sh.specular_ior, sh.specular_to_coat_ior_ratio_tir_fix,
            )
            sh.eta_s_minus_one = sh.eta_s - 1.0
            sh.eta_s_plus_one = sh.eta_s + 1.0
            sh.specular_F0_sqrt = sh.eta_s_minus_one / sh.eta_s_plus_one
            sh.specular_F0 = sh.specular_F0_sqrt * sh.specular_F0_sqrt
            sh.scaled_specular_F0 = (
                (sh.specular_weight * sh.specular_F0).clamp(0.0, 0.99999)
            )
            sh.modulated_eta_s_epsilon = (
                sh.eta_s_minus_one.sign() * sh.scaled_specular_F0.sqrt()
            )
            sh.modulated_eta_s = (
                (sh.Float(1.0) + sh.modulated_eta_s_epsilon)
                / (sh.Float(1.0) - sh.modulated_eta_s_epsilon)
            )

            sh // ""
            sh // "Dielectric base VDF (Beer's law absorption and scattering)"
            sh.volume_absorption = sh.Float3(0.0)
            sh.volume_scattering = sh.Float3(0.0)
            sh.transmission_tint = sh.RgbF(sh.transmission_color)
            with sh.if_(sh.transmission_depth > 0.0):
                sh.extinction_coeff = (
                    -sh.Float3(sh.transmission_color).log()
                    / sh.Float3(sh.transmission_depth)
                )
                sh.scattering_coeff = (
                    sh.Float3(sh.transmission_scatter)
                    / sh.Float3(sh.transmission_depth)
                )
                sh.absorption_coeff = sh.extinction_coeff - sh.scattering_coeff
                sh.absorption_coeff_min = (
                    sh.absorption_coeff.x
                    .min(sh.absorption_coeff.y)
                    .min(sh.absorption_coeff.z)
                )
                with sh.if_(sh.absorption_coeff_min < 0.0):
                    sh.absorption_coeff -= sh.Float3(sh.absorption_coeff_min)
                sh.volume_absorption = sh.absorption_coeff
                sh.volume_scattering = sh.scattering_coeff
                sh.transmission_tint = sh.RgbF(1.0)

            sh.dielectric_volume = sh.VDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_anisotropic_vdf(
                closureData=sh.closureData,
                absorption=sh.volume_absorption,
                scattering=sh.volume_scattering,
                anisotropy=sh.transmission_scatter_anisotropy,
                vdf=sh.dielectric_volume,
            )

            sh // ""
            sh // "Dielectric transmission over interior volume"
            sh.dielectric_transmission = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_dielectric_bsdf(
                closureData=sh.closureData,
                weight=1.0,
                tint=sh.transmission_tint,
                ior=sh.modulated_eta_s,
                roughness=sh.main_roughness,
                retroreflective=False,
                thinfilm_thickness=0.0,
                thinfilm_ior=1.5,
                normal=sh.geometry_normal,
                tangent=sh.geometry_tangent,
                distribution=_DISTRIBUTION_GGX,
                scatter_mode=_SCATTER_T,
                bsdf=sh.dielectric_transmission,
            )

            sh.dielectric_volume_transmission = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_layer_vdf(
                closureData=sh.closureData,
                top=sh.dielectric_transmission,
                base=sh.dielectric_volume,
                bsdf=sh.dielectric_volume_transmission,
            )

            sh.mx_mix_bsdf(
                closureData=sh.closureData,
                fg=sh.dielectric_volume_transmission,
                bg=sh.bsdf,
                mix=sh.transmission_weight,
                bsdf=sh.bsdf,
            )

            sh // ""
            sh // "Dielectric reflection (with thin-film blend)"
            sh.dielectric_reflection = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_dielectric_bsdf(
                closureData=sh.closureData,
                weight=1.0,
                tint=sh.specular_color,
                ior=sh.modulated_eta_s,
                roughness=sh.main_roughness,
                retroreflective=False,
                thinfilm_thickness=0.0,
                thinfilm_ior=1.5,
                normal=sh.geometry_normal,
                tangent=sh.geometry_tangent,
                distribution=_DISTRIBUTION_GGX,
                scatter_mode=_SCATTER_R,
                bsdf=sh.dielectric_reflection,
            )
            with sh.if_(sh.thin_film_weight > 0.0):
                sh.dielectric_reflection_tf = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_dielectric_bsdf(
                    closureData=sh.closureData,
                    weight=1.0,
                    tint=sh.specular_color,
                    ior=sh.modulated_eta_s,
                    roughness=sh.main_roughness,
                    retroreflective=False,
                    thinfilm_thickness=sh.thin_film_thickness_nm,
                    thinfilm_ior=sh.thin_film_ior,
                    normal=sh.geometry_normal,
                    tangent=sh.geometry_tangent,
                    distribution=_DISTRIBUTION_GGX,
                    scatter_mode=_SCATTER_R,
                    bsdf=sh.dielectric_reflection_tf,
                )
                sh.mx_mix_bsdf(
                    closureData=sh.closureData,
                    fg=sh.dielectric_reflection_tf,
                    bg=sh.dielectric_reflection,
                    mix=sh.thin_film_weight,
                    bsdf=sh.dielectric_reflection,
                )

            sh.mx_layer_bsdf(
                closureData=sh.closureData,
                top=sh.dielectric_reflection,
                base=sh.bsdf,
                bsdf=sh.bsdf,
            )

        sh // ""
        sh // "Metal layer (generalized Schlick F82-tint with thin-film blend)"
        with sh.block():
            sh.metal_reflectivity = sh.base_color * sh.base_weight
            sh.metal_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_generalized_schlick_bsdf(
                closureData=sh.closureData,
                weight=sh.specular_weight,
                color0=sh.metal_reflectivity,
                color82=sh.specular_color,
                color90=sh.RgbF(1.0),
                exponent=5.0,
                roughness=sh.main_roughness,
                retroreflective=False,
                thinfilm_thickness=0.0,
                thinfilm_ior=1.5,
                normal=sh.geometry_normal,
                tangent=sh.geometry_tangent,
                distribution=_DISTRIBUTION_GGX,
                scatter_mode=_SCATTER_R,
                bsdf=sh.metal_bsdf,
            )
            with sh.if_(sh.thin_film_weight > 0.0):
                sh.metal_bsdf_tf = sh.BSDF(
                    response=sh.Float3(0), throughput=sh.Float3(1)
                )
                sh.mx_generalized_schlick_bsdf(
                    closureData=sh.closureData,
                    weight=sh.specular_weight,
                    color0=sh.metal_reflectivity,
                    color82=sh.specular_color,
                    color90=sh.RgbF(1.0),
                    exponent=5.0,
                    roughness=sh.main_roughness,
                    retroreflective=False,
                    thinfilm_thickness=sh.thin_film_thickness_nm,
                    thinfilm_ior=sh.thin_film_ior,
                    normal=sh.geometry_normal,
                    tangent=sh.geometry_tangent,
                    distribution=_DISTRIBUTION_GGX,
                    scatter_mode=_SCATTER_R,
                    bsdf=sh.metal_bsdf_tf,
                )
                sh.mx_mix_bsdf(
                    closureData=sh.closureData,
                    fg=sh.metal_bsdf_tf,
                    bg=sh.metal_bsdf,
                    mix=sh.thin_film_weight,
                    bsdf=sh.metal_bsdf,
                )

            sh.mx_mix_bsdf(
                closureData=sh.closureData,
                fg=sh.metal_bsdf,
                bg=sh.bsdf,
                mix=sh.base_metalness,
                bsdf=sh.bsdf,
            )

        sh // ""
        sh // "Coat darkening, absorption, and layer"
        with sh.block():
            sh // "Internal diffuse reflection coefficient Kcoat"
            sh.coat_ior_to_F0_sqrt = (
                (sh.coat_ior - 1.0) / (sh.coat_ior + 1.0)
            )
            sh.coat_ior_to_F0 = (
                sh.coat_ior_to_F0_sqrt * sh.coat_ior_to_F0_sqrt
            )
            sh.one_minus_coat_F0 = sh.Float(1.0) - sh.coat_ior_to_F0
            sh.Kcoat = (
                sh.Float(1.0)
                - sh.one_minus_coat_F0 / (sh.coat_ior * sh.coat_ior)
            )

            sh // "Base albedo estimate Ebase and darkening factor"
            sh.Emetal = sh.base_color * sh.specular_weight
            sh.Edielectric = sh.subsurface_weight.lerp(
                sh.base_color, sh.subsurface_color,
            )
            sh.Ebase = sh.base_metalness.lerp(sh.Edielectric, sh.Emetal)
            sh.base_darkening = (
                sh.RgbF(sh.Float(1.0) - sh.Kcoat)
                / (sh.RgbF(1.0) - sh.Ebase * sh.Kcoat)
            )
            sh.modulated_base_darkening = (
                (sh.coat_weight * sh.coat_darkening).lerp(
                    sh.RgbF(1.0), sh.base_darkening,
                )
            )
            sh.mx_multiply_bsdf_color3(
                closureData=sh.closureData,
                in1=sh.bsdf,
                in2=sh.modulated_base_darkening,
                bsdf=sh.bsdf,
            )

            sh // ""
            sh // "Coat absorption tint"
            sh.coat_attenuation = sh.coat_weight.lerp(
                sh.RgbF(1.0), sh.coat_color,
            )
            sh.mx_multiply_bsdf_color3(
                closureData=sh.closureData,
                in1=sh.bsdf,
                in2=sh.coat_attenuation,
                bsdf=sh.bsdf,
            )

            sh // ""
            sh // "Coat BSDF (dielectric reflection)"
            sh.coat_roughness_vec = sh._mx_metashade_open_pbr_anisotropy(
                roughness=sh.coat_roughness,
                anisotropy=sh.coat_roughness_anisotropy,
            )
            sh.coat_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_dielectric_bsdf(
                closureData=sh.closureData,
                weight=sh.coat_weight,
                tint=sh.RgbF(1.0),
                ior=sh.coat_ior,
                roughness=sh.coat_roughness_vec,
                retroreflective=False,
                thinfilm_thickness=0.0,
                thinfilm_ior=1.5,
                normal=sh.geometry_coat_normal,
                tangent=sh.geometry_coat_tangent,
                distribution=_DISTRIBUTION_GGX,
                scatter_mode=_SCATTER_R,
                bsdf=sh.coat_bsdf,
            )
            sh.mx_layer_bsdf(
                closureData=sh.closureData,
                top=sh.coat_bsdf,
                base=sh.bsdf,
                bsdf=sh.bsdf,
            )

        sh // ""
        sh // "Fuzz layer (Zeltner sheen on top of coat)"
        with sh.block():
            sh.fuzz_bsdf = sh.BSDF(
                response=sh.Float3(0), throughput=sh.Float3(1)
            )
            sh.mx_sheen_bsdf(
                closureData=sh.closureData,
                weight=sh.fuzz_weight,
                color=sh.fuzz_color,
                roughness=sh.fuzz_roughness,
                normal=sh.geometry_normal,
                mode=_SHEEN_MODE_ZELTNER,
                bsdf=sh.fuzz_bsdf,
            )
            sh.mx_layer_bsdf(
                closureData=sh.closureData,
                top=sh.fuzz_bsdf,
                base=sh.bsdf,
                bsdf=sh.bsdf,
            )

    ctx.add_node_impl(
        func_name=FUNC_NAME,
        mx_doc_string="Metashade OpenPBR Surface BSDF",
        input_metadata=inputs,
    )


def generate_surfaceshader_nodegraph(aswf_lib_doc: mx.Document) -> mx.Document:
    """Build the surfaceshader nodegraph overriding ``ND_open_pbr_surface_surfaceshader``.

    Wires :data:`BSDF_CATEGORY`, the coat-modulated emission EDF (matching
    MaterialX's stock ``open_pbr_surface.mtlx``), opacity, and thin-walled
    flag to the stock ``surface`` constructor.

    Returns a :class:`mx.Document` ready to be written with
    :func:`mx.writeToXmlFile`.
    """
    inputs = _load_aswf_inputs(aswf_lib_doc)
    doc = mx.createDocument()

    nodegraph = doc.addNodeGraph(_NODEGRAPH_NAME)
    nodegraph.setNodeDefString(_ASWF_SURFACESHADER_NODEDEF)

    bsdf_node = nodegraph.addNode(BSDF_CATEGORY, "open_pbr_bsdf", "BSDF")
    for name, metadata in inputs.items():
        if name in _BSDF_INPUTS:
            bsdf_node.addInput(name, metadata.mtlx_type).setInterfaceName(name)

    # Emission layer (uncoated emission + coat-tinted Schlick-attenuated emission)
    coat_ior_minus_one = nodegraph.addNode(
        "subtract", "coat_ior_minus_one", "float"
    )
    coat_ior_minus_one.addInput("in1", "float").setInterfaceName("coat_ior")
    coat_ior_minus_one.addInput("in2", "float").setValueString("1.0")

    coat_ior_plus_one = nodegraph.addNode("add", "coat_ior_plus_one", "float")
    coat_ior_plus_one.addInput("in1", "float").setValueString("1.0")
    coat_ior_plus_one.addInput("in2", "float").setInterfaceName("coat_ior")

    coat_ior_to_f0_sqrt = nodegraph.addNode(
        "divide", "coat_ior_to_F0_sqrt", "float"
    )
    coat_ior_to_f0_sqrt.addInput("in1", "float").setNodeName(
        "coat_ior_minus_one"
    )
    coat_ior_to_f0_sqrt.addInput("in2", "float").setNodeName(
        "coat_ior_plus_one"
    )

    coat_ior_to_f0 = nodegraph.addNode("multiply", "coat_ior_to_F0", "float")
    coat_ior_to_f0.addInput("in1", "float").setNodeName("coat_ior_to_F0_sqrt")
    coat_ior_to_f0.addInput("in2", "float").setNodeName("coat_ior_to_F0_sqrt")

    one_minus_coat_f0 = nodegraph.addNode(
        "subtract", "one_minus_coat_F0", "float"
    )
    one_minus_coat_f0.addInput("in1", "float").setValueString("1.0")
    one_minus_coat_f0.addInput("in2", "float").setNodeName("coat_ior_to_F0")

    one_minus_coat_f0_color = nodegraph.addNode(
        "convert", "one_minus_coat_F0_color", "color3"
    )
    one_minus_coat_f0_color.addInput("in", "float").setNodeName(
        "one_minus_coat_F0"
    )

    emission_weight = nodegraph.addNode("multiply", "emission_weight", "color3")
    emission_weight.addInput("in1", "color3").setInterfaceName(
        "emission_color"
    )
    emission_weight.addInput("in2", "float").setInterfaceName(
        "emission_luminance"
    )

    uncoated_emission_edf = nodegraph.addNode(
        "uniform_edf", "uncoated_emission_edf", "EDF"
    )
    uncoated_emission_edf.addInput("color", "color3").setNodeName(
        "emission_weight"
    )

    coat_tinted_emission_edf = nodegraph.addNode(
        "multiply", "coat_tinted_emission_edf", "EDF"
    )
    coat_tinted_emission_edf.addInput("in1", "EDF").setNodeName(
        "uncoated_emission_edf"
    )
    coat_tinted_emission_edf.addInput("in2", "color3").setInterfaceName(
        "coat_color"
    )

    coated_emission_edf = nodegraph.addNode(
        "generalized_schlick_edf", "coated_emission_edf", "EDF"
    )
    coated_emission_edf.addInput("color0", "color3").setNodeName(
        "one_minus_coat_F0_color"
    )
    coated_emission_edf.addInput("color90", "color3").setValueString(
        "0.0, 0.0, 0.0"
    )
    coated_emission_edf.addInput("exponent", "float").setValueString("5.0")
    coated_emission_edf.addInput("base", "EDF").setNodeName(
        "coat_tinted_emission_edf"
    )

    emission_edf = nodegraph.addNode("mix", "emission_edf", "EDF")
    emission_edf.addInput("fg", "EDF").setNodeName("coated_emission_edf")
    emission_edf.addInput("bg", "EDF").setNodeName("uncoated_emission_edf")
    emission_edf.addInput("mix", "float").setInterfaceName("coat_weight")

    # Surface construction
    surface = nodegraph.addNode("surface", "surface_ctor", "surfaceshader")
    surface.addInput("bsdf", "BSDF").setNodeName("open_pbr_bsdf")
    surface.addInput("edf", "EDF").setNodeName("emission_edf")
    surface.addInput("opacity", "float").setInterfaceName("geometry_opacity")
    surface.addInput("thin_walled", "boolean").setInterfaceName(
        "geometry_thin_walled"
    )

    nodegraph.addOutput("out", "surfaceshader").setNodeName("surface_ctor")

    return doc
