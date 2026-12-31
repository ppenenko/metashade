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
Single-source Metashade re-implementations of MaterialX ``stdlib`` Math &
Geometry source-code nodes for both ``genglsl`` and ``genosl``.

Overridden stock MaterialX ``nodedef`` elements (9 total):

- ``rotate2d``: ``ND_rotate2d_vector2``
- ``rotate3d``: ``ND_rotate3d_vector3``
- ``normalmap``: ``ND_normalmap_vector2``, ``ND_normalmap_float``
- ``transformmatrix``: ``ND_transformmatrix_vector2M3``,
  ``ND_transformmatrix_vector3M4``
- ``creatematrix``: ``ND_creatematrix_vector3_matrix33``,
  ``ND_creatematrix_vector3_matrix44``, ``ND_creatematrix_vector4_matrix44``

Notes on GLSL vs OSL conventions:

- **normalmap**: In MaterialX 1.39+, ``normalmap`` is split into
  ``ND_normalmap_float`` and ``ND_normalmap_vector2`` taking tangent-space
  ``normal``, ``tangent``, and ``bitangent`` inputs directly (replacing the
  legacy ``space`` string/enum parameter from MaterialX 1.38).  Zero-vector
  inputs fall back to ``(0, 0, 1)`` before mapping to world space.
- **Matrix representation**: MaterialX uses row-vector multiplication
  (``v' = v * M``).  GLSL represents ``matrix33``/``matrix44`` as column-major
  ``mat3``/``mat4`` storing MaterialX rows in GLSL columns so ``M * v`` yields
  the MaterialX product.  OSL only has a row-major 4x4 ``matrix`` type, so
  MaterialX's ``genosl`` target represents both ``matrix33`` (embedded in the
  upper-left 3x3 with ``[3][3] = 1.0``) and ``matrix44`` as ``matrix`` and
  computes ``v * M`` via ``transform(M, v)``.  For
  ``ND_transformmatrix_vector3M4``, ``genosl`` uses MaterialX's
  ``vector4.h`` overload ``transform(matrix, vector4(in.x, in.y, in.z, 1.0))``
  so affine translation is applied without projective division, matching
  GLSL's ``(M * vec4(in, 1.0)).xyz`` identically.
"""

from __future__ import annotations

from metashade.mtlx.generate import GeneratorContext

OVERRIDDEN_NODEDEFS: dict[str, str] = {
    'ND_rotate2d_vector2': 'mx_metashade_rotate2d_vector2',
    'ND_rotate3d_vector3': 'mx_metashade_rotate3d_vector3',
    'ND_normalmap_vector2': 'mx_metashade_normalmap_vector2',
    'ND_normalmap_float': 'mx_metashade_normalmap_float',
    'ND_transformmatrix_vector2M3': 'mx_metashade_transformmatrix_vector2M3',
    'ND_transformmatrix_vector3M4': 'mx_metashade_transformmatrix_vector3M4',
    'ND_creatematrix_vector3_matrix33': (
        'mx_metashade_creatematrix_vector3_matrix33'
    ),
    'ND_creatematrix_vector3_matrix44': (
        'mx_metashade_creatematrix_vector3_matrix44'
    ),
    'ND_creatematrix_vector4_matrix44': (
        'mx_metashade_creatematrix_vector4_matrix44'
    ),
}


def generate_rotate2d(ctx: GeneratorContext) -> None:
    """Emit ``ND_rotate2d_vector2`` override into *ctx*."""
    sh = ctx._sh
    func_name = OVERRIDDEN_NODEDEFS['ND_rotate2d_vector2']
    doc = 'Rotate a vector2 value about the origin (degrees).'

    with sh.function(func_name, doc=doc)(
        in_=sh.Float2,
        amount=sh.Float,
        out_=sh.Out(sh.Float2),
    ):
        sh.rotation_radians = sh.amount.radians()
        sh.sa = sh.rotation_radians.sin()
        sh.ca = sh.rotation_radians.cos()
        sh.out_ = sh.Float2((
            sh.ca * sh.in_.x + sh.sa * sh.in_.y,
            -sh.sa * sh.in_.x + sh.ca * sh.in_.y,
        ))

    ctx.add_node_impl(
        func_name=func_name,
        mx_doc_string=doc,
        nodedef_name='ND_rotate2d_vector2',
    )


def generate_rotate3d(ctx: GeneratorContext) -> None:
    """Emit ``ND_rotate3d_vector3`` override into *ctx*."""
    sh = ctx._sh
    func_name = OVERRIDDEN_NODEDEFS['ND_rotate3d_vector3']
    doc = 'Rotate a vector3 value about an axis using Rodrigues formula.'

    with sh.function(func_name, doc=doc)(
        in_=sh.Float3,
        amount=sh.Float,
        axis=sh.Float3,
        out_=sh.Out(sh.Float3),
    ):
        # MaterialX follows row-vector v' = v * M, so cross(in, axis) is
        # reversed relative to column-vector Rodrigues formula.
        sh.n_axis = sh.axis.normalize()
        sh.rotation_radians = sh.amount.radians()
        sh.s = sh.rotation_radians.sin()
        sh.c = sh.rotation_radians.cos()
        sh.oc = sh.Float(1.0) - sh.c
        sh.out_ = (
            sh.in_ * sh.c
            + sh.in_.cross(sh.n_axis) * sh.s
            + sh.n_axis * sh.n_axis.dot(sh.in_) * sh.oc
        )

    ctx.add_node_impl(
        func_name=func_name,
        mx_doc_string=doc,
        nodedef_name='ND_rotate3d_vector3',
    )


def generate_normalmap(ctx: GeneratorContext) -> None:
    """Emit ``ND_normalmap_vector2`` and ``ND_normalmap_float`` overrides."""
    sh = ctx._sh

    vec2_func = OVERRIDDEN_NODEDEFS['ND_normalmap_vector2']
    vec2_doc = (
        'Transform a tangent-space normalmap sample with vector2 scale '
        'into world space.'
    )
    with sh.function(vec2_func, doc=vec2_doc)(
        in_=sh.Float3,
        scale=sh.Float2,
        normal=sh.Float3,
        tangent=sh.Float3,
        bitangent=sh.Float3,
        out_=sh.Out(sh.Float3),
    ):
        sh.v = sh.Float3((0.0, 0.0, 1.0))
        with sh.if_(sh.in_.dot(sh.in_) != 0.0):
            sh.v = 2.0 * sh.in_ - sh.Float3(1.0)
        sh.mapped = (
            sh.tangent * sh.v.x * sh.scale.x
            + sh.bitangent * sh.v.y * sh.scale.y
            + sh.normal * sh.v.z
        )
        sh.out_ = sh.mapped.normalize()

    ctx.add_node_impl(
        func_name=vec2_func,
        mx_doc_string=vec2_doc,
        nodedef_name='ND_normalmap_vector2',
    )

    float_func = OVERRIDDEN_NODEDEFS['ND_normalmap_float']
    float_doc = (
        'Transform a tangent-space normalmap sample with float scale '
        'into world space.'
    )
    with sh.function(float_func, doc=float_doc)(
        in_=sh.Float3,
        scale=sh.Float,
        normal=sh.Float3,
        tangent=sh.Float3,
        bitangent=sh.Float3,
        out_=sh.Out(sh.Float3),
    ):
        getattr(sh, vec2_func)(
            in_=sh.in_,
            scale=sh.Float2((sh.scale, sh.scale)),
            normal=sh.normal,
            tangent=sh.tangent,
            bitangent=sh.bitangent,
            out_=sh.out_,
        )

    ctx.add_node_impl(
        func_name=float_func,
        mx_doc_string=float_doc,
        nodedef_name='ND_normalmap_float',
    )


def generate_transformmatrix(ctx: GeneratorContext) -> None:
    """Emit ``ND_transformmatrix_vector2M3`` and
    ``ND_transformmatrix_vector3M4`` overrides.
    """
    sh = ctx._sh

    v2_func = OVERRIDDEN_NODEDEFS['ND_transformmatrix_vector2M3']
    v2_doc = 'Transform a vector2 by a matrix33 (homogeneous z = 1).'
    with sh.function(v2_func, doc=v2_doc)(
        in_=sh.Float2,
        mat=sh.Float3x3,
        out_=sh.Out(sh.Float2),
    ):
        sh.res = sh.mat.mul(sh.Float3((sh.in_.x, sh.in_.y, 1.0)))
        sh.out_ = sh.Float2((sh.res.x, sh.res.y))

    ctx.add_node_impl(
        func_name=v2_func,
        mx_doc_string=v2_doc,
        nodedef_name='ND_transformmatrix_vector2M3',
    )

    v3_func = OVERRIDDEN_NODEDEFS['ND_transformmatrix_vector3M4']
    v3_doc = 'Transform a vector3 by a matrix44 (homogeneous w = 1).'
    with sh.function(v3_func, doc=v3_doc)(
        in_=sh.Float3,
        mat=sh.Float4x4,
        out_=sh.Out(sh.Float3),
    ):
        sh.res = sh.mat.mul(sh.Float4((sh.in_.x, sh.in_.y, sh.in_.z, 1.0)))
        sh.out_ = sh.Float3((sh.res.x, sh.res.y, sh.res.z))

    ctx.add_node_impl(
        func_name=v3_func,
        mx_doc_string=v3_doc,
        nodedef_name='ND_transformmatrix_vector3M4',
    )


def generate_creatematrix(ctx: GeneratorContext) -> None:
    """Emit all three ``creatematrix`` nodedef overrides into *ctx*."""
    sh = ctx._sh

    m33_func = OVERRIDDEN_NODEDEFS['ND_creatematrix_vector3_matrix33']
    m33_doc = 'Create a matrix33 from three vector3 rows.'
    with sh.function(m33_func, doc=m33_doc)(
        in1=sh.Float3,
        in2=sh.Float3,
        in3=sh.Float3,
        out_=sh.Out(sh.Float3x3),
    ):
        sh.out_ = sh.Float3x3((
            sh.in1.x, sh.in1.y, sh.in1.z,
            sh.in2.x, sh.in2.y, sh.in2.z,
            sh.in3.x, sh.in3.y, sh.in3.z,
        ))

    ctx.add_node_impl(
        func_name=m33_func,
        mx_doc_string=m33_doc,
        nodedef_name='ND_creatematrix_vector3_matrix33',
    )

    m34_func = OVERRIDDEN_NODEDEFS['ND_creatematrix_vector3_matrix44']
    m34_doc = 'Create an affine matrix44 from four vector3 rows.'
    with sh.function(m34_func, doc=m34_doc)(
        in1=sh.Float3,
        in2=sh.Float3,
        in3=sh.Float3,
        in4=sh.Float3,
        out_=sh.Out(sh.Float4x4),
    ):
        sh.out_ = sh.Float4x4((
            sh.in1.x, sh.in1.y, sh.in1.z, 0.0,
            sh.in2.x, sh.in2.y, sh.in2.z, 0.0,
            sh.in3.x, sh.in3.y, sh.in3.z, 0.0,
            sh.in4.x, sh.in4.y, sh.in4.z, 1.0,
        ))

    ctx.add_node_impl(
        func_name=m34_func,
        mx_doc_string=m34_doc,
        nodedef_name='ND_creatematrix_vector3_matrix44',
    )

    m44_func = OVERRIDDEN_NODEDEFS['ND_creatematrix_vector4_matrix44']
    m44_doc = 'Create a matrix44 from four vector4 rows.'
    with sh.function(m44_func, doc=m44_doc)(
        in1=sh.Float4,
        in2=sh.Float4,
        in3=sh.Float4,
        in4=sh.Float4,
        out_=sh.Out(sh.Float4x4),
    ):
        sh.out_ = sh.Float4x4((
            sh.in1.x, sh.in1.y, sh.in1.z, sh.in1.w,
            sh.in2.x, sh.in2.y, sh.in2.z, sh.in2.w,
            sh.in3.x, sh.in3.y, sh.in3.z, sh.in3.w,
            sh.in4.x, sh.in4.y, sh.in4.z, sh.in4.w,
        ))

    ctx.add_node_impl(
        func_name=m44_func,
        mx_doc_string=m44_doc,
        nodedef_name='ND_creatematrix_vector4_matrix44',
    )


def generate_all(ctx: GeneratorContext) -> None:
    """Emit all Math & Geometry stdlib overrides into *ctx*."""
    generate_rotate2d(ctx)
    generate_rotate3d(ctx)
    generate_normalmap(ctx)
    generate_transformmatrix(ctx)
    generate_creatematrix(ctx)
