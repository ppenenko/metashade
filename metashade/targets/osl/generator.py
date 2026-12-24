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

import metashade.targets._clike.generator as clike
from . import context, dtypes

class Generator(clike.Generator):
    def __init__(self, file_):
        super().__init__(file_)
        self._register_dtypes(dtypes.__name__)

    def Out(self, base_type):
        return context.Out(base_type)

    def InOut(self, base_type):
        return context.InOut(base_type)

    def shader(self, name : str):
        return context.ShaderDecl(self, name)

    entry_point = shader

    def _noise_call(self, func_name: str, *args, return_type=None):
        """Emit a call to an OSL built-in noise function.

        OSL overloads noise functions by return type (``float``, ``color``,
        ``vector``, ``point``, ``normal``), so an explicit cast prefix is
        emitted to disambiguate polymorphic expressions.  3D ``vector``
        arguments (``Float3``) are converted with ``point(...)`` to match
        OSL's ``point``-typed noise signatures.
        """
        dtype_factory = self.Float if return_type is None else return_type
        dtype_cls = dtype_factory._get_dtype()
        formatted_args = [
            f'point({arg})'
            if isinstance(arg, dtypes.Float3) and not isinstance(arg, dtypes.Point3f)
            else str(arg)
            for arg in args
        ]
        arg_str = ', '.join(formatted_args)
        type_name = dtype_cls._get_target_type_name()
        return self._instantiate_dtype(
            dtype_cls,
            f'({type_name}){func_name}({arg_str})'
        )

    def hashnoise(self, *args, return_type=None):
        """Emit a call to OSL's built-in ``hashnoise(...)`` function."""
        return self._noise_call('hashnoise', *args, return_type=return_type)

    def pnoise(self, *args, return_type=None):
        """Emit a call to OSL's built-in ``pnoise(...)`` function."""
        return self._noise_call('pnoise', *args, return_type=return_type)

    def psnoise(self, *args, return_type=None):
        """Emit a call to OSL's built-in ``psnoise(...)`` function."""
        return self._noise_call('psnoise', *args, return_type=return_type)

