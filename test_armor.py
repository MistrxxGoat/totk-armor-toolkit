import json
import tempfile
import unittest
from pathlib import Path

from armor import audit, compare, conflicts, pose


class Tests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("examples").joinpath("legs.json").read_text())

    def test_clean(self):
        report = audit(self.data)
        self.assertEqual(len(report["poses"]), 9)
        self.assertEqual(report["pieces"], 2)
        self.assertFalse(report["issues"])

    def test_left_only(self):
        d = self.data
        v = pose(d["vertices"], d["weights"], d["hips"], 60, "L")
        self.assertGreater(v[0][0], 1)
        self.assertEqual(list(v[3]), d["vertices"][3])

    def test_bad_weight(self):
        self.data["weights"][0] = {"R": .5}
        issues = audit(self.data)["issues"]
        self.assertEqual(issues["opposite"], [0])
        self.assertEqual(issues["weights"], [0])
        self.assertTrue(issues["bridges"])

    def test_bridge(self):
        self.data["triangles"].append([0, 2, 4])
        issues = audit(self.data)["issues"]
        self.assertTrue(issues["stretch"])
        self.assertTrue(issues["bridges"])

    def test_invalid(self):
        self.data["triangles"][0][1] = -1
        with self.assertRaises(ValueError):
            audit(self.data)

    def test_degenerate(self):
        self.data["triangles"].append([0, 0, 0])
        self.assertEqual(audit(self.data)["issues"]["degenerate"], [2])

    def test_rig(self):
        base = {"root": {"parent": None, "matrix": [0]*16}}
        other = {"root": {"parent": None, "matrix": [1]*16}}
        self.assertFalse(compare(base, base)["issues"])
        self.assertEqual(compare(base, other)["issues"], {"root": 1})

    def test_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a", Path(tmp)/"b"
            (a/"romfs").mkdir(parents=True)
            b.mkdir()
            (a/"romfs"/"Hat").write_bytes(b"a")
            (b/"hat").write_bytes(b"a")
            self.assertEqual(conflicts([a,b])["identical"], ["hat"])
            (b/"hat").write_bytes(b"b")
            self.assertEqual(conflicts([a,b])["issues"], {"hat": [0,1]})
