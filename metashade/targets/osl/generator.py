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

import metashade.targets._clike.arrays as clike_arrays
import metashade.targets._clike.generator as clike
import metashade.targets._clike.struct as clike_struct
from . import context, dtypes

class Generator(clike.Generator):
    _supports_multidim_arrays = False
    _supports_array_copy_init = False

    def __init__(self, file_):
        super().__init__(file_)
        self._register_dtypes(dtypes.__name__)

    def _validate_array_dims(self, dims):
        if len(dims) > 1:
            raise NotImplementedError(
                "Multi-dimensional arrays are not supported in OSL"
            )

    def _validate_array_element_type(self, element_type):
        if issubclass(element_type, clike_struct.Struct):
            for member_def in element_type._member_defs.values():
                if issubclass(member_def.dtype, clike_arrays.ArrayBase):
                    raise NotImplementedError(
                        "OSL does not support arrays of structs containing "
                        "array fields"
                    )

    def _format_struct_ctor(self, type_name, member_strs):
        return '{' + ', '.join(member_strs) + '}'

    def Out(self, base_type):
        return context.Out(base_type)

    def InOut(self, base_type):
        return context.InOut(base_type)

    def shader(self, name : str):
        return context.ShaderDecl(self, name)

    entry_point = shader
