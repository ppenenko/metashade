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

from types import SimpleNamespace
import pytest

mx = pytest.importorskip("MaterialX")

from metashade.modules import export
from metashade.mtlx.generate import GlslGeneratorContext, OslGeneratorContext


@export
def _tint_color(
    sh,
    base: 'RgbF',
    amount: 'Float' = 0.5,
) -> 'RgbF':
    """Tint a color by a scalar factor.

    Additional details that stay out of the one-line summary.

    Args:
        base: Input base color
        amount: Tint multiplier applied to the color

    Returns:
        The tinted RGB color
    """
    sh.return_(base * amount)


@pytest.mark.parametrize(
    'ctx_cls',
    [GlslGeneratorContext, OslGeneratorContext],
    ids=['glsl', 'osl'],
)
def test_mtlx_nodedef_docs_from_reflection(tmp_path, ctx_cls):
    '''add_node_impl reads func._doc and param.doc, with explicit overrides taking precedence.'''
    with ctx_cls('reflected_docs', tmp_path) as ctx:
        sh = ctx._sh

        with sh.function(
            'mx_scale_rgb',
            doc='Scale an RGB color.',
        )(
            color=sh.In(sh.RgbF, doc='Input color'),
            factor=sh.In(sh.Float, doc='Scale factor'),
            result=sh.Out(sh.RgbF, doc='Scaled output color'),
        ):
            sh.result = sh.color * sh.factor

        nodedef = ctx.add_node_impl('mx_scale_rgb')
        assert nodedef.getDocString() == 'Scale an RGB color.'
        assert nodedef.getInput('color').getDocString() == 'Input color'
        assert nodedef.getInput('factor').getDocString() == 'Scale factor'
        assert nodedef.getOutput('result').getDocString() == 'Scaled output color'

        impl = ctx._impl_doc.getImplementation(f'IM_scale_rgb_{ctx._mx_target_name}')
        assert impl.getDocString() == 'Scale an RGB color.'

    # Explicit mx_doc_string and input_metadata override reflected docs.
    with ctx_cls('reflected_docs_override', tmp_path) as ctx:
        sh = ctx._sh

        with sh.function(
            'mx_scale_rgb',
            doc='Scale an RGB color.',
        )(
            color=sh.In(sh.RgbF, doc='Input color'),
            factor=sh.In(sh.Float, doc='Scale factor'),
            result=sh.Out(sh.RgbF, doc='Scaled output color'),
        ):
            sh.result = sh.color * sh.factor

        overridden = ctx.add_node_impl(
            'mx_scale_rgb',
            mx_doc_string='Explicit node doc',
            nodedef_name='ND_scale_rgb_override',
            input_metadata={'color': SimpleNamespace(doc='Explicit color doc')},
        )
        assert overridden.getDocString() == 'Explicit node doc'
        assert overridden.getInput('color').getDocString() == 'Explicit color doc'
        assert overridden.getInput('factor').getDocString() == 'Scale factor'
        assert overridden.getOutput('result').getDocString() == 'Scaled output color'
        impl = ctx._impl_doc.getImplementation(f'IM_scale_rgb_{ctx._mx_target_name}')
        assert impl.getDocString() == 'Explicit node doc'


@pytest.mark.parametrize(
    'ctx_cls',
    [GlslGeneratorContext, OslGeneratorContext],
    ids=['glsl', 'osl'],
)
def test_mtlx_std_func_docs_both_patterns(tmp_path, ctx_cls):
    '''add_std_func_node_impl populates nodedef, input, and output docs identically for both patterns.'''
    with ctx_cls('std_dec', tmp_path) as ctx_dec:
        ctx_dec.add_std_pyfunc_node_impl(_tint_color, nodegroup='color')
        nd_dec = ctx_dec._nodedef_doc.getNodeDef('ND__tint_color_color3')

    with ctx_cls('std_ctx', tmp_path) as ctx_cm:
        sh = ctx_cm._sh
        with sh.function(
            '_tint_color',
            sh.RgbF,
            doc=(
                'Tint a color by a scalar factor.\n\n'
                'Additional details that stay out of the one-line summary.'
            ),
            return_doc='The tinted RGB color',
        )(
            base=sh.In(sh.RgbF, doc='Input base color'),
            amount=sh.In(
                sh.Float,
                default=0.5,
                doc='Tint multiplier applied to the color',
            ),
        ):
            sh.return_(sh.base * sh.amount)

        ctx_cm.add_std_func_node_impl(sh._tint_color, nodegroup='color')
        nd_cm = ctx_cm._nodedef_doc.getNodeDef('ND__tint_color_color3')

    for nd in (nd_dec, nd_cm):
        assert nd.getDocString() == 'Tint a color by a scalar factor.'
        assert nd.getInput('base').getDocString() == 'Input base color'
        assert nd.getInput('amount').getDocString() == (
            'Tint multiplier applied to the color'
        )
        assert nd.getInput('amount').getValueString() == '0.5'
        assert nd.getOutput('out').getDocString() == 'The tinted RGB color'
