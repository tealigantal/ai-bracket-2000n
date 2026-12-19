"""Static Blender check. No rendering, keyframes or saved project.

blender -b --factory-startup --python-exit-code 1 -P blender_check.py -- results/geometry
"""

import math
from pathlib import Path
import sys

import bmesh
import bpy


def read_obj(path):
    """Read the exporters' small OBJ subset, with file-global positive indices."""
    parts = {}
    offset = 0
    vertices, faces = [], []
    for row in path.read_text(encoding="ascii").splitlines():
        if not row.strip() or row.startswith("#"):
            continue
        kind, *values = row.split()
        if kind == "o" and len(values) == 1 and values[0] not in parts:
            offset += len(vertices)
            vertices, faces = [], []
            parts[values[0]] = vertices, faces
        elif parts and kind == "v" and len(values) == 3:
            p = tuple(map(float, values))
            if not all(map(math.isfinite, p)):
                raise ValueError("Non-finite vertex")
            vertices.append(p)
        elif parts and kind == "f" and len(values) in (3, 4):
            face = [int(x) - 1 - offset for x in values]
            if len(set(face)) != len(face) or min(face) < 0 or max(face) >= len(vertices):
                raise ValueError("Repeated or out-of-range vertex")
            faces.append(face)
        else:
            raise ValueError(f"Unexpected OBJ row: {row}")
    return parts


def inspect_part(name, vertices, faces, bore):
    if not vertices or not faces or len(set(vertices)) != len(vertices):
        raise ValueError(f"{name}: missing geometry or repeated vertices")
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    try:
        mesh.from_pydata([tuple(x/1000 for x in p) for p in vertices], [], faces)
        mesh.update()
        if mesh.validate() or len(mesh.polygons) != len(faces) or len(mesh.vertices) != len(vertices):
            raise ValueError(f"{name}: Blender repaired the mesh")
        if any(list(p.vertices) != f for p, f in zip(mesh.polygons, faces)):
            raise ValueError(f"{name}: changed face order")
        if any(math.dist([v*1000 for v in p.co], q) > 0.00005
               for p, q in zip(mesh.vertices, vertices)):
            raise ValueError(f"{name}: unexpected coordinate or scale")
        bm.from_mesh(mesh)
        if (any(not v.is_manifold for v in bm.verts)
                or any(not e.is_manifold or not e.is_contiguous for e in bm.edges)
                or any(f.calc_area() <= 0 for f in bm.faces)
                or bm.calc_volume(signed=True) <= 0):
            raise ValueError(f"{name}: bad boundary, winding or volume")
        stack = [next(iter(bm.verts))]
        seen = set(stack)
        while stack:
            v = stack.pop()
            for e in v.link_edges:
                other = e.other_vert(v)
                if other not in seen:
                    seen.add(other)
                    stack.append(other)
        if len(seen) != len(bm.verts) or len(seen)-len(bm.edges)+len(bm.faces) != (0 if bore else 2):
            raise ValueError(f"{name}: disconnected shell or wrong number of holes")
        if bore:
            # Both outer faces must contain the same 64-sided through bore.
            ys = [p[1] for p in vertices]
            for y in (min(ys), max(ys)):
                radii = [math.hypot(x-160, z) for x, yy, z in vertices if yy == y]
                if min(radii) < 8.2-1e-7 or sum(abs(r-8.2) < 1e-7 for r in radii) != 64:
                    raise ValueError(f"{name}: unexpected pivot bore")
        return tuple((min(axis), max(axis)) for axis in zip(*vertices))
    finally:
        bm.free()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def check_fixture(path):
    expected = {
        "SocketNegativeY": ((-3, 10), (-26.5, -9.5), (-27.5, 27.5)),
        "SocketPositiveY": ((-3, 10), (9.5, 26.5), (-27.5, 27.5)),
        "PivotPin": ((152, 168), (-28, 28), (-8, 8)),
        "PedalArm": ((146, 460), (-8, 8), (-14, 14)),
        "FootPad": ((440, 480), (-36, 36), (14, 18)),
    }
    parts = read_obj(path)
    if parts.keys() != expected.keys():
        raise ValueError("Expected two sockets, pin, arm and foot pad")
    for name, (verts, faces) in parts.items():
        if inspect_part(name, verts, faces, name == "PedalArm") != expected[name]:
            raise ValueError(f"{name}: wrong dimensions")
    print("PASS fixture.obj | 5 closed parts", flush=True)


def check_pair(path):
    parts = read_obj(path)
    if parts.keys() != {"PlateNegativeY", "PlatePositiveY"}:
        raise ValueError(f"{path.name}: expected a plate pair")
    a, b = (parts[name][0] for name in ("PlateNegativeY", "PlatePositiveY"))
    if {(x, -y, z) for x, y, z in a} != set(b):
        raise ValueError(f"{path.name}: asymmetric coordinates")
    t = max(y for x, y, z in b) - 12
    if not (4 <= t <= 12 and t.is_integer()):
        raise ValueError(f"{path.name}: invalid thickness")
    for name, (verts, faces) in parts.items():
        xs, ys, zs = inspect_part(name, verts, faces, True)
        if (xs != (0, 180) or ys != ((12, 12+t) if name == "PlatePositiveY" else (-12-t, -12))
                or zs[0] != -zs[1] or not 25 <= zs[1] <= 32):
            raise ValueError(f"{path.name}: incorrect plate placement")
    print(f"PASS {path.name} | 2 closed plates | gap 24 mm | t={t:g} mm", flush=True)


if __name__ == "__main__":
    folder = Path(sys.argv[sys.argv.index("--")+1])
    units = bpy.context.scene.unit_settings
    units.system = "METRIC"
    units.scale_length = 1.0
    units.length_unit = "METERS"
    check_fixture(folder / "fixture.obj")
    pairs = sorted(p for p in folder.glob("*.obj") if p.name != "fixture.obj")
    if not pairs:
        raise ValueError("No plate pairs found")
    for path in pairs:
        check_pair(path)
