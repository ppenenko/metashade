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

"""Metashade single-source re-implementations of MaterialX stdlib nodes."""

from metashade.mtlx.stdlib.patterns import (
    FLAKE_NODES,
    FUNC_PREFIX,
    OVERRIDDEN_NODEDEFS,
    PATTERN_TYPES,
    RAMP_NODES,
    SPLIT_NODES,
    func_name_for_nodedef,
    generate_flakes,
    generate_patterns,
    generate_ramps_and_splits,
)

__all__ = [
    'FLAKE_NODES',
    'FUNC_PREFIX',
    'OVERRIDDEN_NODEDEFS',
    'PATTERN_TYPES',
    'RAMP_NODES',
    'SPLIT_NODES',
    'func_name_for_nodedef',
    'generate_flakes',
    'generate_patterns',
    'generate_ramps_and_splits',
]
