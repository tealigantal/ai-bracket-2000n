"""Boundary mesh shared by the field viewer and six watertight OBJ solids."""
import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from bench import Assembly, entry, ROOT, write

FACES = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]


def boundary(m,with_nodes=False):
    vertices,quads,owners,parts = [],[],[],[]
    for name,ids in m.group.items():
        skin = {}
        for i in ids:
            cell = m.hex[i-1]
            for indices in FACES:
                q = tuple(cell[k]-1 for k in indices)
                key = tuple(sorted(q))
                if key in skin:
                    del skin[key]
                else:
                    skin[key] = (q,i-1)
        edges = Counter()
        for q,_ in skin.values():
            edges.update(zip(q,q[1:]+q[:1]))
        if not all(n==1 and edges[(b,a)]==1 for (a,b),n in edges.items()):
            raise ValueError('open or nonmanifold surface: '+name)
        used = sorted({v for q,_ in skin.values() for v in q})
        loc = {v:i for i,v in enumerate(used,len(vertices))}
        parts.append(dict(name=name,start=len(quads),count=len(skin),
                          node_start=len(vertices),nodes=len(used)))
        vertices.extend(used)
        for q,i in skin.values():
            quads.append([loc[v] for v in q])
            owners.append(i)
    result = (dict(xyz=m.xyz[vertices].round(5).tolist(),faces=quads,parts=parts),np.asarray(owners))
    if with_nodes:
        return (*result,np.asarray(vertices))
    return result


def export(m,file):
    geom,_ = boundary(m)
    rows = ['# Virtual pedal, mm. X=-y Y=z Z=-x, right handed.']
    for p in geom['parts']:
        rows.append('o '+p['name'])
        for x,y,z in geom['xyz'][p['node_start']:p['node_start']+p['nodes']]:
            rows.append(f'v {-y:.6f} {z:.6f} {-x:.6f}')
        for face in geom['faces'][p['start']:p['start']+p['count']]:
            rows.append('f '+' '.join(str(i+1) for i in face))
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text('\n'.join(rows)+'\n',encoding='ascii',newline='\n')
    return geom


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('names',nargs='+')
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    args = p.parse_args()
    for name in args.names:
        geom = export(Assembly(entry(name),2),args.root/'geometry'/(name+'.obj'))
        print(name,len(geom['faces']))
