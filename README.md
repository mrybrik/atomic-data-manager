# Atomic Data Manager 1.2.1 for Blender 5.2+

Finds, inspects and removes unused data-blocks and recovers missing files.
This is a modified version of [Atomic Data Manager 1.0.3][original] by
Remington Creative, licensed under the GPL 3.0 or later (see LICENSE.txt).

**Install:** drag the zip into Blender, or use *Preferences > Add-ons >
Install from Disk*. The panel is in *Properties > Scene*; the pie menu opens
with *D* (the hotkey can be changed in the add-on preferences).

## Authors

- **mrybrik** and **Claude** (Anthropic): Blender 5.2+ version, Data Viewer
- **Remington Creative**: original add-on (up to 1.0.3)

## Data Viewer

*Open Data Viewer* in the panel or the pie menu opens a window with all
collections, images, lights, materials, node groups, particles, textures and
worlds as cards or as a list. The sidebar shows the properties and the users
of the active one.

| Action | Mouse and keys |
| --- | --- |
| Select | Click, Ctrl/Shift click, arrows, A, Esc |
| Add, or load from a file | *New* (Shift A), *Append* / *Load* |
| Rename, one or many | Double click, F2 |
| Duplicate | Shift D |
| Toggle fake user | F |
| Delete | X, Delete |
| Undo | Ctrl Z |
| Replace, assign, select objects | Right click |
| Search | Ctrl F |
| Card size | Ctrl wheel |

Deleting a collection moves its objects to the parent collection. New and
duplicated data-blocks get a fake user, as Blender doesn't save data
without users. *Render Thumbnails* in the preferences turns off the previews
of materials etc. in case they make Blender slow. They are never saved to the
blend file.

## Changes since 1.0.3

Ported
- Packaged as an extension; requires Blender 5.2.
- Works with the compositor node groups and library API of Blender 5.

Fixed: loss of data
- *Clean* removed data that is used by Geometry Nodes, light nodes, image
  empties, camera backgrounds, brush masks, the compositor of other scenes,
  custom properties, etc. All usage that Blender knows of counts now.
- *Clean* removed empty collections that are in use, e.g. by a modifier.
- *Remove Missing Files* removed generated and packed images.
- *Reload Missing Files* discarded unsaved changes of painted images.
- Linked data-blocks could be confused with local ones of the same name.
- *Undo* didn't revert exactly the last action of the add-on.
- Assets are always kept, even with *Include Fake Users*.

Fixed: other
- One *Clean* is enough: data that is only used by other data that is being
  removed is removed too.
- The number of unnamed materials was that of the lights.
- The preferences could show the hotkey of another add-on.
- Replacing a node group by one that contains it is refused.
- Dialogs list all users, including objects that use a node group.

Added
- The data viewer (1.2.0).
- *Search for Missing Files* and *Specify Replacement File*, which were only
  placeholders.

Removed
- The updater: it would have replaced this version with the original.
- The recurring "Support Me" popup. The link is in the preferences.

[original]: https://github.com/grantwilk/atomic-data-manager
