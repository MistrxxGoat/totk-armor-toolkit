"""Read-only armor QA. Run python armor.py --help."""
import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def vector(values, length):
    if not isinstance(values, list) or len(values) != length or not all(
        type(x) in (float, int) and math.isfinite(x) for x in values
    ):
        raise ValueError(f"expected {length} finite numbers")
    return values


def pose(points, weights, hips, angle, side):
    """Approximate outward hip rotation in the X/Z plane, with Y as depth."""
    result = []
    for (x, y, z), w in zip(points, weights):
        px, pz = x, z
        for key, sign in (("L", 1), ("R", -1)):
            if side not in (key, "both") or not w.get(key):
                continue
            hx, _, hz = hips[key]
            a = math.radians(angle * sign)
            c, s = math.cos(a), math.sin(a)
            px += w[key] * ((c - 1) * (x - hx) - s * (z - hz))
            pz += w[key] * (s * (x - hx) + (c - 1) * (z - hz))
        result.append((px, y, pz))
    return result


def audit(data, limit=1.25):
    points, weights = data["vertices"], data["weights"]
    if not points or len(points) != len(weights) or not data["triangles"]:
        raise ValueError("expected vertices, one weight map per vertex and triangles")
    for side in ("L", "R"):
        vector(data["hips"][side], 3)
    if not math.isfinite(limit) or limit <= 1:
        raise ValueError("stretch limit must be above 1")
    issues = defaultdict(list)
    parents = list(range(len(points)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, (p, w) in enumerate(zip(points, weights)):
        vector(p, 3)
        if not isinstance(w, dict) or set(w) - {"L", "R", "fixed"}:
            raise ValueError(f"bad weight labels at vertex {i}")
        vector(list(w.values()), len(w))
        if any(v < 0 or v > 1 for v in w.values()) or abs(sum(w.values()) - 1) > .001:
            issues["weights"].append(i)
        if p[0] and w.get("R" if p[0] > 0 else "L", 0) > .0001:
            issues["opposite"].append(i)
    edges = {}
    for number, face in enumerate(data["triangles"]):
        vector(face, 3)
        if any(type(i) != int or not 0 <= i < len(points) for i in face):
            raise ValueError(f"invalid triangle index at face {number}")
        a, b, c = face
        lengths = []
        for i, j in ((a, b), (b, c), (c, a)):
            parents[root(i)] = root(j)
            edge = tuple(sorted((i, j)))
            length = math.dist(points[i], points[j])
            lengths.append(length)
            if length:
                edges[edge] = length
        x, y, z = sorted(lengths)
        if x + y <= z:
            issues["degenerate"].append(number)
    pieces = defaultdict(set)
    for i, w in enumerate(weights):
        pieces[root(i)].update(k for k in ("L", "R") if w.get(k, 0) > .0001)
    issues["bridges"] = [i for i, sides in pieces.items() if len(sides) > 1]
    poses = []
    for angle in (25, 45, 60):
        for side in ("L", "R", "both"):
            q = pose(points, weights, data["hips"], angle, side)
            ratio, edge = max(((math.dist(q[i], q[j]) / d, (i, j))
                               for (i, j), d in edges.items()), default=(0, None))
            poses.append(dict(degrees=angle, side=side, max_ratio=ratio, edge=edge))
            if ratio > limit:
                issues["stretch"].append([angle, side, edge])
    return dict(pieces=len(pieces), poses=poses,
                issues={k: v for k, v in issues.items() if v})


def compare(reference, candidate, tolerance=.0001):
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid tolerance")
    if not reference or not candidate:
        raise ValueError("empty skeleton")
    for bones in (reference, candidate):
        for bone in bones.values():
            vector(bone["matrix"], 16)
            if bone["parent"] is not None and bone["parent"] not in bones:
                raise ValueError("missing parent in skeleton")
    differences = {}
    for name, src in reference.items():
        dst = candidate.get(name)
        if not dst:
            differences[name] = "missing"
        elif src["parent"] != dst["parent"]:
            differences[name] = "parent"
        else:
            error = max(abs(a-b) for a, b in zip(src["matrix"], dst["matrix"]))
            if error > tolerance:
                differences[name] = error
    return {"issues": differences, "checked": len(reference)}


def conflicts(roots):
    files = defaultdict(list)
    for number, path in enumerate(roots):
        root = Path(path)
        if (root / "romfs").is_dir():
            root = root / "romfs"
        if not root.is_dir():
            raise ValueError(f"missing directory for input {number}")
        count = 0
        for f in sorted(root.rglob("*")):
            if f.is_file() and not f.is_symlink():
                files[f.relative_to(root).as_posix().casefold()].append((number, f))
                count += 1
        if not count:
            raise ValueError(f"empty input {number}")
    issues, identical = {}, []
    for name, matches in files.items():
        if len(matches) < 2:
            continue
        hashes = set()
        for _, f in matches:
            digest = hashlib.sha256()
            with f.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1048576), b""):
                    digest.update(chunk)
            hashes.add(digest.digest())
        if len(hashes) > 1:
            issues[name] = [i for i, _ in matches]
        else:
            identical.append(name)
    return dict(paths=len(files), identical=identical, issues=issues)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="task", required=True)
    chk = sub.add_parser("legs", help="test an exported leg mesh in nine poses")
    chk.add_argument("mesh")
    chk.add_argument("--limit", type=float, default=1.25)
    rig = sub.add_parser("rig", help="compare rest transforms and bone parents")
    rig.add_argument("reference")
    rig.add_argument("candidate")
    rig.add_argument("--tolerance", type=float, default=.0001)
    mods = sub.add_parser("conflicts", help="compare unpacked romfs trees")
    mods.add_argument("roots", nargs="+")
    args = cli.parse_args()

    def load(path):
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))

    try:
        if args.task == "legs":
            result = audit(load(args.mesh), args.limit)
        elif args.task == "rig":
            result = compare(load(args.reference), load(args.candidate), args.tolerance)
        else:
            if len(args.roots) < 2:
                cli.error("provide at least two directories")
            result = conflicts(args.roots)
        print(json.dumps(result, indent=2, allow_nan=False))
        return int(bool(result["issues"]))
    except (ValueError, OSError, KeyError, IndexError, TypeError, AttributeError, OverflowError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
