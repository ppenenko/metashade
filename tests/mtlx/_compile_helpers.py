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

"""Helpers for compiling generated MaterialX procedural2d nodes."""

from pathlib import Path
import shutil
import subprocess

import MaterialX as mx
import MaterialX.PyMaterialXGenGlsl as mx_gen_glsl
import MaterialX.PyMaterialXGenOsl as mx_gen_osl
import MaterialX.PyMaterialXGenShader as mx_gen_shader

from metashade.mtlx.generate import GlslGeneratorContext, OslGeneratorContext


def compile_std_procedural2d_mtlx(pyfunc, tmp_path: Path) -> None:
    """Generate a MaterialX procedural2d node and verify GLSL/OSL codegen.

    Verifies that:
    1. MaterialX ``GlslShaderGenerator`` generates a pixel shader for the node
       and ``glslangValidator`` compiles it cleanly.
    2. MaterialX ``OslShaderGenerator`` generates an OSL shader for the node.
    """
    node_name = pyfunc.__name__
    base_name = f'test_{node_name}'

    with GlslGeneratorContext(base_name, tmp_path, impl_only=False) as ctx:
        ctx.add_std_pyfunc_node_impl(pyfunc, nodegroup='procedural2d')

    with OslGeneratorContext(base_name, tmp_path, impl_only=True) as ctx:
        ctx.add_std_pyfunc_node_impl(pyfunc, nodegroup='procedural2d')

    search_path = mx.getDefaultDataSearchPath()
    lib_search_path = mx.FileSearchPath(str(tmp_path))

    # 1. Generate and compile GLSL pixel shader with glslangValidator.
    glsl_doc = mx.createDocument()
    mx.loadLibraries(mx.getDefaultDataLibraryFolders(), search_path, glsl_doc)
    mx.readFromXmlFile(glsl_doc, str(tmp_path / f'{base_name}_defs.mtlx'))
    mx.readFromXmlFile(
        glsl_doc, str(tmp_path / f'{base_name}_genglsl_impl.mtlx')
    )

    node = glsl_doc.addNode(node_name, f'{node_name}_inst', 'color3')
    out = glsl_doc.addOutput('out_color', 'color3')
    out.setConnectedNode(node)

    glsl_gen = mx_gen_glsl.GlslShaderGenerator.create()
    glsl_ctx = mx_gen_shader.GenContext(glsl_gen)
    glsl_ctx.registerSourceCodeSearchPath(search_path)
    glsl_ctx.registerSourceCodeSearchPath(lib_search_path)

    glsl_shader = glsl_gen.generate(f'{node_name}_shader', out, glsl_ctx)
    frag_src = glsl_shader.getSourceCode(mx_gen_shader.PIXEL_STAGE)
    assert f'mx_{node_name}_color3' in frag_src

    frag_path = tmp_path / f'{node_name}_generated.frag'
    frag_path.write_text(frag_src)

    validator = shutil.which('glslangValidator') or shutil.which('glslang')
    assert validator is not None, 'glslangValidator or glslang not found on PATH'

    result = subprocess.run(
        [validator, '-S', 'frag', str(frag_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f'{validator} failed for {node_name}:\n'
        f'{result.stdout}\n{result.stderr}'
    )

    # 2. Verify MaterialX OSL shader generation succeeds cleanly.
    osl_doc = mx.createDocument()
    mx.loadLibraries(mx.getDefaultDataLibraryFolders(), search_path, osl_doc)
    mx.readFromXmlFile(osl_doc, str(tmp_path / f'{base_name}_defs.mtlx'))
    mx.readFromXmlFile(
        osl_doc, str(tmp_path / f'{base_name}_genosl_impl.mtlx')
    )

    osl_node = osl_doc.addNode(node_name, f'{node_name}_inst', 'color3')
    osl_out = osl_doc.addOutput('out_color', 'color3')
    osl_out.setConnectedNode(osl_node)

    osl_gen = mx_gen_osl.OslShaderGenerator.create()
    osl_ctx = mx_gen_shader.GenContext(osl_gen)
    osl_ctx.registerSourceCodeSearchPath(search_path)
    osl_ctx.registerSourceCodeSearchPath(lib_search_path)

    osl_shader = osl_gen.generate(f'{node_name}_shader', osl_out, osl_ctx)
    osl_src = osl_shader.getSourceCode(mx_gen_shader.PIXEL_STAGE)
    assert f'mx_{node_name}_color3' in osl_src
