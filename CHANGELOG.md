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
- *Search for Missing Files* and *Specify Replacement File*, which were only
  placeholders.

## Removed

- The updater: it would have replaced this version with the original.
- The recurring "Support Me" popup. The link is in the preferences.
