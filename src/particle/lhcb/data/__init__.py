# Copyright (c) 2018-2026, Eduardo Rodrigues and Henry Schreiner.
#
# Distributed under the 3-clause BSD license, see accompanying file LICENSE
# or https://github.com/scikit-hep/particle for details.

from __future__ import annotations

__lazy_modules__ = {"importlib.resources.abc"}

from importlib import resources
from importlib.resources.abc import Traversable

__all__ = ("basepath",)


basepath: Traversable = resources.files(__name__)


def __dir__() -> tuple[str, ...]:
    return __all__
