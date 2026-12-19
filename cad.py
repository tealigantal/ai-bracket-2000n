"""Export the two undeformed plates as closed OBJ objects in mm."""

from collections import Counter
from pathlib import Path

from design import mesh


def _surface(m):
    # Remove the two copies of every internal face before collecting vertices.
    faces = {}
    for brick in m.bricks():
        for order in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
                      (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            face = tuple(brick[i] - 1 for i in order)
            key = tuple(sorted(face))
            if key in faces:
                del faces[key]
            else:
                faces[key] = face
    edges = Counter(edge for f in faces.values() for edge in zip(f, f[1:] + f[:1]))
    if any(n != 1 or edges[b, a] != 1 for (a, b), n in edges.items()):
        raise ValueError("Open or inconsistently oriented plate boundary")
    return list(faces.values())


def write_obj(d, path):
    """Write the level-2 boundary at its assembly positions, including the bores."""
    m = mesh(d, 2)
    xyz = m.xyz()
    faces = _surface(m)
    nodes = sorted({i for face in faces for i in face})
    lines = ["# Fictional twin plates. Coordinates in mm, Z up."]
    for part, sign in enumerate((-1, 1)):
        lines.append("o PlateNegativeY" if sign < 0 else "o PlatePositiveY")
        ids = {i: j for j, i in enumerate(nodes, start=part*len(nodes) + 1)}
        center = sign * (12 + m.t/2)
        for i in nodes:
            x, y, z = xyz[i]
            lines.append(f"v {x:.13g} {y-12+center:.13g} {z:.13g}")
        lines.extend("f " + " ".join(str(ids[i]) for i in f) for f in faces)
    Path(path).write_text("\n".join(lines) + "\n", encoding="ascii")
