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
Bob Jenkins ``lookup3`` integer hashing helpers matching OpenImageIO / OSL.

References:
    - OpenShadingLanguage ``src/include/OSL/oslnoise.h`` (``bjmix``, ``bjfinal``,
      ``inthash``, ``bits_to_01``)
    - Bob Jenkins ``lookup3.c`` (http://burtleburtle.net/bob/c/lookup3.c)
"""

# 1.0 / (2^32 - 1), matching OSL's ``bits_to_01`` conversion factor.
UINT32_TO_01_SCALE = 1.0 / 0xFFFFFFFF

# Base seed used by OSL's ``inthash``: ``0xdeadbeef + (N << 2) + 13``.
_BJHASH_BASE_SEED = 0xdeadbeef + 13


def inthash_seed(num_keys: int) -> int:
    """Return OSL's ``inthash`` initial seed for *num_keys* uint32 inputs."""
    return (_BJHASH_BASE_SEED + (num_keys << 2)) & 0xFFFFFFFF


def rotl32(x, k: int):
    """Emit a 32-bit left rotation of a ``UInt`` expression by *k* bits."""
    return (x << k) | (x >> (32 - k))


def bjmix(a, b, c) -> None:
    """Emit Bob Jenkins ``bjmix`` in-place on three ``UInt`` lvalues."""
    a -= c
    a ^= rotl32(c, 4)
    c += b

    b -= a
    b ^= rotl32(a, 6)
    a += c

    c -= b
    c ^= rotl32(b, 8)
    b += a

    a -= c
    a ^= rotl32(c, 16)
    c += b

    b -= a
    b ^= rotl32(a, 19)
    a += c

    c -= b
    c ^= rotl32(b, 4)
    b += a


def bjfinal(a, b, c):
    """Emit Bob Jenkins ``bjfinal`` in-place on three ``UInt`` lvalues.

    Returns ``c`` containing the mixed 32-bit hash.
    """
    c ^= b
    c -= rotl32(b, 14)

    a ^= c
    a -= rotl32(c, 11)

    b ^= a
    b -= rotl32(a, 25)

    c ^= b
    c -= rotl32(b, 16)

    a ^= c
    a -= rotl32(c, 4)

    b ^= a
    b -= rotl32(a, 14)

    c ^= b
    c -= rotl32(b, 24)

    return c


def bits_to_01(sh, bits):
    """Convert a ``UInt`` hash value to a ``Float`` in ``[0, 1]``."""
    return bits.static_cast(sh.Float) * UINT32_TO_01_SCALE
