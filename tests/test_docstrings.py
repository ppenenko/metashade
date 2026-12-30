# Copyright 2023 Pavlo Penenko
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

import io
import textwrap

from metashade.modules import export
from metashade.targets._clike.context import In, InOut, Out
from metashade.targets.hlsl.sm6 import ps_6_0
from metashade.util.testing import ctx_cls_hgo


def test_docstring():
    '''Tests if Python docstrings are translated to comments.'''
    def ps_main(sh) -> 'None':
        '''This is a docstring.
        It has multiple lines.
        '''
        pass

    out = io.StringIO()
    sh = ps_6_0.Generator(out)
    sh.instantiate(ps_main)

    expected_substring = textwrap.dedent(
        '''
        // This is a docstring.
        // It has multiple lines.
        //
        void ps_main()
        '''
    ).strip()

    assert expected_substring in out.getvalue()
    assert sh.ps_main._doc == 'This is a docstring.\nIt has multiple lines.'
    assert sh.ps_main._return_doc is None


def test_function_doc():
    '''Tests if the doc of sh.function() is translated to comments.'''
    out = io.StringIO()
    sh = ps_6_0.Generator(out)
    with sh.function('ps_main', doc='This is a doc.')():
        pass

    expected_substring = textwrap.dedent(
        '''
        // This is a doc.
        //
        void ps_main()
        '''
    ).strip()

    assert expected_substring in out.getvalue()
    assert sh.ps_main._doc == 'This is a doc.'
    assert sh.ps_main._return_doc is None


@ctx_cls_hgo
def test_context_manager_docs_and_declare(ctx_cls):
    '''Context-manager pattern reflects doc, return_doc, and param docs on both def and declare().'''
    with ctx_cls(no_file=True) as sh:
        with sh.function(
            'blend_def',
            sh.RgbF,
            doc='Blend two colors.',
            return_doc='The blended color',
        )(
            a=sh.In(sh.RgbF, doc='Base color'),
            b=sh.In(sh.RgbF, default=(1.0, 1.0, 1.0), doc='Overlay color'),
            factor=sh.Float,
            extra_out=sh.Out(sh.Float, doc='Computed weight'),
            accum=sh.InOut(sh.Float, doc='Running accumulator'),
        ):
            sh.extra_out = sh.factor
            sh.accum = sh.accum + sh.factor
            sh.return_(sh.a + sh.b)

        sh.function(
            'blend_decl',
            sh.RgbF,
            doc='Blend two colors.',
            return_doc='The blended color',
        )(
            a=sh.In(sh.RgbF, doc='Base color'),
            b=sh.In(sh.RgbF, default=(1.0, 1.0, 1.0), doc='Overlay color'),
            factor=sh.Float,
            extra_out=sh.Out(sh.Float, doc='Computed weight'),
            accum=sh.InOut(sh.Float, doc='Running accumulator'),
        ).declare()

        for fn in (sh.blend_def, sh.blend_decl):
            assert fn._doc == 'Blend two colors.'
            assert fn._return_doc == 'The blended color'

            assert isinstance(fn._param_defs['a'], In)
            assert fn._param_defs['a'].doc == 'Base color'
            assert fn._param_defs['a'].default is None

            assert isinstance(fn._param_defs['b'], In)
            assert fn._param_defs['b'].doc == 'Overlay color'
            assert fn._param_defs['b'].default == (1.0, 1.0, 1.0)

            assert isinstance(fn._param_defs['factor'], In)
            assert fn._param_defs['factor'].doc is None

            assert isinstance(fn._param_defs['extra_out'], Out)
            assert fn._param_defs['extra_out'].doc == 'Computed weight'

            assert isinstance(fn._param_defs['accum'], InOut)
            assert fn._param_defs['accum'].doc == 'Running accumulator'


@ctx_cls_hgo
def test_instantiate_google_docstring_parsing(ctx_cls):
    '''Google-style docstrings populate _doc, param.doc, and _return_doc in sh.instantiate().'''
    @export
    def compute_sample(
        sh,
        color: 'RgbF',
        out_luma: 'Out[Float]',
        accum: 'InOut[Float]',
        scale: 'Float' = 2.0,
        undocumented: 'Float' = 0.0,
    ) -> 'RgbF':
        """Compute a scaled sample.

        Applies a scalar multiplier and updates auxiliary outputs.

        Args:
            sh: Shader generator (ignored in reflection)
            color: Input surface color
                spanning multiple lines
            out_luma:
                Output luminance value
                on a continuation line
            accum: Running accumulator updated in place
            scale (Float): Scale factor applied
                to the input color

        Returns:
            The scaled RGB color
            as a single unwrapped description

        Reference:
            https://example.com/spec
        """
        out_luma._ = scale
        accum._ = accum + scale
        sh.return_(color * scale)

    @export
    def no_doc_fn(sh, x: 'Float') -> 'Float':
        sh.return_(x)

    with ctx_cls(no_file=True) as sh:
        sh.instantiate(compute_sample)
        sh.instantiate(no_doc_fn)

        fn = sh.compute_sample
        assert fn._doc == (
            'Compute a scaled sample.\n\n'
            'Applies a scalar multiplier and updates auxiliary outputs.'
        )
        assert fn._return_doc == (
            'The scaled RGB color as a single unwrapped description'
        )
        assert 'sh' not in fn._param_defs
        assert fn._param_defs['color'].doc == (
            'Input surface color spanning multiple lines'
        )
        assert fn._param_defs['scale'].doc == (
            'Scale factor applied to the input color'
        )
        assert fn._param_defs['scale'].default == 2.0
        assert fn._param_defs['undocumented'].doc is None
        assert fn._param_defs['undocumented'].default == 0.0
        assert isinstance(fn._param_defs['out_luma'], Out)
        assert fn._param_defs['out_luma'].doc == (
            'Output luminance value on a continuation line'
        )
        assert isinstance(fn._param_defs['accum'], InOut)
        assert fn._param_defs['accum'].doc == (
            'Running accumulator updated in place'
        )

        assert sh.no_doc_fn._doc is None
        assert sh.no_doc_fn._return_doc is None
        assert sh.no_doc_fn._param_defs['x'].doc is None


@ctx_cls_hgo
def test_doc_reflection_equivalence(ctx_cls):
    '''Both function-definition patterns yield identical reflection metadata across HLSL, GLSL, and OSL.'''
    @export
    def from_decorator(
        sh,
        color: 'RgbF',
        out_val: 'Out[Float]',
        inout_val: 'InOut[Float]',
        scale: 'Float' = 3.0,
    ) -> 'RgbF':
        """Scale a color and update outputs.

        Args:
            color: Base input color
            out_val: Written output scalar
            inout_val: Modified in-place scalar
            scale: Multiplier for the color

        Returns:
            Scaled color
        """
        out_val._ = scale
        inout_val._ = inout_val + scale
        sh.return_(color * scale)

    with ctx_cls(no_file=True) as sh:
        sh.instantiate(from_decorator)

        with sh.function(
            'from_context',
            sh.RgbF,
            doc='Scale a color and update outputs.',
            return_doc='Scaled color',
        )(
            color=sh.In(sh.RgbF, doc='Base input color'),
            out_val=sh.Out(sh.Float, doc='Written output scalar'),
            inout_val=sh.InOut(sh.Float, doc='Modified in-place scalar'),
            scale=sh.In(sh.Float, default=3.0, doc='Multiplier for the color'),
        ):
            sh.out_val = sh.scale
            sh.inout_val = sh.inout_val + sh.scale
            sh.return_(sh.color * sh.scale)

        dec = sh.from_decorator
        ctx_fn = sh.from_context

        assert dec._doc == ctx_fn._doc
        assert dec._return_doc == ctx_fn._return_doc
        assert list(dec._param_defs.keys()) == list(ctx_fn._param_defs.keys())
        for name in dec._param_defs:
            p_dec = dec._param_defs[name]
            p_ctx = ctx_fn._param_defs[name]
            assert type(p_dec) is type(p_ctx)
            assert p_dec.dtype_factory == p_ctx.dtype_factory
            assert p_dec.doc == p_ctx.doc
            if isinstance(p_dec, In):
                assert p_dec.default == p_ctx.default
