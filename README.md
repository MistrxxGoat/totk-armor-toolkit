# TOTK Armor Toolkit

Check an armor mesh before loading it into Tears of the Kingdom. Find a boot weighted to the wrong leg, a changed rest transform or two mods replacing the same file. Run locally with Python 3.10+ and optionally Blender. No pip packages, game files or online account required for the example.

## Try it in a minute

Download and extract the source, open a terminal in this folder and run

```sh
python armor.py legs examples/legs.json
python -m unittest
```

The example has two rigid triangles. Expect two connected pieces, nine poses, maximum edge ratios near 1 and an empty issues object. In a copy of the example, change the first weight from `{"L":1}` to `{"R":1}`. Run the first command on your copy. Vertex 0 should appear under `opposite` and its component under `bridges`.

Commands print JSON. Exit codes are 0 for clean, 1 for findings and 2 for input errors. Redirect output to a new report file if needed.

## Check your work in Blender

Use a trusted local .blend file. Replace the sample object and bone names with yours. Put Blender on PATH or use the full path to its executable. The exporter creates new files and refuses to overwrite existing files.

```sh
blender -b outfit.blend --python-exit-code 1 -P blender_export.py -- legs legs.json --mesh Boots --arm Rig --left Thigh.L --right Thigh.R
python armor.py legs legs.json --limit 1.25
```

Use separate leg pieces in one mesh object, with the origin centered between the hips, Z up and character left at positive X in armature space. The exporter reads base geometry and deform vertex groups. Each hip bone and its descendants count toward that side. Other deform groups are held fixed. Apply required modifiers in a working copy first.

- The checker reports non-unit weights, opposite-side influences, degenerate faces and components influenced by both legs. Component IDs are representative vertex indices. Indices are zero-based.
- It rotates each hip independently and both together at 25, 45 and 60 degrees. A ratio of 1.25 means an edge grew by 25 percent. The limit is a screening threshold you can change.
- Test fitted leg pieces separately from shared skirts, pelvis blends and crossing straps. Those can trigger valid warnings. Inspect the reported edges in Blender. This approximation cannot reproduce game physics, cloth simulation or all animation poses.

### Compare a rig against a known good file

```sh
blender -b original.blend --python-exit-code 1 -P blender_export.py -- rig reference.json --arm Rig
blender -b outfit.blend --python-exit-code 1 -P blender_export.py -- rig candidate.json --arm Rig
python armor.py rig reference.json candidate.json
```

Compares the parent and all 16 armature-space rest matrix entries for each reference bone. Additional candidate bones are allowed. Default absolute tolerance is 0.0001. Use matching units. This does not validate game-specific bone indices or inverse bind tables.

### Look for clipping and export a geometry preview

```sh
blender -b outfit.blend --python-exit-code 1 -P blender_export.py -- contact hits.json --mesh Collar --other Neck
blender -b outfit.blend --python-exit-code 1 -P blender_export.py -- obj preview.obj --mesh Boots
```

Contact returns possible intersecting polygon pairs on evaluated surfaces at the saved frame. Inspect intentional contact manually. A fully enclosed mesh can escape this test. The OBJ contains world-space base vertices and triangles only. No materials, skinning or game conversion are included.

## Compare unpacked mods

```sh
python armor.py conflicts "mods/First" "mods/Second"
```

Pass two or more trusted mod directories containing romfs, or the romfs directories themselves. Paths are compared case-insensitively. Identical duplicates are listed separately. Conflicting paths map to zero-based input numbers. The tool compares whole file bytes, so a conflict can still be mergeable. Run a separate isolated TKMM merge and test in game before relying on the result. The toolkit never installs mods or invokes TKMM.

## Development and support

Tested locally with Python 3.12 and Blender 3.6.1. To check the Blender bridge with generated data, run

```sh
blender -b --factory-startup --python-exit-code 1 -P blender_smoke.py
```

Issues and patches are welcome on a best-effort basis. Include versions, the command, expected and actual behavior, and a minimal synthetic example. Remove personal paths from logs. Keep game assets, extracted data, private mods and credentials out of issues and commits.

Independent fan project. No affiliation with Nintendo or TKMM. MIT licensed. Forks welcome.
