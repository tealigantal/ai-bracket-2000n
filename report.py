"""Pack only frozen, offline records and 3D exterior fields into a local HTML report."""
from pathlib import Path
import argparse
import json

import numpy as np

from bench import OFFICIAL, ROOT, entry, read, Assembly
from design import STOCK
from geometry import boundary
from deformation import crosscheck
from clearance import comparison
from peak_contact import NAMES as PEAK_NAMES, LOCATIONS

TITLES = dict(doubao='豆包',qwen='Qwen',deepseek='DeepSeek',kimi='Kimi',reference='参考件')
NAMES = dict(arm='踏板臂',left='左支架',right='右支架',pivot='枢轴销',output='推杆销',pad='踏面板')


def peaks(root,preview):
    file = root/'supplement/peak-contact.json'
    if preview and not file.exists():
        return {}
    rows = read(file)
    result = {}
    for g in (1,2,3):
        group = []
        for n in PEAK_NAMES:
            paths = {k:f'supplement/{n}/peak-{k}-{g}.json' for k in LOCATIONS}
            if preview and any(path not in rows for path in paths.values()):
                break
            pair = {k:rows[path] for k,path in paths.items()}
            group.append(dict(title=TITLES.get(n,'最高规格对照'),**pair))
        if len(group)==len(PEAK_NAMES):
            result[str(g)] = group
    return result


def material_study(preview):
    p = ROOT/'results/checks/all_sizes'
    names = ['ordinary','output_only','premium']
    g = 1 if preview and any(not (p/n/'offset-2.json').exists() for n in names) else 2
    controls = []
    for n in names:
        info = read(p/n/'design.json')
        z = read(p/n/f'offset-{g}.json')
        if z['review'] or info['fit']['interference'] or info['bill']['within_budget']:
            raise ValueError('unverified material comparison')
        levels = z['summary']['levels']
        fields = z['states'][-2]['fields']
        hot = max(fields,key=lambda k:fields[k]['peeq'])
        controls.append(dict(name=n,points=info['bill']['points'],u=levels[0]['peak_mm'],
            peak=levels[-1]['peeq'],loc=NAMES[hot] if fields[hot]['peeq']>1.e-8 else None,
            zero=z['states'][-1]['patch_mm'][2]))
    return dict(level=g,rows=controls)


def sample(root,name,verdict,preview=False):
    folder = root/name
    d = entry(name)
    info = read(folder/'design.json')
    if info['design']!=d:
        raise ValueError('design record')
    m = Assembly(d,2)
    geo,I,node_ids = boundary(m,with_nodes=True)
    for p in geo['parts']:
        grade = d['cheeks' if p['name'] in ('left','right') else p['name']][0]
        p.update(material=grade,sy=STOCK[grade].sy,label=NAMES[p['name']])
    frames,scores,paths = {},{},{}
    supplement = root/'supplement'/name
    for key in ['centre','left','right','proof','stiffness','basic','overload','offset']:
        fh = (supplement/'offset-fields.json' if key=='offset' else folder/'fields'/f'{key}.json')
        source = (supplement if key=='offset' else folder)/f'{key}-2.json'
        if not source.exists():
            continue
        job = read(source)
        scores[key] = job['summary']
        paths[key] = [[s['time'],s['normal'],s['patch_mm'][2]] for s in job['states']]
        if key in ('overload','offset'):
            for row in scores[key]['levels']:
                end = next(s for s in job['states'] if s['phase']=='release'+str(row['N']))
                row['at_zero_mm'] = end['patch_mm'][2]
        if not fh.exists():
            continue
        raw = read(fh)
        if raw['input_sha256']!=job['input_sha256']:
            raise ValueError('mismatched history')
        lookup = {n-1:i for i,n in enumerate(raw['elements'])}
        face = np.array([lookup[i] for i in I])
        for phase,record in raw['states'].items():
            data = next(s for s in job['states'] if s['phase']==phase)
            field = np.array(record['mises_x10'])[face].tolist()
            peeq = np.array(record['peeq_x1e6'])[face].tolist()
            frames[key+'_'+phase] = dict(state=data,stress=field,plastic=peeq)
    if 'basic' not in scores and name=='reference':
        scores['basic'] = read(folder/'basic-1.json')['summary']
        scores['stiffness'] = read(folder/'stiffness-1.json')['summary']
    displacements = {}
    field_file = root/'geometry'/(name+'-U.json')
    if field_file.exists():
        for key,r in read(field_file)['records'].items():
            if key not in scores:
                continue
            crosscheck(folder,m,key,node_ids,r)
            displacements[key] = r['u_x1e6']
    mesh = []
    for g in (1,2,3):
        center_file,edge_file = (folder/f'{case}-{g}.json' for case in ('reference','edge'))
        if not center_file.exists() or not edge_file.exists():
            continue
        x,y = read(center_file),read(edge_file)
        v = dict(level=g,n=x['elements'],u=x['summary']['peak_mm'],e=y['summary']['peak_mm'],
                 edge_peak=max(field['mises_MPa'] for field in y['states'][0]['fields'].values()))
        if (supplement/f'offset-{g}.json').exists():
            z = read(supplement/f'offset-{g}.json')
            levels = z['summary']['levels']
            v['onset'] = next((l['N'] for l in levels if l['peeq']>1.e-8),None)
            v['plastic'] = levels[-1]['peeq']
            v['zero'] = z['states'][-1]['patch_mm'][2]
        mesh.append(v)
    if verdict and (len(frames)!=27 or len(displacements)!=3 or
                    len(mesh)!=3 or (not preview and not all('onset' in v for v in mesh))):
        raise ValueError('incomplete report '+name+' frames='+str(len(frames)))
    contact = read(folder/'contact-2.json')
    gap_study = [dict(gap=v['gap_mm'],play=v['reversal_mm'],
                      center=v['probes']['N2000']['center_mm'][2],
                      preload=v['probes']['N15']['center_mm'][2],
                      edge=v['probes']['right']['patch_mm'][2])
                 for v in contact['cases'] if v['kn_N_mm3']==1.e5]
    tied = contact['tied']
    ideal = [dict(F=F,U=tied['N'+str(F)]['center_mm'][2]) for F in (65,250,500,1000,1480,1500,1520,2000)]
    return dict(name=name,title=TITLES[name],design=d,bill=info['bill'],geom=geo,
                frames=frames,scores=scores,gaps=gap_study,ideal=ideal,verdict=verdict,
                movement=info['fit']['curve'],operating=info['fit']['operating_points'],
                history=paths,mesh=mesh,displacements=displacements)


def report(root,names,dst,preview=False):
    q = read(root/'ranking.json') if (root/'ranking.json').exists() else dict(rows=[],winners=[])
    index = {r['name']:r for r in q['rows']}
    if not preview and (list(names)==list(OFFICIAL) and set(index)!=set(OFFICIAL)):
        raise ValueError('run scoring.py before packing the four-entry report')
    rows = [sample(root,name,index.get(name),preview) for name in names]
    gap_file = root/'supplement/clearance.json'
    clearance = None
    if list(names)==list(OFFICIAL) and (gap_file.exists() or not preview):
        clearance = {str(g):comparison(root,g) for g in (1,2)}
        if read(gap_file)!=clearance:
            raise ValueError('review the local preload comparison')
    stiffness = root/'supplement/max_premium/contact-stiffness.json'
    premium = read(stiffness) if stiffness.exists() else []
    if list(names)==list(OFFICIAL) and not preview and len(premium)!=9:
        raise ValueError('missing premium contact checks')
    doc = dict(samples=rows,winners=q['winners'],controls=read(ROOT/'results/checks/verified.json'),
               materials=material_study(preview),clearance=clearance,
               peaks=peaks(root,preview) if list(names)==list(OFFICIAL) else {},premium=premium)
    js = json.dumps(doc,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
    code = (ROOT/'viewer.html').read_text(encoding='utf8')
    code = code.replace('/*SURFACE*/',(ROOT/'surface.js').read_text(encoding='utf8'))
    code = code.replace('/*PAGE*/',(ROOT/'pages.js').read_text(encoding='utf8'))
    code = code.replace('/*COMPARE*/',(ROOT/'compare.js').read_text(encoding='utf8'))
    dst.parent.mkdir(exist_ok=True,parents=True)
    dst.write_text(code.replace('/*RESULTS*/',js),encoding='utf8',newline='\n')
    print(dst,len(rows),dst.stat().st_size)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=ROOT/'results')
    p.add_argument('--names',nargs='+',default=OFFICIAL,choices=TITLES)
    p.add_argument('--out',type=Path,default=ROOT/'work'/'report.html')
    p.add_argument('--preview',action='store_true',help='allow an unfinished fine-mesh supplement')
    a = p.parse_args()
    report(a.root,a.names,a.out,a.preview)
