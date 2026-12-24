# Troubleshooting and FAQ

Solutions for common problems with cleaning, the Data Viewer and the installation.

## Cleaning

### Atomic keeps a data-block that I do not need

- Check **Used By** in the sidebar of the Data Viewer. Something can still use the data-block, such as another scene or a hidden object.
- Check if the data-block has a fake user. Turn it off with **F**.
- Check if the data-block is an asset. Atomic never removes assets as unused data. Clear the asset, or delete the data-block yourself.

### I removed something by mistake

Press **Undo** in the panel or in the Data Viewer.

### Why are meshes not in the panel?

**Nuke** on meshes would remove every mesh object of the project. You can manage meshes in the Data Viewer.

## Data Viewer

### The viewer is slow

Turn off **Render Thumbnails** in the [preferences](preferences.md).

### A thumbnail shows an old state

Thumbnails do not follow later changes. Press the refresh button at the top of the viewer.

### I cannot drop a mesh

- Switch to Object Mode.
- On Linux with Wayland, use the viewer as an editor in the same window. See [Drag and Drop](drag-and-drop.md).

## Installation

### Can I use it with Blender 4 or 5.1?

No. This version needs Blender 5.2 or newer. For older versions, use the [original add-on](https://github.com/grantwilk/atomic-data-manager).

### Can I keep the original add-on installed?

Yes, but disable it. Both add-ons use the same names inside Blender.

### Where do I report a bug?

Use the [contact page](https://mrybrik.com/contact/). Write your Blender version, your operating system and the steps that cause the bug.
