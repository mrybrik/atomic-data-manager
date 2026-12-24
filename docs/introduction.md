# Introduction

**Atomic Data Manager** is a free Blender add-on that finds, shows and removes the unused data in your project.

A Blender file collects data that nothing uses anymore: old materials, test images, node groups from appended assets. Atomic lists it by category, shows what uses each data-block, and removes only what you confirm.

This version is made for Blender 5.2 and newer. It adds the **Data Viewer**, a window where you browse, edit, add and delete data-blocks, and drag materials and meshes into the scene.

![The Data Viewer with the materials of a project. Unused materials have a badge.](images/viewer-materials.png "1.3.0")

## Features

- **Data Viewer.** All data-blocks of a category as thumbnails or as a list, with search and filters.
- **Drag and drop.** Drag a material onto an object, or a mesh onto a surface.
- **Clean.** Remove the unused data of the categories you select, in one step.
- **Used By.** See which objects, materials and scenes use a data-block before you delete it.
- **Missing files.** Reload, search for, replace or remove missing images and libraries.
- **Pie menu.** Reach every action from the 3D Viewport.

## What it manages

| Category | Panel | Data Viewer |
|---|---|---|
| Collections, Images, Lights, Materials, Node Groups, Particles, Textures, Worlds | Yes | Yes |
| Meshes | No | Yes |

The panel does not touch meshes, because "remove all meshes" would remove every mesh object of the project.

## Requirements

| | |
|---|---|
| Blender | 5.2 or newer |
| Tested on | Blender 5.2.6 LTS and 5.3.1, on Linux |
| Price | Free, open source (GPL 3.0 or later) |

> **Note:** Windows and macOS are not tested yet. If something does not work there, please [tell me](https://mrybrik.com/contact/).

## Terms used in this guide

| Term | Meaning |
|---|---|
| **Data-block** | One item of Blender data, such as a material, an image or a mesh. |
| **Category** | All data-blocks of one type. |
| **Unused** | Nothing in the project uses the data-block. |
| **Fake user** | A mark that tells Blender to save a data-block even if nothing uses it. |

## Authors and license

The original add-on is by **Remington Creative** (up to version 1.0.3). The version for Blender 5.2+ and the Data Viewer are by **mrybrik** and **Claude** (Anthropic).

The source code is on [GitHub](https://github.com/mrybrik/atomic-data-manager).
