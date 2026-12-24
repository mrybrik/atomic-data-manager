# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""Operators."""

from . import main_ops
from . import direct_use_ops
from . import inspect_ops
from . import missing_file_ops

modules = (main_ops, direct_use_ops, inspect_ops, missing_file_ops)


def register():
    for module in modules:
        module.register()


def unregister():
    for module in reversed(modules):
        module.unregister()
