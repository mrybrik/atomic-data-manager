# Changes since Atomic Data Manager 1.0.3

## Ported

- Packaged as an extension; requires Blender 5.2.
- Works with the compositor node groups and library API of Blender 5.

## Fixed: loss of data

- *Clean* removed data that is used by Geometry Nodes, light nodes, image
  empties, camera backgrounds, brush masks, the compositor of other scenes,
  custom properties, etc. All usage that Blender knows of counts now.
- *Clean* removed empty collections that are in use, e.g. by a modifier.
- *Remove Missing Files* removed generated and packed images.
- *Reload Missing Files* discarded unsaved changes of painted images.
- Linked data-blocks could be confused with local ones of the same name.
- *Undo* didn't revert exactly the last action of the add-on.
- Assets are always kept, even with *Include Fake Users*.

## Fixed: other

- One *Clean* is enough: data that is only used by other data that is being
  removed is removed too.
- The number of unnamed materials was that of the lights.
- The preferences could show the hotkey of another add-on.
- Replacing a node group by one that contains it is refused.
- Dialogs list all users, including objects that use a node group.

## Added

- The data viewer (1.2.0).
- Drag materials and meshes from the viewer into the scene (1.3.0).
- Meshes in the viewer, with thumbnails (1.3.0).
- *Search for Missing Files* and *Specify Replacement File*, which were only
  placeholders.

## Fixed in 1.3.1

- Blender could freeze for seconds, again and again, if images are on a network
  drive that isn't connected. The panel, the viewer and the check after opening
  a project look for the files in the background now.
- The sidebar of a new viewer window opens on the *Atomic* tab.

## Removed

- The updater: it would have replaced this version with the original.
- The recurring "Support Me" popup, and the link in the preferences (1.3.0):
  the website doesn't exist anymore.

## Faster (1.3.0)

Measured in Blender 5.2.6 with 5000 materials and 5000 meshes, without a
graphics card:

| Data viewer | 1.2.1 | 1.3.0 |
| --- | --- | --- |
| Redraw, time that blocks Blender | 40 ms | 5 ms |
| Redraw, including the drawing itself | 45 ms | 24 ms |
| Update after a change of the data | 190 ms | 90 ms |

- The viewer is drawn with one draw call, plus one for each thumbnail. It took
  one for each shape and each text before.
- Dialogs with very long lists show the first 80 names of each category.
