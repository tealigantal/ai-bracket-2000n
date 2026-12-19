"""Only a geometric round trip. Run in background Blender with factory settings."""
import bpy
import bmesh
import json
import sys
from pathlib import Path

root = Path(sys.argv[sys.argv.index('--')+1])
summary = {}
for file in sorted(root.glob('*.obj')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    status = bpy.ops.wm.obj_import(filepath=str(file.resolve()),forward_axis='NEGATIVE_Y',
                                   up_axis='Z',use_split_objects=True)
    parts = {}
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH':
            continue
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        if any(not e.is_manifold or not e.is_contiguous for e in bm.edges):
            raise ValueError((file.name,obj.name,'open boundary'))
        volume = bm.calc_volume(signed=True)
        if volume<=0:
            raise ValueError('nonpositive volume')
        parts[obj.name] = dict(vertices=len(bm.verts),faces=len(bm.faces),volume_mm3=volume)
        bm.free()
    if set(parts)!={'left','right','arm','pad','pivot','output'}:
        raise ValueError('unexpected objects '+str(parts.keys()))
    if sum(v['faces'] for v in parts.values())!=6156:
        raise ValueError('face count')
    print('Verified', file.name, list(parts))
    summary[file.stem] = parts
if not summary:
    raise ValueError('no objects')
(root/'blender.json').write_text(json.dumps(dict(version=bpy.app.version_string,
    objects=summary),indent=2)+'\n',encoding='utf8',newline='\n')
