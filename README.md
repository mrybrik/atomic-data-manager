# Atomic Data Manager for Blender 5.2+

Find, inspect and remove unused data in a Blender project, and recover missing
files. This version adds the **Data Viewer**: a window to browse, edit, add and
delete data-blocks.

[Українською](docs/README.uk.md) · [Changes since 1.0.3](CHANGELOG.md)

![The Data Viewer with the materials of a project](docs/images/viewer-materials.png)

## Install

You need Blender 5.2 or newer.

1. Download the [zip of this branch][zip]. Do not unpack it.
2. In Blender, open "Edit > Preferences > Add-ons".
3. Open the menu at the top right and select "Install from Disk".
4. Select the zip.

If you use the original add-on, disable it first.

## Open the add-on

- **Panel:** "Properties > Scene > Atomic Data Manager".
- **Pie menu:** press `D`. You can change the key in the add-on preferences.
- **Data Viewer:** select "Open Data Viewer" in the panel, or "Data Viewer" in
  the pie menu.

## Clean a project

<img src="docs/images/panel.png" align="right" width="307" alt="The panel of the add-on">

1. Select the categories to clean. "Smart Select" selects all categories that
   contain unused data.
2. Select "Clean".
3. Check the list of data-blocks in the dialog and confirm.

"Undo" reverts the last action.

> **Warning:** "Nuke" removes *all* data of the selected categories, also the
> data that is in use.

The magnifier next to a category opens a dialog that shows where a data-block
is used.

"Detect Missing Files" lists missing images and libraries. You can reload,
search for, replace or remove them.

<br clear="right">

## Data Viewer

The left side shows the categories. The number in a badge is the number of
unused data-blocks. The sidebar on the right shows the properties of the
active data-block and what uses it.

### Find

Search by name, or use the filters "Unused", "Missing", "Fake User" and
"Unnamed". The list view shows more data-blocks at once.

![The list view with images](docs/images/viewer-list.png)

### Add

"New" creates a data-block of the current category. "Load" (in "Images") opens image files.
"Append" gets data-blocks from another blend file.

![The dialog to create an image](docs/images/viewer-new.png)

### Edit

Select one or more data-blocks. Then use the buttons at the bottom or the
right-click menu. "Rename" on a selection can find and replace text and add a
prefix or suffix.

![The right-click menu](docs/images/viewer-context.png)

### Delete

A dialog lists what will be removed. If you delete a collection, its objects
move to the parent collection.

![The dialog to delete materials](docs/images/viewer-delete.png)

### Mouse and keys

| Action | Input |
| --- | --- |
| Select | Click, `Ctrl` click, `Shift` click, arrow keys |
| Select all, select none | `A`, `Esc` |
| Search | `Ctrl F` |
| New | `Shift A` |
| Rename | Double click, `F2` |
| Duplicate | `Shift D` |
| Toggle fake user | `F` |
| Delete | `X`, `Delete` |
| Undo | `Ctrl Z` |
| More actions | Right click |
| Size of the cards | `Ctrl` wheel |

## Good to know

- Blender does not save data-blocks without users. New and duplicated ones get
  a fake user for this reason. Collections are linked to the scene instead.
- Assets are never removed as unused data.
- If the thumbnails make Blender slow, turn off "Render Thumbnails" in the
  add-on preferences. Thumbnails are not saved in the blend file.
- Tested with Blender 5.2.6 LTS and 5.3.1 on Linux. Windows and macOS are not
  tested yet.

## Authors and license

- **mrybrik** and **Claude** (Anthropic): Blender 5.2+ version, Data Viewer
- **Remington Creative**: [original add-on][original] (up to 1.0.3)

License: GPL 3.0 or later, see [LICENSE.txt](LICENSE.txt).

[original]: https://github.com/grantwilk/atomic-data-manager
[zip]: https://github.com/mrybrik/atomic-data-manager/archive/refs/heads/blender-5.2.zip
