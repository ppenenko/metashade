# Copyright 2025 Pavlo Penenko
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

from metashade.targets._clike.dtypes import BaseType, Int


def normalize_dims(dims) -> tuple[int, ...]:
    """Normalize and validate array dimensions into a non-empty tuple of positive ints."""
    if isinstance(dims, int) and not isinstance(dims, bool):
        dims = (dims,)
    elif isinstance(dims, tuple):
        pass
    else:
        raise TypeError(
            f"Array dimensions must be an int or tuple of ints, "
            f"got '{type(dims).__name__}'"
        )

    if len(dims) == 0:
        raise ValueError("Array dimensions must not be empty")

    for dim in dims:
        if not isinstance(dim, int) or isinstance(dim, bool):
            raise TypeError(
                f"Array dimension must be an int, got '{type(dim).__name__}'"
            )
        if dim <= 0:
            raise ValueError(
                f"Array dimensions must be positive integers, got {dim}"
            )

    return dims


class ArrayBase(BaseType):
    _sh = None
    _element_type = None
    _dims = None

    def __init__(self, _=None):
        self._is_initializer_list = False
        if isinstance(_, (list, tuple)):
            super().__init__(None)
            self._sh = self.__class__._sh
            self._expression = self._format_sequence_init(_)
            self._is_initializer_list = True
        else:
            super().__init__(_)
            self._sh = self.__class__._sh

    def _bind(self, sh, name, allow_init):
        super()._bind(sh, name, allow_init)
        self._is_initializer_list = False

    @classmethod
    def _get_sub_element_type(cls):
        if len(cls._dims) == 1:
            return cls._element_type
        return cls._sh.array(cls._element_type, cls._dims[1:])

    def _format_sequence_init(self, values) -> str:
        expected_len = self._dims[0]
        if len(values) != expected_len:
            raise ValueError(
                f"Expected {expected_len} elements for "
                f"'{type(self).__name__}', got {len(values)}"
            )

        sub_type = self._get_sub_element_type()
        elem_strs = []
        for item in values:
            ref = sub_type._get_value_ref(item)
            if ref is not None:
                elem_strs.append(str(ref))
            elif len(self._dims) > 1 and isinstance(item, (list, tuple)):
                elem_strs.append(str(sub_type(item)))
            else:
                raise TypeError(
                    f"Cannot initialize element of '{type(self).__name__}' "
                    f"(expected '{sub_type.__name__}') from "
                    f"'{type(item).__name__}'"
                )

        return self._sh._format_array_init(
            self._element_type._get_target_type_name(),
            self._dims,
            elem_strs
        )

    def _format_index(self, index) -> str:
        if isinstance(index, int) and not isinstance(index, bool):
            if index < 0 or index >= self._dims[0]:
                raise IndexError(
                    f"Array index {index} out of bounds for "
                    f"dimension {self._dims[0]}"
                )
            return str(index)
        if isinstance(index, Int):
            return str(index)
        raise TypeError(
            f"Array index must be an int or Int, got '{type(index).__name__}'"
        )

    def __len__(self) -> int:
        return self._dims[0]

    def __getitem__(self, index):
        index_str = self._format_index(index)
        elem_expr = f'{self}[{index_str}]'
        if len(self._dims) == 1:
            result = self._sh._instantiate_dtype(
                self._element_type,
                elem_expr
            )
        else:
            sub_array_cls = self._get_sub_element_type()
            result = sub_array_cls(elem_expr)

        if self._is_lvalue:
            result._set_lvalue(True)
        return result

    def __setitem__(self, index, value):
        if not self._is_lvalue:
            raise RuntimeError("Can't modify an rvalue")
        element = self[index]
        element._assign(value)

    def _assign(self, value):
        if (
            getattr(value, '_is_initializer_list', False)
            and not self._sh._supports_array_literal_expr
        ):
            raise RuntimeError(
                "Assigning an array initializer list after declaration is "
                "not supported on this target; initialize at declaration "
                "or assign elements individually"
            )
        super()._assign(value)

    def _define(
        self, sh, identifier,
        allow_init = True,
        semantic = None,
        register = None,
        qualifier = None
    ):
        is_init_list = self._is_initializer_list
        self._bind(sh, identifier, allow_init)
        if (
            self._expression is not None
            and not is_init_list
            and not sh._supports_array_copy_init
        ):
            self.__class__._emit_def(
                sh, self._name,
                initializer = None,
                semantic = semantic,
                register = register,
                qualifier = qualifier
            )
            sh._emit(';\n')
            sh._emit_indent()
            sh._emit(f'{self._name} = {self._expression}')
        else:
            self.__class__._emit_def(
                sh, self._name,
                initializer = self._expression,
                semantic = semantic,
                register = register,
                qualifier = qualifier
            )

    @classmethod
    def _emit_def(
        cls, sh, identifier,
        semantic = None,
        register : int = None,
        initializer = None,
        qualifier = None
    ):
        BaseType._emit_qualifier(sh, qualifier)

        sh._emit(
            sh._format_array_decl(
                cls._element_type._get_target_type_name(),
                identifier,
                cls._dims
            )
        )

        cls._emit_semantic(sh, semantic)
        cls._emit_register(sh, register)

        if initializer is not None:
            sh._emit(f' = {initializer}')


def create_array(element_type, dims, sh=None, class_name=None):
    dims = normalize_dims(dims)
    if class_name is None:
        dims_suffix = 'x'.join(str(d) for d in dims)
        class_name = f"Array_{element_type.__name__}_{dims_suffix}"
    array_class = type(
        class_name,
        (ArrayBase,),
        {
            "_sh": sh,
            "_element_type": element_type,
            "_dims": dims
        }
    )
    return array_class