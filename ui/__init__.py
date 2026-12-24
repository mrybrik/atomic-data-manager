# SPDX-FileCopyrightText: 2019 Remington Creative
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Part of Atomic Data Manager. Modified in 2026 for Blender 5.2+ (see CHANGELOG.md).

"""User interface."""

from . import preferences_ui
from . import main_panel_ui
from . import stats_panel_ui
from . import inspect_ui
from . import missing_file_ui
from . import pie_menu_ui

modules = (
    preferences_ui,
    main_panel_ui,
    stats_panel_ui,
    inspect_ui,
    missing_file_ui,
    pie_menu_ui,
)


def register():
    for module in modules:
        module.register()


def unregister():
    for module in reversed(modules):
        module.unregister()
