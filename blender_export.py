"""Run inside Blender after opening your working file. See README.md."""
import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree


def rig(obj):
    return {bone.name: {
        "matrix": [x for row in bone.matrix_local for x in row],
        "parent": bone.parent.name if bone.parent else None
    } for bone in obj.data.bones}


def legs(obj, arm, left, right):
    # Group by ancestry, so boots and toe bones follow the appropriate hip.
    groups = {}
    for key, name in (("L", left), ("R", right)):
        bone = arm.data.bones[name]
        for child in [bone, *bone.children_recursive]:
            if child.name in groups:
                raise ValueError("hip subtrees must be disjoint")
            groups[child.name] = key
    transform = arm.matrix_world.inverted() @ obj.matrix_world
    deform = {b.name for b in arm.data.bones if b.use_deform}
    weights = []
    for vertex in obj.data.vertices:
        w = {}
        for influence in vertex.groups:
            name = obj.vertex_groups[influence.group].name
            if name in deform:
                side = groups.get(name, "fixed")
                w[side] = w.get(side, 0) + influence.weight
        weights.append(w)
    obj.data.calc_loop_triangles()
    return {
        "vertices": [list(transform @ v.co) for v in obj.data.vertices],
        "weights": weights,
        "triangles": [list(t.vertices) for t in obj.data.loop_triangles],
        "hips": {"L": list(arm.data.bones[left].head_local),
                 "R": list(arm.data.bones[right].head_local)}
    }


def surface(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        return BVHTree.FromPolygons(
            [evaluated.matrix_world @ v.co for v in mesh.vertices],
            [list(p.vertices) for p in mesh.polygons])
    finally:
        evaluated.to_mesh_clear()


def run(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["legs", "rig", "contact", "obj"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--arm")
    parser.add_argument("--mesh")
    parser.add_argument("--other")
    parser.add_argument("--left")
    parser.add_argument("--right")
    args = parser.parse_args(argv)

    def get(name, kind):
        ob = bpy.data.objects.get(name or "")
        if not ob or ob.type != kind:
            raise ValueError(f"expected {kind} object, got {name!r}")
        return ob

    if args.mode == "rig":
        result = rig(get(args.arm, "ARMATURE"))
    else:
        ob = get(args.mesh, "MESH")
        if args.mode == "legs":
            result = legs(ob, get(args.arm, "ARMATURE"), args.left, args.right)
        elif args.mode == "contact":
            other = get(args.other, "MESH")
            if ob == other:
                raise ValueError("select different meshes")
            hits = surface(ob).overlap(surface(other))
            result = {"frame": bpy.context.scene.frame_current,
                      "face_pairs": hits, "count": len(hits)}
        else:
            ob.data.calc_loop_triangles()
            with args.output.open("x", encoding="utf-8") as out:
                for v in ob.data.vertices:
                    print("v", *(ob.matrix_world @ v.co), file=out)
                for tri in ob.data.loop_triangles:
                    print("f", *(i+1 for i in tri.vertices), file=out)
            return
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, allow_nan=False)


if __name__ == "__main__":
    run(sys.argv[sys.argv.index("--") + 1:])
