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
Mitsuba 3 / HdMitsuba custom ``mi.Texture`` plugin bridge for Metashade.

Wraps any Metashade-authored procedural function (such as
``metashade.std.procedural.noisy_squares.noisy_squares2d`` or a custom
shader taking ``texcoord: 'Float2'`` and returning ``'RgbF'`` or ``'Float'``)
into a native Mitsuba 3 ``mi.Texture`` plugin backed by
``metashade.targets.drjit.Generator(backend=mitsuba)``.

Because the plugin registers via ``mi.register_texture(name, cls)`` and
exposes its parameters via ``traverse()``, it works:
  1. Standalone in Mitsuba 3 Python scenes (``mi.load_dict`` / ``mi.render``),
  2. With automatic differentiation via ``mi.traverse(scene)`` + ``dr.backward``,
  3. Inside ``google/hdmitsuba`` / ``usd_mitsuba`` via ``mitsuba_<name>``
     USD shader prims.
"""

import inspect

import mitsuba as mi

from . import dtypes, generator


def _convert_prop_value(raw_value, annotation: str):
    """Convert a Mitsuba Properties value to an active-variant Dr.Jit value."""
    if annotation == 'Float':
        return mi.Float(float(raw_value))
    if annotation == 'Int':
        return mi.Int(int(raw_value))
    if annotation == 'Bool':
        return mi.Bool(bool(raw_value))
    if annotation in ('Float2', 'Vector2f', 'Point2f'):
        return mi.Array2f(raw_value)
    if annotation in ('Float3', 'Vector3f', 'Point3f', 'RgbF'):
        return mi.Color3f(raw_value)
    if annotation in ('Float4', 'Vector4f', 'RgbaF'):
        return mi.Array4f(raw_value)
    raise TypeError(
        f"Unsupported Mitsuba Texture parameter annotation '{annotation}'"
    )


def _is_differentiable_annotation(annotation: str) -> bool:
    return annotation in (
        'Float', 'Float2', 'Float3', 'Float4',
        'Vector2f', 'Vector3f', 'Vector4f',
        'Point2f', 'Point3f', 'RgbF', 'RgbaF',
    )


def _extract_param_specs(py_func, texcoord_param):
    sig = inspect.signature(py_func)
    ret_ann = sig.return_annotation
    if ret_ann not in ('RgbF', 'Float3', 'Vector3f', 'Float'):
        raise ValueError(
            f"Mitsuba Texture bridge expects return annotation 'RgbF', "
            f"'Float3', 'Vector3f', or 'Float'; got {ret_ann!r}"
        )

    param_specs = []
    for pname, param in sig.parameters.items():
        if pname in ('sh', texcoord_param):
            continue
        if param.annotation is inspect.Parameter.empty:
            raise ValueError(
                f"Parameter '{pname}' of '{py_func.__name__}' must have a "
                "Metashade type annotation"
            )
        default = (
            None
            if param.default is inspect.Parameter.empty
            else param.default
        )
        param_specs.append((pname, param.annotation, default))
    return param_specs, (ret_ann == 'Float')


def _load_prop_values(props, param_specs, func_name):
    values = {}
    annotations = {}
    for pname, ann, default in param_specs:
        if pname in props:
            raw = props[pname]
        elif default is not None:
            raw = default
        else:
            raise KeyError(
                f"Missing required Mitsuba property '{pname}' for "
                f"Metashade texture '{func_name}'"
            )
        values[pname] = _convert_prop_value(raw, ann)
        annotations[pname] = ann
    return values, annotations


def _param_flags(pname, ann, diff_set):
    is_diff = (
        _is_differentiable_annotation(ann)
        if diff_set is None
        else (pname in diff_set)
    )
    return (
        mi.ParamFlags.Differentiable
        if is_diff
        else mi.ParamFlags.NonDifferentiable
    )


def _tex_init(self, props):
    mi.Texture.__init__(self, props)
    self._param_values, self._param_annotations = _load_prop_values(
        props, self._param_specs, self._py_func.__name__
    )


def _tex_traverse(self, callback):
    for pname, val in self._param_values.items():
        flags = _param_flags(
            pname, self._param_annotations[pname], self._diff_set
        )
        callback.put(pname, val, flags)


def _tex_eval_metashade(self, si):
    sh = generator.Generator(backend=mi)
    kwargs = dict(self._param_values)
    if self._texcoord_param is not None:
        kwargs[self._texcoord_param] = si.uv
    return dtypes.unwrap(sh.call(self._py_func, **kwargs))


def _tex_eval(self, si, active=True):
    del active
    raw = _tex_eval_metashade(self, si)
    if self._is_scalar_return:
        return mi.Color3f(raw, raw, raw)
    return mi.Color3f(raw)


def _tex_eval_1(self, si, active=True):
    del active
    raw = _tex_eval_metashade(self, si)
    if self._is_scalar_return:
        return mi.Float(raw)
    return mi.luminance(mi.Color3f(raw))


def _tex_eval_3(self, si, active=True):
    return self.eval(si, active)


def _tex_is_spatially_varying(self) -> bool:
    return self._texcoord_param is not None


def _tex_repr(self) -> str:
    return f'MetashadeTexture[{self._py_func.__name__}]'


def make_texture_plugin(
    py_func,
    *,
    texcoord_param: str = 'texcoord',
    differentiable_params=None,
):
    """
    Create a ``mitsuba.Texture`` subclass backed by a Metashade function.

    Requires ``mitsuba.set_variant(...)`` to have been called first.

    Args:
        py_func: A Metashade Python shader function with signature
            ``(sh, texcoord: 'Float2', ...) -> 'RgbF' | 'Float3' | 'Float'``.
        texcoord_param: Name of the ``Float2`` parameter bound to ``si.uv``
            (set to ``None`` if the function does not take UV coordinates).
        differentiable_params: Optional iterable of parameter names to expose
            as ``mi.ParamFlags.Differentiable``. By default all float / color /
            vector parameters are marked differentiable.

    Returns:
        A ``mitsuba.Texture`` subclass ready for ``mi.register_texture``.
    """
    param_specs, is_scalar_return = _extract_param_specs(
        py_func, texcoord_param
    )
    diff_set = (
        None if differentiable_params is None else set(differentiable_params)
    )
    return type(
        f'MetashadeTexture_{py_func.__name__}',
        (mi.Texture,),
        {
            '_py_func': staticmethod(py_func),
            '_texcoord_param': texcoord_param,
            '_param_specs': tuple(param_specs),
            '_diff_set': diff_set,
            '_is_scalar_return': is_scalar_return,
            '__init__': _tex_init,
            'traverse': _tex_traverse,
            'eval': _tex_eval,
            'eval_1': _tex_eval_1,
            'eval_3': _tex_eval_3,
            'is_spatially_varying': _tex_is_spatially_varying,
            '__repr__': _tex_repr,
        },
    )


def register_texture(
    plugin_name: str,
    py_func,
    *,
    texcoord_param: str = 'texcoord',
    differentiable_params=None,
):
    """
    Wrap ``py_func`` as a Mitsuba 3 ``mi.Texture`` and register it under
    ``plugin_name`` via ``mi.register_texture``.
    """
    cls = make_texture_plugin(
        py_func,
        texcoord_param=texcoord_param,
        differentiable_params=differentiable_params,
    )
    mi.register_texture(plugin_name, cls)
    return cls
