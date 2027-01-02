"""Run the add-on in a headless Blender (the `bpy` module, or `blender -b --python`)."""
from __future__ import annotations
import os
import sys


def start():
    """An empty Blender with the add-on registered. Returns the add-on's module."""
    import bpy
    p = os.path.join(bpy.utils.resource_path("LOCAL"), "python", "lib", f"python{sys.version_info.major}.{sys.version_info.minor}", "site-packages")
    if os.path.isdir(p) and p not in sys.path: sys.path.append(p)      # the bpy wheel keeps Blender's own USD here
    import importlib
    importlib.invalidate_caches(); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender")); import x3d_omniverse as X
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not getattr(X.X3D_USDHook, "is_registered", False): X.register()
    s = bpy.context.scene; s.unit_settings.system = "METRIC"; s.unit_settings.scale_length = 1.0; s.gravity = (0, 0, -9.81); return X


def write(path, **kw):
    """Blender's own USD export, with the add-on's hook."""
    import bpy
    r = bpy.ops.wm.usd_export(filepath=str(path), root_prim_path="/World", export_materials=True, generate_preview_surface=True, export_custom_properties=False, convert_world_material=False, evaluation_mode="VIEWPORT", **kw)
    if "FINISHED" not in r: raise RuntimeError("Blender did not write the file")
    return path
