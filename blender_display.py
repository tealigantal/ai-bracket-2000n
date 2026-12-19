"""Create static Blender meshes with three measured CCX displacement shape keys.

Run in a fresh background instance. There is deliberately no animation or physics.
Read the exported OBJ in file order because keys refer to these vertex indices.
"""
import json
import math
from pathlib import Path
import sys

import bpy


def read(file):
    return json.loads(file.read_text(encoding='utf8'))


def obj_in_order(path):
    vertices = []
    groups = {}
    obj = None
    for line in path.read_text(encoding='utf8').splitlines():
        parts = line.split()
        if not parts or parts[0].startswith('#'):
            continue
        if parts[0]=='o':
            obj = dict(start=len(vertices),faces=[])
            groups[parts[1]] = obj
        elif parts[0]=='v':
            vertices.append(tuple(map(float,parts[1:])))
        elif parts[0]=='f':
            obj['faces'].append([int(v)-1-obj['start'] for v in parts[1:]])
        else:
            raise ValueError('unexpected OBJ record')
    if set(groups)!={'arm','left','right','pad','pivot','output'}:
        raise ValueError('incorrect groups')
    return vertices,groups


def target(xyz,u):
    # Same axis convention as geometry.export. Native Blender units are metres.
    dx,dy,dz = (v*1.e-6 for v in u)
    return [(v+w)*.001 for v,w in zip(xyz,(-dy,dz,-dx))]


def import_one(root,dest,name):
    vertices,groups = obj_in_order(root/'geometry'/(name+'.obj'))
    fields = read(root/'geometry'/(name+'-U.json'))['records']
    d = read(root/name/'design.json')['design']
    if set(fields)!={'left','centre','right'} or not all(
            len(v['u_x1e6'])==len(vertices) and v['N']==2000 for v in fields.values()):
        raise ValueError('displacement file')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.length_unit='MILLIMETERS'
    scene.name = 'Virtual pedal | '+name
    scene['notice'] = 'Display only. Use one individual shape key at 1.0. Elastic displacements from unloaded state.'
    for grade,rgb in [('S',(.54,.65,.75)),('Q',(.99,.47,.12)),('H',(.40,.55,.95)),('A',(.24,.83,.75))]:
        mat = bpy.data.materials.new(grade)
        mat.diffuse_color = (*rgb,1.)
    starts = [g['start'] for g in groups.values()]+[len(vertices)]
    for j,(key,obj) in enumerate(groups.items()):
        i,end = obj['start'],starts[j+1]
        coords = [target(x,(0,0,0)) for x in vertices[i:end]]
        me = bpy.data.meshes.new(key)
        me.from_pydata(coords,[],obj['faces'])
        me.update()
        if me.validate() or len(me.vertices)!=len(coords):
            raise ValueError('mesh conversion changed topology')
        ob = bpy.data.objects.new(key,me)
        scene.collection.objects.link(ob)
        grade = d['cheeks' if key in ('left','right') else key][0]
        ob.data.materials.append(bpy.data.materials[grade])
        ob['grade'] = grade
        ob.shape_key_add(name='Unloaded',from_mix=False)
        for case,field in fields.items():
            block = ob.shape_key_add(name='2000 N | '+case,from_mix=False)
            block.value = 0.
            for k,u in enumerate(field['u_x1e6'][i:end]):
                block.data[k].co = target(vertices[i+k],u)
    # Check the .blend file after serialization, including millimetre conversion.
    outfile = dest/(name+'.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(outfile.resolve()),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(outfile.resolve()),load_ui=False)
    error = 0.
    for j,key in enumerate(groups):
        ob = bpy.data.objects[key]
        i,end = starts[j:j+2]
        for case,field in fields.items():
            block = ob.data.shape_keys.key_blocks['2000 N | '+case]
            for k,u in enumerate(field['u_x1e6'][i:end]):
                error = max(error,math.dist(block.data[k].co,target(vertices[i+k],u))*1000)
        if key=='pad':
            for case,field in fields.items():
                probe = (-field['offset_mm'],-30.,-300.)
                if probe not in vertices[i:end]:
                    raise ValueError('missing pad gauge')
                k = vertices[i:end].index(probe)
                block = ob.data.shape_keys.key_blocks['2000 N | '+case]
                measured = 1000*block.data[k].co.y+30
                if abs(measured-field['gauge_mm'][2])>.00001:
                    raise ValueError('loaded gauge')
    if error>.00002:
        raise ValueError('shape coordinate conversion')
    return dict(objects=len(groups),vertices=len(vertices),load_cases=len(fields),
                max_coordinate_roundtrip_mm=error)


if __name__=='__main__':
    if not bpy.app.background:
        raise RuntimeError('use a separate blender -b --factory-startup process')
    args = sys.argv[sys.argv.index('--')+1:]
    root,dest = (Path(s).resolve() for s in args[:2])
    if dest==root:
        raise ValueError('write .blend files to a separate folder')
    dest.mkdir(parents=True,exist_ok=True)
    results = {file.stem:import_one(root,dest,file.stem)
               for file in sorted((root/'geometry').glob('*.obj'))}
    if not results:
        raise ValueError('missing objects')
    output = dict(version=bpy.app.version_string,shapes=results)
    (dest/'nodal-check.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf8',newline='\n')
    print(output)
