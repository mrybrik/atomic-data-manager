# SPDX-FileCopyrightText: 2026 mrybrik
# SPDX-License-Identifier: GPL-3.0-or-later

"""The Data Viewer: a window to browse and edit the data-blocks.

It's a node editor with a node tree type of its own, the only kind of editor
an add-on can define. The main region is drawn by canvas.py; the sidebar
consists of regular panels, so editing properties works as everywhere else.
"""

from . import state
from . import actions
from . import events
from . import canvas
from . import drag
from . import sidebar
from . import updates

modules = (state, actions, drag, events, canvas, sidebar, updates)


def register():
    for module in modules:
        module.register()


def unregister():
    for module in reversed(modules):
        module.unregister()
