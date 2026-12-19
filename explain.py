"""Build the offline comparison page from the archived solutions."""
from pathlib import Path
from contest import load,LABELS
from design import X,heights,mesh
import json

root=Path('results')
keys=['doubao','deepseek','qwen','kimi']
colors=['#b95727','#a06b19','#007a74','#275e9a']


def profile(d,color):
    h=heights(d)
    path=' '.join(f'{x},{36-z/2}' for x,z in zip(X,h))+' '+ ' '.join(
        f'{x},{36+z/2}' for x,z in zip(X[::-1],h[::-1]))
    lines=''.join(f'<path d="M{x},{36-z/2}v{z}" stroke="{color}" stroke-width=".6" stroke-dasharray="2 1"/>'
                  for x,z in zip(X[2:-1],h[2:-1]))
    return f'''<svg viewBox="-3 0 186 72"><polygon points="{path}" fill="{color}" fill-opacity=".16" stroke="{color}"/>
    <rect x="0" y="11" width="12" height="50" fill="{color}" opacity=".24"/>{lines}
    <circle cx="160" cy="36" r="8.2" fill="white" stroke="{color}"/></svg>'''


def grid(d,r):
    m=mesh(d,r)
    edges={tuple(sorted((i,j))) for q in m.quads for i,j in zip(q,q[1:]+q[:1])}
    lines=' '.join(f'M{m.xy[i][0]:.4f},{-m.xy[i][1]:.4f}L{m.xy[j][0]:.4f},{-m.xy[j][1]:.4f}'
                   for i,j in sorted(edges) if max(m.xy[i][0],m.xy[j][0])>=118)
    return f'<svg viewBox="119 -22 64 44"><path d="{lines}" fill="none" stroke="#126b73" stroke-width="{.19 if r<3 else .135}"/></svg>'


def build():
    cards=''
    samples=[]
    for key,c in zip(keys,colors):
        a=load(root/f'{key}.json')
        d=a['design']
        levels=load(root/'levels'/f'{key}.json')
        rows=[]
        for g in levels:
            on,off=g['states'][-2:]
            rows.append([g['pedal_N'],on['uz_mm'],on['mises_max_MPa'],off['uz_mm'],off['peeq_max']])
        samples.append(dict(name=LABELS[key],rows=rows))
        cards+=f'''<article style="border-top:4px solid {c}"><h3 style="color:{c}">{LABELS[key]}
        <small>{a["mass_g"]:.2f} g</small></h3>{profile(d,c)}
        <div class="dims">{' · '.join(map(str,d["heights"]))}</div></article>'''
    a=load(root/'qwen.json')
    meshes=''
    for i,g in enumerate(a['grids'],1):
        s=g['states'][1]
        meshes+=f'''<article><h3>{'粗中细'[i-1]}网格 <small>{g["bricks"]:,} 个实体单元</small></h3>
        {grid(a['design'],i)}
        孔周 {32*i} 条边 · 厚度 {i} 层<br>销孔 {s["uz_mm"]:.5f} mm · 峰值 {s["mises_max_MPa"]:.1f} MPa</article>'''
    template=Path('study.html').read_text(encoding='utf8')
    result=template.replace('<!--plates-->',cards).replace('<!--meshes-->',meshes).replace(
        '/*samples*/[]',json.dumps(samples,ensure_ascii=False))
    (root/'study.html').write_text(result,encoding='utf8',newline='\n')


if __name__=='__main__':
    build()
