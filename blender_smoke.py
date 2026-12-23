"""Synthetic integration test. Run in a fresh background Blender process."""
import sys
import tempfile
import json
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import armor
from blender_export import run

data = json.loads(Path(__file__).with_name("examples").joinpath("legs.json").read_text())
bpy.ops.object.armature_add(enter_editmode=True)
arm = bpy.context.object
arm.name = "HipTest"
for key, x in [("L", 1), ("R", -1)]:
    bone = arm.data.edit_bones.new(key)
    bone.head, bone.tail = (x,0,2), (x,0,1)
bpy.ops.object.mode_set(mode="OBJECT")
mesh = bpy.data.meshes.new("Sample")
mesh.from_pydata(data["vertices"], [], data["triangles"])
obj = bpy.data.objects.new("LegTest", mesh)
bpy.context.collection.objects.link(obj)
for name, ids in [("L",[0,1,2]), ("R",[3,4,5])]:
    obj.vertex_groups.new(name=name).add(ids, 1, "REPLACE")
bpy.ops.mesh.primitive_cube_add(size=.4, location=(1,0,.6))
cube = bpy.context.object
with tempfile.TemporaryDirectory() as tmp:
    def export(mode, *args):
        out = Path(tmp)/mode
        run([mode, str(out), "--arm", arm.name, "--mesh", obj.name, *args])
        return out.read_text()
    assert not armor.audit(json.loads(export("legs","--left","L","--right","R")))["issues"]
    assert "L" in json.loads(export("rig"))
    assert json.loads(export("contact","--other",cube.name))["count"] > 0
    assert export("obj").count("f ") == 2
print("PASS Blender synthetic scene")
