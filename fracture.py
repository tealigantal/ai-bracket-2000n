"""Independent, deliberately brittle 2-D teaching model. Units: mm, N, MPa.

Plane-stress constant-strain triangles. At a given pedal load, delete all
triangles above the tensile limit together, then re-equilibrate at that load.
The rule has no fracture energy, plasticity, contact law or crack-tip length
scale. Results depend on the mesh, the ideal clamps and the load increments.
Separation describes only a loss of all node paths in this discrete mesh.
"""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, depth_first_order
from scipy.sparse.linalg import splu


def _matrices(xy, tri, t, E, nu):
    x, z = xy[tri].transpose(2, 0, 1)
    dx = np.roll(x, -1, axis=1) - np.roll(x, 1, axis=1)
    dz = np.roll(z, -1, axis=1) - np.roll(z, 1, axis=1)
    twice_area = ((x[:, 1] - x[:, 0]) * (z[:, 2] - z[:, 0])
                  - (x[:, 2] - x[:, 0]) * (z[:, 1] - z[:, 0]))
    if not np.all(twice_area > 0):
        raise ValueError('expected nondegenerate counterclockwise triangles')
    B = np.zeros((len(tri), 3, 6))
    B[:, 0, ::2] = B[:, 2, 1::2] = dz
    B[:, 1, 1::2] = B[:, 2, ::2] = -dx
    B /= twice_area[:, None, None]
    D = E / (1 - nu**2) * np.array([[1, nu, 0], [nu, 1, 0],
                                      [0, 0, (1 - nu) / 2]])
    DB = D @ B
    K = (t / 2 * twice_area[:, None, None]) * (B.transpose(0, 2, 1) @ DB)
    return K, DB


def _paths(tri, fixed, weights):
    # Even a shared vertex counts as a path. A resulting mechanism may be
    # singular, which is not evidence that the two sides are separated.
    n = len(weights)
    rows = tri.ravel()
    cols = tri[:, [1, 2, 0]].ravel()
    graph = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    count, labels = connected_components(graph, directed=False)
    supported = np.bincount(labels[fixed], minlength=count) > 0
    loaded = np.bincount(labels[weights > 0], minlength=count) > 0
    return (supported & loaded)[labels]


def _load_path(tri, fixed, weights):
    """Skip dangling, unloaded debris attached by just one vertex.

    Connect a virtual root to all constrained and loaded nodes. A DFS subtree
    with no edge back above its parent has just one point of attachment and
    no boundary data. Its rigid rotation is arbitrary but cannot affect the
    supported problem. This reduction never changes the separation test.
    """
    root = len(weights)
    anchors = np.union1d(fixed, np.flatnonzero(weights))
    a = np.r_[tri.ravel(), anchors]
    b = np.r_[tri[:, [1, 2, 0]].ravel(), np.full(len(anchors), root)]
    graph = coo_matrix((np.ones(len(a)), (a, b)), shape=(root+1, root+1))
    order, parents = depth_first_order(graph, root, directed=False)
    rank = np.full(root+1, -1)
    rank[order] = np.arange(len(order))
    low = rank.copy()
    np.minimum.at(low, a, rank[b])
    np.minimum.at(low, b, rank[a])
    children = order[1:].tolist()
    parents, low, rank = parents.tolist(), low.tolist(), rank.tolist()
    for node in reversed(children):
        p = parents[node]
        low[p] = min(low[p], low[node])
    keep = np.zeros(root+1, dtype=bool)
    keep[root] = True
    for node in children:
        p = parents[node]
        keep[node] = keep[p] and (p == root or low[node] < rank[p])
    return keep[tri].all(axis=1)


def _unit_tension(dof, ke, DB, fixed, weights):
    """Maximum in-plane principal stress per N of pedal load."""
    n = 2 * len(weights)
    rows = np.repeat(dof, 6, axis=1).ravel()
    cols = np.tile(dof, (1, 6)).ravel()
    K = coo_matrix((ke.ravel(), (rows, cols)), shape=(n, n)).tocsc()
    free = np.zeros(n, dtype=bool)
    free[dof] = True
    free[2 * fixed] = free[2 * fixed + 1] = False
    rhs = np.zeros(n)
    rhs[1::2] = 1.5 * weights / weights.sum()
    u = np.zeros(n)
    factor = splu(K[free, :][:, free])
    pivots = np.abs(factor.U.diagonal())
    if pivots.min() <= 1e-12 * pivots.max():
        raise ArithmeticError('ill-conditioned stiffness')
    u[free] = factor.solve(rhs[free])
    residual = (K @ u - rhs)[free]
    if not np.isfinite(u).all() or np.max(np.abs(residual)) > 1e-7:
        raise ArithmeticError('failed equilibrium check')
    sx, sz, shear = np.einsum('nij,nj->ni', DB, u[dof]).T
    stress = (sx + sz) / 2 + np.hypot((sx - sz) / 2, shear)
    if not np.isfinite(stress).all():
        raise ArithmeticError('nonfinite stress')
    return stress


def simulate(xy, tri, fixed, weights, t, E, nu, ultimate):
    """Follow monotone load steps; all node and element indices are zero-based.

    Partial pin-rim losses redistribute the same resultant among the surviving
    connected nodes proportional to their original weights. No contact is solved.
    Unloaded or floating components are excluded from the stiffness solve but
    remain visible. An initially detached load is an invalid test.
    """
    xy = np.asarray(xy, dtype=float)
    tri = np.asarray(tri, dtype=np.int64)
    fixed = np.asarray(fixed, dtype=np.int64)
    if (xy.ndim != 2 or xy.shape[1] != 2 or not np.isfinite(xy).all()
            or tri.ndim != 2 or tri.shape[1] != 3 or not len(tri)
            or fixed.ndim != 1 or not len(fixed)
            or not np.isfinite([t, E, nu, ultimate]).all()
            or min(t, E, ultimate) <= 0 or not -1 < nu < .5):
        raise ValueError('invalid mesh or material')
    if min(tri.min(), fixed.min()) < 0 or max(tri.max(), fixed.max()) >= len(xy):
        raise ValueError('invalid node index')
    w = np.zeros(len(xy))
    for node, weight in weights.items():
        if not 0 <= node < len(w) or weight < 0:
            raise ValueError('invalid load weight')
        w[node] = weight
    if not np.isclose(w.sum(), 1) or w[fixed].any():
        raise ValueError('expected normalized load away from support')
    ke, DB = _matrices(xy, tri, t, E, nu)
    dof = (2 * tri[:, :, None] + [0, 1]).reshape(-1, 6)
    removed = np.zeros(len(tri), dtype=bool)
    out = dict(frames=[], first_damage_N=None, separation_N=None,
               first_damage_regions=[], redistributed=False)
    tension = None
    for load in range(0, 5001, 250):
        # Reuse the unit-load solution until the topology changes.
        for iteration in range(129):
            if tension is None:
                connected = _paths(tri[~removed], fixed, w)
                remaining = w * connected
                if not load and np.any(remaining != w):
                    status = 'indeterminate'
                    out['reason'] = 'initial load disconnected'
                    break
                if not remaining.any():
                    out['separation_N'] = load
                    status = 'separated'
                    break
                if iteration == 128:
                    status = 'indeterminate'
                    out['reason'] = 'redistribution limit'
                    break
                if np.any(remaining != w):
                    out['redistributed'] = True
                active = np.flatnonzero(~removed & connected[tri[:, 0]])
                active = active[_load_path(tri[active], fixed, remaining)]
                try:
                    tension = _unit_tension(dof[active], ke[active], DB[active],
                                            fixed, remaining)
                except (RuntimeError, ArithmeticError) as exc:
                    status = 'indeterminate'
                    out['reason'] = str(exc)
                    break
            failed = active[tension * load > ultimate * (1 + 1e-10)]
            if not len(failed):
                status = 'damaged' if removed.any() else 'intact'
                break
            if out['first_damage_N'] is None:
                out['first_damage_N'] = load
                clamp = np.isin(tri[failed], fixed).any(axis=1)
                pin = (w[tri[failed]] > 0).any(axis=1)
                for label, mask in [('support', clamp), ('load', pin),
                                    ('interior', ~(clamp | pin))]:
                    if mask.any():
                        out['first_damage_regions'].append(label)
            removed[failed] = True
            tension = None
        out['frames'].append(dict(load=load, removed=np.flatnonzero(removed).tolist(),
                                  status=status))
        if status in ('separated', 'indeterminate'):
            break
    return out
