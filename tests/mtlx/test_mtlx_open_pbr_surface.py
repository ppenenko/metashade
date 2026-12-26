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
Tests for the Metashade OpenPBR Surface implementation.

``TestOpenPbrSurface`` generates the BSDF source-code node and the
surfaceshader nodegraph through the test context (baseline diffing via
RefDiffer), and verifies end-to-end MaterialX GLSL shader generation
(and ``glslangValidator`` compilation when available).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

mx = pytest.importorskip("MaterialX")

from metashade.mtlx.generate import GlslGeneratorContext
from metashade.mtlx.util.testing import GlslTestContext, MtlxTestContext
from metashade.mtlx import open_pbr_surface


_TEST_MATERIAL_XML = """<?xml version="1.0"?>
<materialx version="1.39">
  <open_pbr_surface name="open_pbr_shader" type="surfaceshader">
    <input name="base_weight" type="float" value="1.0" />
    <input name="base_color" type="color3" value="0.7, 0.2, 0.1" />
    <input name="base_diffuse_roughness" type="float" value="0.2" />
    <input name="base_metalness" type="float" value="0.25" />
    <input name="specular_weight" type="float" value="0.9" />
    <input name="specular_color" type="color3" value="0.95, 0.9, 0.85" />
    <input name="specular_roughness" type="float" value="0.25" />
    <input name="specular_ior" type="float" value="1.5" />
    <input name="specular_roughness_anisotropy" type="float" value="0.3" />
    <input name="transmission_weight" type="float" value="0.3" />
    <input name="transmission_color" type="color3" value="0.9, 0.8, 0.5" />
    <input name="transmission_depth" type="float" value="0.5" />
    <input name="transmission_scatter" type="color3" value="0.2, 0.15, 0.05" />
    <input name="transmission_scatter_anisotropy" type="float" value="0.1" />
    <input name="subsurface_weight" type="float" value="0.2" />
    <input name="subsurface_color" type="color3" value="0.8, 0.4, 0.3" />
    <input name="subsurface_radius" type="float" value="0.5" />
    <input name="subsurface_radius_scale" type="color3" value="1.0, 0.5, 0.25" />
    <input name="subsurface_scatter_anisotropy" type="float" value="0.2" />
    <input name="fuzz_weight" type="float" value="0.4" />
    <input name="fuzz_color" type="color3" value="0.9, 0.85, 0.8" />
    <input name="fuzz_roughness" type="float" value="0.5" />
    <input name="coat_weight" type="float" value="0.6" />
    <input name="coat_color" type="color3" value="0.95, 0.95, 1.0" />
    <input name="coat_roughness" type="float" value="0.1" />
    <input name="coat_roughness_anisotropy" type="float" value="0.1" />
    <input name="coat_ior" type="float" value="1.6" />
    <input name="coat_darkening" type="float" value="0.8" />
    <input name="thin_film_weight" type="float" value="0.5" />
    <input name="thin_film_thickness" type="float" value="0.4" />
    <input name="thin_film_ior" type="float" value="1.4" />
    <input name="emission_luminance" type="float" value="2.0" />
    <input name="emission_color" type="color3" value="1.0, 0.7, 0.3" />
    <input name="geometry_opacity" type="float" value="0.95" />
    <input name="geometry_thin_walled" type="boolean" value="false" />
  </open_pbr_surface>
  <surfacematerial name="TestOpenPbrMaterial" type="material">
    <input name="surfaceshader" type="surfaceshader" nodename="open_pbr_shader" />
  </surfacematerial>
</materialx>
"""


class TestOpenPbrSurface:
    """Metashade OpenPBR Surface code generation."""

    _SUBDIR = "open_pbr_surface"

    def test_generate(self, aswf_lib_doc: mx.Document):
        """Generate the OpenPBR Surface BSDF + surfaceshader."""
        with GlslTestContext(
            base_name=open_pbr_surface.FUNC_NAME,
            impl_only=False,
            subdir=self._SUBDIR,
        ) as glsl_ctx:
            open_pbr_surface.generate_bsdf(glsl_ctx, aswf_lib_doc)

        ng_doc = open_pbr_surface.generate_surfaceshader_nodegraph(
            aswf_lib_doc
        )

        with MtlxTestContext(
            open_pbr_surface.SURFACESHADER_FILENAME, subdir=self._SUBDIR,
        ) as mtlx_ctx:
            mtlx_ctx.write(ng_doc)

    def test_glsl_codegen(self, aswf_lib_doc: mx.Document, tmp_path: Path):
        """Verify MaterialX GlslShaderGenerator consumes the override cleanly."""
        mx_glsl = pytest.importorskip("MaterialX.PyMaterialXGenGlsl")
        mx_gen = pytest.importorskip("MaterialX.PyMaterialXGenShader")

        lib_dir = tmp_path / self._SUBDIR
        lib_dir.mkdir()

        with GlslGeneratorContext(
            base_name=open_pbr_surface.FUNC_NAME,
            out_dir=lib_dir,
            impl_only=False,
        ) as glsl_ctx:
            open_pbr_surface.generate_bsdf(glsl_ctx, aswf_lib_doc)

        ng_doc = open_pbr_surface.generate_surfaceshader_nodegraph(
            aswf_lib_doc
        )
        mx.writeToXmlFile(
            ng_doc, str(lib_dir / open_pbr_surface.SURFACESHADER_FILENAME),
        )

        # Load our override before the ASWF standard library so it wins
        # implementation resolution for ND_open_pbr_surface_surfaceshader.
        doc = mx.createDocument()
        mx.loadLibraries([self._SUBDIR], mx.FileSearchPath(str(tmp_path)), doc)
        aswf_search_path = mx.getDefaultDataSearchPath()
        mx.loadLibraries(
            mx.getDefaultDataLibraryFolders(), aswf_search_path, doc,
        )
        mx.readFromXmlString(doc, _TEST_MATERIAL_XML)

        valid, msg = doc.validate()
        assert valid, f"Document validation failed: {msg}"

        gen = mx_glsl.GlslShaderGenerator.create()
        gen_ctx = mx_gen.GenContext(gen)
        src_search_path = mx.FileSearchPath()
        src_search_path.append(mx.FilePath(str(lib_dir)))
        src_search_path.append(aswf_search_path)
        for base in str(aswf_search_path.asString()).split(mx.PATH_LIST_SEPARATOR):
            if base:
                src_search_path.append(
                    mx.FilePath(base) / "libraries" / "pbrlib" / "genglsl"
                )
        gen_ctx.registerSourceCodeSearchPath(src_search_path)

        elements = mx_gen.findRenderableElements(doc)
        assert len(elements) == 1

        shader = gen.generate("test_open_pbr", elements[0], gen_ctx)
        vs = shader.getSourceCode(mx_gen.VERTEX_STAGE)
        ps = shader.getSourceCode(mx_gen.PIXEL_STAGE)

        assert open_pbr_surface.FUNC_NAME in ps
        assert "NG_metashade_open_pbr_surface" in ps
        assert "NG_open_pbr_surface_surfaceshader" not in ps

        glslang = shutil.which("glslangValidator")
        if glslang is not None:
            for ext, src in (("vert", vs), ("frag", ps)):
                shader_path = tmp_path / f"test_open_pbr.{ext}"
                shader_path.write_text(src)
                res = subprocess.run(
                    [glslang, str(shader_path)],
                    capture_output=True,
                    text=True,
                )
                assert res.returncode == 0, (
                    f"glslangValidator failed on .{ext}:\n"
                    f"{res.stdout}\n{res.stderr}"
                )
