"""Static visual fixture for the fictional two-plate teaching rig. Units: mm."""

from math import cos, sin, tau
from pathlib import Path


PIVOT, ROD, LOAD = 160, 235, 460
SIDES = 64


def _pairs(points):
    return zip(points, points[1:] + points[:1])


def _rect(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def _circle(radius):
    return [(round(PIVOT + radius*cos(tau*i/SIDES), 10),
             round(radius*sin(tau*i/SIDES), 10)) for i in range(SIDES)]


def _socket(sign):
    ys = sorted(sign*y for y in (9.5, 11.5, 24.5, 26.5))
    zs = (-27.5, -25.5, 25.5, 27.5)
    for i, (y0, y1) in enumerate(zip(ys, ys[1:])):
        for j, (z0, z1) in enumerate(zip(zs, zs[1:])):
            yield _rect(-3, 0, z0, z1), y0, y1
            if (i, j) != (1, 1):
                yield _rect(0, 10, z0, z1), y0, y1


def _pin():
    for a, b in _pairs(_circle(8)):
        yield [(PIVOT, 0), a, b], -28, 28


def _arm():
    # A half-round ear closes the bore behind the pivot. Its forward half
    # meets the rectangular arm along x=174 with matching edge subdivisions.
    bore = _circle(8.2)
    outer = _circle(14)
    n = SIDES // 8
    for i in range(-n, n+1):
        outer[i] = (PIVOT+14, 14*i/n)
    for i in range(n+1, 2*n):
        x = PIVOT + 14*(2*n-i)/n
        outer[i], outer[-i] = (x, 14), (x, -14)
    for (a, b), (c, d) in zip(_pairs(bore), _pairs(outer)):
        yield [a, c, d, b], -8, 8
    for i in range(-n, n):
        for x0, x1 in ((PIVOT+14, ROD), (ROD, LOAD)):
            yield _rect(x0, x1, outer[i][1], outer[i+1][1]), -8, 8


def _shell(cells):
    # A counterclockwise x-z cycle faces -y. Remove shared faces within
    # this part only, preserving distinct objects at mechanical interfaces.
    faces = {}
    for profile, y0, y1 in cells:
        near = tuple((x, y0, z) for x, z in profile)
        far = tuple((x, y1, z) for x, z in profile)
        sides = [(a, c, d, b) for (a, b), (c, d) in zip(_pairs(near), _pairs(far))]
        for face in [near, far[::-1], *sides]:
            key = frozenset(face)
            if key in faces:
                del faces[key]
            else:
                faces[key] = face
    return faces.values()


def write_fixture(path):
    """Export five independently closed, undeformed objects for display only."""
    lines = ["# Fictional teaching assembly. Coordinates in mm, Z up.",
             f"# Pivot X={PIVOT}, pushrod station X={ROD}, downward force at X={LOAD}."]
    pad = [(_rect(LOAD-20, LOAD+20, 14, 18), -36, 36)]
    offset = 0
    for name, cells in (("SocketNegativeY", _socket(-1)), ("SocketPositiveY", _socket(1)),
                        ("PivotPin", _pin()), ("PedalArm", _arm()), ("FootPad", pad)):
        faces = _shell(cells)
        ids = {}
        for face in faces:
            for vertex in face:
                ids.setdefault(vertex, offset + len(ids) + 1)
        lines.append(f"o {name}")
        lines.extend(f"v {x:.13g} {y:.13g} {z:.13g}" for x, y, z in ids)
        lines.extend("f " + " ".join(str(ids[p]) for p in face) for face in faces)
        offset += len(ids)
    Path(path).write_text("\n".join(lines) + "\n", encoding="ascii")
