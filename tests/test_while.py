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

import pytest
from metashade.util.testing import ctx_cls_hgo


class TestWhile:
    @ctx_cls_hgo
    def test_while(self, ctx_cls):
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('count_down', sh.Int)(n=sh.Int):
                sh.i = sh.Int(0)
                sh.total = sh.Int(0)
                with sh.while_(sh.i < sh.n):
                    sh.total += sh.i
                    sh.i += 1
                sh.return_(sh.total)

    @ctx_cls_hgo
    def test_while_nested(self, ctx_cls):
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('nested_while', sh.Int)(
                rows=sh.Int, cols=sh.Int
            ):
                sh.r = sh.Int(0)
                sh.total = sh.Int(0)
                with sh.while_(sh.r < sh.rows):
                    sh.c = sh.Int(0)
                    with sh.while_(sh.c < sh.cols):
                        sh.total += sh.r * sh.cols + sh.c
                        sh.c += 1
                    sh.r += 1
                sh.return_(sh.total)

    @ctx_cls_hgo
    def test_while_scope(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            with sh.function('while_scope', sh.Int)(n=sh.Int):
                sh.i = sh.Int(0)
                with sh.while_(sh.i < sh.n):
                    sh.inner = sh.i + 1
                    sh.i = sh.inner
                with pytest.raises(AttributeError):
                    _ = sh.inner
                sh.return_(sh.i)
