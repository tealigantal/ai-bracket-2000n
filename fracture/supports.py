"""Assembly check from each clamped ear to its pivot bore. Contact never closes a material path."""
import argparse
import csv
from functools import lru_cache
import io

import numpy as np

from design import BUSH
from geometry import FACES
from . import gap_history,reach
from .evidence import load
from .model import PARTS
from .ramp_guide import NAMES
from .series import Config,travel
from .topology import connected,geometry

ROOT=reach.ROOT.parent/'supports'
SIDES=('left','right')


@lru_cache(maxsize=32)
def features(name,grid,side):
    if side not in SIDES:raise ValueError(side)
    m,part,_=geometry(name,grid)
    which=np.flatnonzero(part==PARTS.index(side))
    cells=m.cells[which]
    start=np.zeros(len(m.xyz),bool)
    start[np.array(m.bounds[side],dtype=int)-1]=True
    at_bore=np.zeros_like(start)
    nodes=np.unique(cells)
    x,_,z=m.xyz[nodes].T
    at_bore[nodes]=np.isclose(np.hypot(x,z),m.design['pivot'][1]/2+BUSH,rtol=0,atol=1.e-6)
    assert np.all(m.xyz[start,0]==-100) and np.all(np.isin(np.where(start)[0],nodes))
    assert not (at_bore&start).any() and np.count_nonzero(at_bore)==8*(grid+1)*(grid+1)
    # Count all four true vertices on each end face. Do not bridge across metal parts.
    links=[[] for _ in cells]
    pending={}
    for i,cell in enumerate(cells):
        for face in cell[FACES]:
            key=tuple(sorted(face))
            j=pending.pop(key,None)
            if j is None:pending[key]=i
            else:
                links[i].append(j)
                links[j].append(i)
    roots={};ring=set()
    for face,i in pending.items():
        f=list(face)
        if all(start[f]):
            pts=m.xyz[f,1:]
            dy,dz=pts.max(0)-pts.min(0)
            assert dy>0 and dz>0 and i not in roots
            assert len(np.unique(pts[:,0]))==len(np.unique(pts[:,1]))==2
            roots[i]=float(dy*dz)
        if all(at_bore[f]):ring.add(i)
    assert len(roots)==grid*(2*grid+2) and len(ring)==grid*8*(grid+1)
    area=sum(roots.values())
    assert abs(area-m.design['cheeks'][1]*m.design['cheeks'][2])<1.e-6
    return which,cells,start,at_bore,links,roots,ring


def inspect(data,removed):
    which,cells,start,bore,links,roots,ring=data
    dead=removed[which]
    # Independent node and full-face traversals. A corner touch only passes the first.
    has_vertex=connected(len(start),cells[~dead],start,bore)
    seen={i for i in ring if not dead[i]}
    queue=list(seen)
    while queue:
        i=queue.pop()
        for j in links[i]:
            if j not in seen and not dead[j]:
                queue.append(j)
                seen.add(j)
    attached=sum(a for i,a in roots.items() if i in seen)
    assert not attached or has_vertex
    total=sum(roots.values())
    retained=sum(a for i,a in roots.items() if not dead[i])
    assert 0<=attached<=retained+1.e-7 and retained<=total+1.e-7
    return dict(lost=int(dead.sum()),vertex=int(has_vertex),face=int(attached>0),
                root_faces=len(roots),lost_root_faces=sum(int(dead[i]) for i in roots),
                initial_root_mm2=round(total,6),live_root_mm2=round(retained,6),
                connected_root_mm2=round(attached,6))


def check_side(name,grid,side,when,step):
    shape=features(name,grid,side)
    obs=inspect(shape,(when>0)&(when<=step))
    ds=when[shape[0]]
    times=np.unique(ds[(ds>0)&(ds<=step)])
    assert int(((ds>0)&(ds<=step)).sum())==obs['lost']
    def break_at(kind):
        if obs[kind]:return ''
        assert inspect(shape,when<0)[kind]
        for time in times:
            if not inspect(shape,(when>0)&(when<=time))[kind]:return int(time)
        raise ValueError('missing disconnection event')
    return dict(side=side,first_loss_step=int(times[0]) if len(times) else '',
                **obs,first_face_break_step=break_at('face'),first_vertex_break_step=break_at('vertex'))


def loss_times(doc,field):
    a=np.zeros(doc['cells'],dtype=np.int64)
    for eid,stamp,*_ in doc[field]:
        assert 1<=eid<=len(a) and not a[eid-1] and stamp>1
        a[eid-1]=stamp
    return a


def pressing():
    root=gap_history.PUBLIC
    for item in load(root/'pin-travel'/'history.json'):
        key=item['case']
        assert item['stop'] in ('travel_limit','crossed_fork')
        doc=load(root/'cases'/(key+'.json'))
        cfg=Config(**doc['config'])
        dt=doc['dt_ms']
        assert doc['status']==item['stop'] and not doc['guard']['statistics']['failure_mask']
        history=doc['diagnostics']
        last=history[-2]  # the final batch either trips the fork guard or crosses 300 mm
        assert travel(history[-1][0]*dt,cfg)>=300 or 300+history[-1][17]<=75
        assert travel(last[0]*dt,cfg)<300 and 300+last[17]>75
        when=loss_times(doc,'deleted')
        assert int(np.count_nonzero((when>0)&(when<=last[0])))==last[7]
        for moment in ('at230','valid_end'):
            if moment=='at230':
                threshold=(230/cfg.speed+cfg.ramp*.5)/dt
                step=int(np.floor(threshold))+1
                assert travel((step-1)*dt,cfg)<=230<travel(step*dt,cfg)
                assert step<last[0]
                pos=230.
            else:
                step=int(last[0])
                pos=round(float(travel(step*dt,cfg)),6)
            for side in SIDES:
                value=check_side(cfg.name,cfg.grid,side,when,step)
                yield dict(case=key,name=cfg.name,grid=cfg.grid,control='travel',moment=moment,
                           stop=doc['status'],step=step,head_mm=pos,shoe_mm='',time_ms='',**value)


def force(folder):
    for item in load(folder/'summary.json'):
        if not item['eligible']:continue
        event=item['events']
        assert not event['numerically_censored']
        src=reach.evidence.ROOT if item.get('mode')=='previous_full_duration' else folder
        key=item['case']
        doc=load(src/'cases'/(key+'.json'))
        assert doc['case']==event['case']==key and doc['guard']['statistics']['failure_mask']==0
        last=event['last_complete']
        step=last['step']
        if event['status'] in ('crossed_fork','face_turned','patch_lost'):
            assert last['time_ms']<event['raw_last_batch_ms']
        assert last['time_ms']<=event['accepted_until_ms']+1.e-5
        when=loss_times(doc,'losses')
        for side in SIDES:
            value=check_side(item['name'],event['grid'],side,when,step)
            yield dict(case=key,name=item['name'],grid=event['grid'],control='force',moment='valid_end',
                       stop=event['status'],step=step,head_mm='',shoe_mm=last['shoe_mm'],
                       time_ms=last['time_ms'],**value)


def outputs():
    rows=list(pressing())
    for base in (reach.ROOT,reach.ROOT/'fine',reach.ROOT/'fourth',reach.ROOT/'levels',reach.ROOT/'lower'):
        if (base/'summary.json').is_file():rows+=list(force(base))
    index={(r['case'],r['moment'],r['side']):r for r in rows}
    assert len(index)==len(rows)
    end=[r for r in rows if r['moment']=='valid_end']
    touched=[r for r in end if r['lost']]
    title=['# 一侧支架局部破坏后，安装面到转轴孔还相连吗','',
           '[每侧安装面的原始面积、有效批末和两种连接检查](sides.csv) · [计算及适用范围](../../../FRACTURE.md#从安装面查到转轴孔)','',
           '这里对两侧支架分别检查。第一种允许相邻实体只共享一个顶点，第二种要求共享完整的四节点面。'
           '两种检查都只走仍承载的支架材料，不能借道转轴、接触对或另一侧支架。','',
           f'共检查 {len(end)//2} 条轨迹的 {len(end)} 个支架末态，其中 {len(touched)} 个支架出现单元失效。'
           f'仍有顶点路径的为 {sum(r["vertex"] for r in end)} 个，仍有完整面路径的为 {sum(r["face"] for r in end)} 个。'
           '这里的末态只到触发几何或行程停止之前的最后有效完整批次。','',
           '## 有支架单元失效的工位','',
           '两侧读数顺序为左、右。面积取安装面上仍能经完整单元面连到转轴孔的区域，按未变形尺寸计算。'
           '接触面面积、剩余强度和制动能力不能从这个数值推出。','',
           '|试验|控制量|末个有效批次|两侧失效单元数|原始单侧面积 mm²|仍连接的原始面积 mm²|完整面路径|',
           '|---|---|---:|---:|---:|---:|---|']
    def pair(a,b,k):
        return ' / '.join(str(x[k]) for x in (a,b))
    for a in end:
        if a['side']!='left':continue
        b=index[(a['case'],'valid_end','right')]
        assert a['initial_root_mm2']==b['initial_root_mm2']
        if not a['lost']+b['lost']:continue
        if a['control']=='travel':
            desc='压头行程'
            time=f"{a['head_mm']:.2f} mm"
        else:
            desc='脚力'
            time=f"{a['time_ms']:.3f} ms"
        through=' / '.join('有' if r['face'] else '无' for r in (a,b))
        title.append('|'.join(['',a['case'],desc,time,pair(a,b,'lost'),f"{a['initial_root_mm2']:g}",
                               pair(a,b,'connected_root_mm2'),through,'']))
    title+=['','## 压头行程 230 mm 的画面如何核对','',
            '[同一位置的三档网格观察台](../hull/extended/comparison/inspect.html)按 2 mm/ms 运行。'
            '在表格中筛选 moment 为 at230 的记录即可比对。半速延长组也列在 CSV 中。'
            '直接加力按时间推进，表中的时刻从加载开始计算。数值保护停算或未作延长判读的工位不列入有效末态。','']
    page=gap_history.PUBLIC/'comparison'/'values.csv'
    with page.open(encoding='utf8') as f:
        sample=[r for r in csv.DictReader(f) if float(r['head_end_mm'])==230]
    assert len(sample)==3*len(NAMES)
    for row in sample:
        for side in SIDES:
            assert int(row['lost_'+side])==index[(row['case'],'at230',side)]['lost']
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue(),'\n'.join(title)


def verify(write=False):
    data,doc=outputs()
    if write:ROOT.mkdir(parents=True,exist_ok=True)
    for target,s in [(ROOT/'sides.csv',data),(ROOT/'SUPPORTS.md',doc)]:
        if write:target.write_text(s,encoding='utf8',newline='\n')
        assert target.read_text(encoding='utf8')==s
    print('Support checks',len(data.splitlines())-1,'records')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    verify(cli.parse_args().write)
