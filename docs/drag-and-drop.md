# Drag and Drop

You can drag materials and meshes from the Data Viewer into a 3D Viewport.

![Materials and a mesh are dragged from the viewer into the scene.](images/drag-and-drop.mp4 "1.3.0")

## Drop a material

1. In the Data Viewer, open **Materials**.
2. Drag a material onto an object in the 3D Viewport.
3. Release the mouse button.

The material goes into the material slot of the face under the mouse. If the object has no slot, Atomic adds one.

## Drop a mesh

1. In the Data Viewer, open **Meshes**.
2. Drag a mesh to the place where you want it.
3. Release the mouse button.

Atomic adds a new object that uses the mesh. The object stands on the surface under the mouse, or on the floor.

You can drop meshes only in Object Mode.

## Cancel or undo

- To cancel a drag, press **Esc** or the right mouse button.
- To undo a drop, press **Ctrl+Z**.

## Window or editor

The viewer can be in its own window, or in the same window as the 3D Viewport. To put it in the same window, set the type of an editor to **Atomic Data Viewer**.

> **Note:** On Linux with Wayland, a drag works only inside one window. Use the Data Viewer as an editor there.
