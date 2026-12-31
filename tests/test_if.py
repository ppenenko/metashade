# Copyright 2024 Pavlo Penenko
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

from metashade.util.testing import ctx_cls_hg, HlslTestContext

class TestIf:
    def _generate_test_uniforms(self, sh):
        with sh.uniform_buffer(
            name = 'cb',
            dx_register = 0,
            vk_set = 0,
            vk_binding = 0
        ):
            sh.uniform('g_f4A', sh.Float4)
            sh.uniform('g_f4B', sh.Float4)
            sh.uniform('g_f4C', sh.Float4)
            sh.uniform('g_f4D', sh.Float4)

    def _generate_ps_main_decl(self, sh, ctx):
        if isinstance(ctx, HlslTestContext):
            with sh.ps_output('PsOut') as PsOut:
                PsOut.SV_Target('color', sh.Float4)
            return sh.entry_point(ctx._entry_point_name, sh.PsOut)()
        else:
            sh.out_f4Color = sh.stage_output(sh.Float4, location = 0)
            return sh.entry_point(ctx._entry_point_name)()

    def _assign_color(self, sh, ctx, value):
        if isinstance(ctx, HlslTestContext):
            sh.result.color = value
        else:
            sh.out_f4Color = value

    def _return_ps(self, sh, ctx):
        if isinstance(ctx, HlslTestContext):
            sh.return_(sh.result)
        else:
            sh.return_()

    @ctx_cls_hg
    def test_if(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)

            with self._generate_ps_main_decl(sh, ctx):
                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()

                with sh.if_(sh.g_f4A.x > 0.0):
                    self._assign_color(sh, ctx, sh.g_f4B)
                    self._return_ps(sh, ctx)

                self._assign_color(sh, ctx, sh.g_f4C)
                self._return_ps(sh, ctx)

    @ctx_cls_hg
    def test_nested_if(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)

            with self._generate_ps_main_decl(sh, ctx):
                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()

                with sh.if_(sh.g_f4A.x > 0.0):
                    self._assign_color(sh, ctx, sh.g_f4B)

                    with sh.if_(sh.g_f4A.y > 0.0):
                        self._assign_color(sh, ctx, sh.g_f4D)
                        self._return_ps(sh, ctx)

                    self._return_ps(sh, ctx)

                self._assign_color(sh, ctx, sh.g_f4C)
                self._return_ps(sh, ctx)

    @ctx_cls_hg
    def test_if_else(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)

            with self._generate_ps_main_decl(sh, ctx):
                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()

                with sh.if_(sh.g_f4A.x > 0.0):
                    self._assign_color(sh, ctx, sh.g_f4B)
                with sh.else_():
                    self._assign_color(sh, ctx, sh.g_f4D)
                self._return_ps(sh, ctx)

                self._assign_color(sh, ctx, sh.g_f4C)
                self._return_ps(sh, ctx)
