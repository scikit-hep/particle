# Copyright (c) 2018-2026, Eduardo Rodrigues and Henry Schreiner.
#
# Distributed under the 3-clause BSD license, see accompanying file LICENSE
# or https://github.com/scikit-hep/particle for details.


from __future__ import annotations

__lazy_modules__ = {f"{__spec__.parent}.pythiaid"}

from .pythiaid import PythiaID

__all__ = ("PythiaID",)


def __dir__() -> tuple[str, ...]:
    return __all__
