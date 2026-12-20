"""Full-thickness pin checks for both G3 schedules, always compared with the same G2 law."""
import argparse
import csv
import io

from . import fine_driver as driver
from . import reach
from .reach_driver import WORK
from .evidence import load,dump
from .ramp_guide import STOPS,LABEL,NAMES,tear

ROOT=reach.ROOT/'fine'
CASES=ROOT/'cases'
LABELS={'throughG3':'持续加力','waitG3':'15 kN 保持'}


def compare_event(short,long,cutoff):
    """An event may occur later than the old 160 mm limit."""
    if short is None:
        if long is not None and long['time_ms']<=cutoff-1.e-6:
            raise ValueError('New event before the previous limit')
        return long is not None
    if long!=short:raise ValueError('An existing event changed')
    return False


def one(folder,name,key,baseline):
    long=reach.assess(folder/(name+'-'+key+'.json'))
    old=baseline[name+'-'+driver.REF[key]]
    assert old['status']=='stroke' and old['grid']==3 and old['offset_mm']==0
    ev=long['events']
    assert ev['case']==name+'-'+key and ev['grid']==3 and ev['offset_mm']==0
    if long['eligible']:
        compare_event(old['first_loss'],ev['first_loss'],old['accepted_until_ms'])
        compare_event(tear(old),tear(ev),old['accepted_until_ms'])
        for path in old['paths']:
            compare_event(old['paths'][path],ev['paths'][path],old['accepted_until_ms'])
    else:assert not long['first_sustained']
    return dict(law=key,name=name,**long)


def metric(row):
    ev=row['events']
    ok=row['eligible']
    side=tear(ev) if ok else None
    release=row['first_sustained'] if ok else None
    held=ev['hold_ms']==60
    start=81. if held else 0.
    assert ev['rate_N_ms']==200 and ev['offset_mm']==0
    if held:assert ev['cap_N']==15000
    complete=ev['last_complete']
    split=ev['paths']['arm_span'] if ok else None
    return dict(case=row['case'],grid=ev['grid'],eligible=int(ok),stop=ev['status'],
                last_valid_time_ms=round(complete['time_ms']-start,6) if ok else '',
                last_valid_shoe_mm=complete['shoe_mm'] if ok else '',
                side_ms=round(side['time_ms']-start,6) if side else '',
                side_N=side['force_N'] if side else '',side_mm=side['shoe_mm'] if side else '',
                release_ms=round(release['time_ms']-start,6) if release else '',
                release_N=release['force_N'] if release else '',release_mm=release['shoe_mm'] if release else '',
                lower_mm=release['plane']['lower_mm'] if release else '',
                split_N=split['force_N'] if split else '',split=('yes' if split else 'no') if ok else 'unknown')


def comparison(rows,base):
    items=[]
    lines=['# 把中、细两档网格的直接加力行程延长到 300 mm','',
           '同一行的两套网格对照使用同一份交卷，正踩踏面中央，先用 81 ms 加到 15 kN。'
           '第一组随后继续每毫秒增加 200 N，第二组保持 15 kN。表中的撕穿指推杆孔边一侧贯通。'
           '整销脱出需要连续的全厚度分离证据。材料断裂参数未经实物标定。','',
           '[逐组数值](comparison.csv) · [细网格批末分离平面](planes.csv) · [首段复核](summary.json)'
           ' · [中网格记录](../PULLOUT.md) · [实验方法](../../../../FRACTURE.md)','']
    lookup={r['case']:r for r in rows}
    for key in driver.REF:
        hold=key=='waitG3'
        lines+=['## '+LABELS[key],'',
                '下列事件取升至 15 kN 后的毫秒数。' if hold else '下列事件取该步脚力，单位 kN。','',
                '|工位和网格|孔边单侧撕穿|首次确认整销脱出|确认时踏面 mm|整臂断开|末个有效批末踏面 mm|停止原因|',
                '|---|---:|---:|---:|---|---:|---|']
        for name in NAMES:
            for g,case in [(2,base[name+'-'+driver.MIDDLE[key]]),(3,lookup[name+'-'+key])]:
                m=metric(case)
                assert m['grid']==g
                items.append(m)
                link=('../' if g==2 else '')+'cases/'+case['case']+'.csv'
                title=f'[{LABEL[name]} · G{g}]({link})'
                stop=STOPS[m['stop']]
                if not m['eligible']:
                    lines.append('|'+title+'|—|—|—|—|—|'+stop+'|')
                    continue
                def reading(label):
                    v=m[label+('_ms' if hold else '_N')]
                    if v=='':return '未见' if label=='side' else '未确认'
                    return f'{v:.2f}' if hold else f'{v/1000:.2f}'
                z='—' if m['release_mm']=='' else f"{m['release_mm']:.2f}"
                split='已断开' if m['split']=='yes' else '未见'
                lines.append('|'.join(['',title,reading('side'),reading('release'),z,split,
                                      f"{m['last_valid_shoe_mm']:.2f}",stop,'']))
        lines.append('')
    lines+=['超过行程、触发几何停止的末批不用于分离判定。某工位在行程之前因保护停止时，不能推断此后仍连接或一定会断。'
            '数值中止的整条轨迹不判读。脱出取持续分离的首个批末，实际脱出可能更早。'
            '比较文件中升力组的 ms 从起步计，保持组从达到 15 kN 起计。','']
    s=io.StringIO()
    writer=csv.DictWriter(s,fieldnames=list(items[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(items)
    return s.getvalue(),'\n'.join(lines)


def build(write=False):
    driver.check()
    expected=[name+'-'+key for key in driver.REF for name in NAMES]
    short={v['case']:v for v in load(reach.evidence.ROOT/'summary.json')}
    ground={v['case']:v for v in load(reach.ROOT/'summary.json')}
    if write:
        inputs=[WORK/(k+'.npz') for k in expected]
        assert all(p.is_file() for p in inputs)
        for p in inputs:reach.evidence.write(p,CASES,driver.LAWS)
    assert set(expected)=={p.stem for p in CASES.glob('*.json')}=={p.stem for p in CASES.glob('*.csv')}
    with driver.registered():
        rows=[one(CASES,name,key,short) for key in driver.REF for name in NAMES]
    cmp,note=comparison(rows,ground)
    if write:dump(ROOT/'summary.json',rows)
    assert load(ROOT/'summary.json')==rows
    for name,s in [('planes.csv',reach.plane_table(rows)),('events.csv',reach.evidence.summary(
            [v['events'] for v in rows])),('comparison.csv',cmp),('COMPARISON.md',note)]:
        p=ROOT/name
        if write:p.write_text(s,encoding='utf8',newline='\n')
        assert p.read_text(encoding='utf8')==s
    print('Checked',len(rows),'G3 extensions,',sum(len(v['frames']) for v in rows),'batches,',
          sum(v['first_sustained'] is not None for v in rows),'confirmed sequences')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    build(cli.parse_args().write)
