# Data Viewer

The Data Viewer shows the data-blocks of your project in a window of its own. You can browse, edit, add and delete them there.

To open it, press **Open Data Viewer** in the panel, or select **Data Viewer** in the pie menu. You can also set the type of any editor to **Atomic Data Viewer**.

![The Data Viewer: categories on the left, data-blocks in the middle, properties on the right.](images/viewer-materials.png "1.3.0")

| Area | What it holds |
|---|---|
| **Left** | The categories with the number of data-blocks, and the buttons **Clean All**, **Missing Files** and **Undo** |
| **Middle** | The data-blocks of the category, the search field and the filters |
| **Right** | The sidebar: name, properties, and **Used By** |

## Find data-blocks

Type in the search field, or press **Ctrl+F**. The filters show only a part of the category:

| Filter | Shows |
|---|---|
| **Unused** | Data-blocks that nothing uses |
| **Missing** | Data-blocks whose file does not exist |
| **Fake User** | Data-blocks with a fake user |
| **Unnamed** | Data-blocks that still have a default name, such as "Material.001" |

The list view shows more data-blocks at once.

![The list view with images.](images/viewer-list.png "1.3.0")

## Add data-blocks

- **New** creates a data-block of the current category.
- **Load** opens image files. This button is in **Images**.
- **Append** gets data-blocks from another blend file.

![The dialog to create an image.](images/viewer-new.png "1.3.0")

> **Note:** Blender does not save data-blocks without users. New and duplicated data-blocks get a fake user for this reason. Collections are linked to the scene instead.

## Edit data-blocks

Select one or more data-blocks. Then use the buttons at the bottom, or the right-click menu.

| Action | What it does |
|---|---|
| **Rename** | Gives a new name. On a selection, it can find and replace text and add a prefix or suffix. |
| **Duplicate** | Makes a copy. |
| **Replace** | Uses another data-block wherever the selected ones are used. |
| **Fake User** | Turns the fake user on or off. |
| **Objects** | Selects the objects of the scene that use the data-block. |

![The right-click menu.](images/viewer-context.png "1.3.0")

## Delete data-blocks

1. Select the data-blocks.
2. Press **X**.
3. Read the list in the dialog and confirm.

If you delete a collection, its objects move to the parent collection.

> **Note:** If you delete a mesh, Blender also removes the objects that use it. The dialog warns you.

![The dialog to delete materials.](images/viewer-delete.png "1.3.0")

## Mouse and keys

| Action | Input |
|---|---|
| Select | Click, **Ctrl** click, **Shift** click, arrow keys |
| Select all, select none | **A**, **Esc** |
| Use in the scene | Drag a material or a mesh to a 3D Viewport |
| Search | **Ctrl+F** |
| New | **Shift+A** |
| Rename | Double click, **F2** |
| Duplicate | **Shift+D** |
| Toggle fake user | **F** |
| Delete | **X**, **Delete** |
| Undo | **Ctrl+Z** |
| More actions | Right click |
| Size of the cards | **Ctrl** and mouse wheel |
