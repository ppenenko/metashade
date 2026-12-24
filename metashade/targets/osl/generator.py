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

    @staticmethod
    def _format_noise_arg(arg):
        if isinstance(arg, dtypes.Float3) and not isinstance(arg, dtypes.Point3f):
            return f'point({arg})'
        return str(arg)

    def hashnoise(self, *args, return_type=None):
        """Emit a call to OSL's built-in ``hashnoise(...)`` function.

        OSL overloads ``hashnoise`` by return type (``float``, ``color``,
        ``vector``, ``point``, ``normal``), so an explicit cast prefix is
        emitted to disambiguate polymorphic expressions.  3D ``vector``
        arguments (``Float3``) are converted with ``point(...)`` to match
        OSL's ``hashnoise(point)`` signature.
        """
        dtype_factory = self.Float if return_type is None else return_type
        dtype_cls = dtype_factory._get_dtype()
        formatted_args = [self._format_noise_arg(arg) for arg in args]
        arg_str = ', '.join(formatted_args)
        type_name = dtype_cls._get_target_type_name()
        return self._instantiate_dtype(
            dtype_cls,
            f'({type_name})hashnoise({arg_str})'
        )

    def noise(self, noise_type: str, *args, return_type=None, **options):
        """Emit a call to OSL's built-in ``noise(type, ...)`` function.

        OSL overloads ``noise`` by return type (``float``, ``color``,
        ``vector``, ``point``, ``normal``), so an explicit cast prefix is
        emitted to disambiguate polymorphic expressions.  3D ``vector``
        positional arguments (``Float3``) are converted with ``point(...)``
        to match OSL's ``noise(string, point, ...)`` signature.  Keyword
        arguments are emitted as ``"key", value`` option pairs.
        """
        dtype_factory = self.Float if return_type is None else return_type
        dtype_cls = dtype_factory._get_dtype()
        formatted_args = [f'"{noise_type}"']
        formatted_args.extend(self._format_noise_arg(arg) for arg in args)
        for key, value in options.items():
            formatted_args.append(f'"{key}"')
            formatted_args.append(str(value))
        arg_str = ', '.join(formatted_args)
        type_name = dtype_cls._get_target_type_name()
        return self._instantiate_dtype(
            dtype_cls,
            f'({type_name})noise({arg_str})'
        )
