# Copyright (c) 2018-2026, Eduardo Rodrigues and Henry Schreiner.
#
# Distributed under the 3-clause BSD license, see accompanying file LICENSE
# or https://github.com/scikit-hep/particle for details.

from __future__ import annotations

__lazy_modules__ = {f"{__spec__.parent}.converters", f"{__spec__.parent}.functions"}

from .converters import LHCbName2PDGIDBiMap
from .functions import from_lhcb_name, to_lhcb_name

__all__ = (
    "LHCbName2PDGIDBiMap",
    "from_lhcb_name",
    "to_lhcb_name",
)


def __dir__() -> tuple[str, ...]:
    return __all__
