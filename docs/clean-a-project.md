# Clean a Project

The panel in **Properties ▸ Scene ▸ Atomic Data Manager** removes the unused data of whole categories.

![The Atomic Data Manager panel.](images/panel.png "1.2.1")

## Remove unused data

1. Select the categories to clean, or press **Smart Select** to select every category that has unused data.
2. Press **Clean**.
3. Read the list of data-blocks in the dialog and confirm.

If you removed too much, press **Undo**. It reverts the last action.

## What counts as unused

A data-block is unused when nothing in the project uses it. Atomic counts every use that Blender knows of, such as modifiers, Geometry Nodes, brushes, camera backgrounds, custom properties and all scenes.

One **Clean** is enough. If an image is used only by a material that you remove, Atomic removes the image too.

Atomic always keeps assets. It keeps data-blocks with a fake user, unless you turn on **Include Fake Users** in the [preferences](preferences.md).

> **Tip:** **Clean All** in the Data Viewer does the same for all categories. It also removes unused meshes.

## See what uses a data-block

Press the magnifier next to a category. The dialog shows where a data-block is used. You can rename, replace, duplicate or delete the data-block there.

## Nuke

**Nuke** removes *all* data-blocks of the selected categories, also those that are in use. Use it only if you want to strip a file. The dialog lists what it removes before you confirm.
