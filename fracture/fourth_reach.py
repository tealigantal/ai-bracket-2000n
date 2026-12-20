"""Compare like-for-like G2, G3 and G4 force programs and their full-thickness release records."""
import argparse
import csv
import io

from . import fine_reach
from . import fourth_driver as driver
from . import reach
from .evidence import dump,load
from .ramp_guide import LABEL,NAMES,STOPS,PARTS,tear

ROOT=reach.ROOT/'fourth'
CASES=ROOT/'cases'


def station(folder,name,key,baseline,run):
    old=baseline[name+'-'+driver.REF[key]]
    assert old['grid']==4 and old['offset_mm']==0
    if not run:
        assert old['status']!='stroke'
        return dict(name=name,law=key,mode='earlier_stop',case=old['case'],eligible=False,
                    first_sustained=None,frames=[],events=old)
    assert old['status']=='stroke'
    item=reach.assess(folder/(name+'-'+key+'.json'))
    ev=item['events']
    assert ev['case']==name+'-'+key and ev['grid']==4 and ev['offset_mm']==0
    if item['eligible']:
        assert item['check']['matched_to_last_batch']
        for before,now in [(old['first_loss'],ev['first_loss']),(tear(old),tear(ev))]:
            fine_reach.compare_event(before,now,old['accepted_until_ms'])
        for part in old['paths']:
            fine_reach.compare_event(old['paths'][part],ev['paths'][part],old['accepted_until_ms'])
    else:assert not item['first_sustained']
    return dict(name=name,law=key,mode='extended',**item)


def reading(item):
    """Do not interpret a censored trajectory. Distinguish lack of a witness from contact."""
    ev=item['events']
    fact=fine_reach.metric(item)
    held=ev['hold_ms']==60
    ok=bool(fact['eligible'])
    first=ev['first_loss'] if ok else None
    spot=tear(ev) if ok else None
    mark=item['first_sustained'] if ok else None
    parts=ev['first_parts'] if first else []
    if mark:
        assert len(item['frames'])>=2 and mark['plane'] and mark['plane']['lower_mm']>0
        assert mark['step']<=ev['last_complete']['step']
        assert mark==reach.sustained(item['frames'])
    return dict(name=item['name'],program='hold15' if held else 'rise',
                assessment='earlier_stop' if item.get('mode')=='earlier_stop' else ('used' if ok else 'withheld'),
                first_parts='+'.join(parts),first_ms=round(first['time_ms']-(81 if held else 0),6) if first else '',
                first_N=first['force_N'] if first else '',first_mm=first['shoe_mm'] if first else '',
                speed_before_side_m_s=spot['preceding_batch']['speed_m_s'] if spot else '',
                pin_cells_deleted_at_release=mark['lost_pin_cells'] if mark else '',
                last_valid_N=round(float(driver.LAWS['waitG4' if held else 'throughG4'].target(
                    ev['last_complete']['time_ms'])),2) if ok else '',
                **fact)


def comparison(rows,previous,fine):
    table=[]
    by_case={r['case']:r for r in rows}
    lines=['# 网格加密后，销还会脱开吗','',
           '四份原稿分别按相同程序正踩，前 81 ms 从零加到 15 kN。随后一组每毫秒再增加 200 N，另一组保持 15 kN。'
           'G2、G3、G4 各有 8424、22608、47280 个实体。这里复核同一加载程序下的数值差异，材料断裂参数未经实物标定。','',
           '[全部读数](comparison.csv) · [G4 分离平面](planes.csv) · [原行程比对](summary.json)'
           ' · [G2 与 G3 对照](../fine/COMPARISON.md) · [加载方式和判据](../../../../FRACTURE.md)','']
    for key in driver.REF:
        held=key=='waitG4'
        unit='ms' if held else 'kN'
        lines+=['## '+('保持 15 kN' if held else '持续加力'),'',
                '时间从达到 15 kN 起算。' if held else '首个失效、单侧撕穿和分离列为各自时刻施加的脚力。','',
                f'|工位|首个失效件|首个失效 {unit}|孔边单侧撕穿 {unit}|首次确认销分离 {unit}|确认时踏面 mm|整臂断开|停止原因|',
                '|---|---|---:|---:|---:|---:|---|---|']
        for name in NAMES:
            for g,item,loc in [(2,previous[name+'-'+driver.MIDDLE[key]],'../cases/'),
                               (3,fine[name+'-'+driver.PREVIOUS[key]],'../fine/cases/'),
                               (4,by_case.get(name+'-'+key,by_case.get(name+'-'+driver.REF[key])),'cases/')]:
                x=reading(item)
                assert x['grid']==g and x['program']==('hold15' if held else 'rise')
                table.append(x)
                if x['assessment']=='earlier_stop':loc='../../ramp/cases/'
                title=f"[{LABEL[name]} · G{g}]({loc}{item['case']}.csv)"
                why=STOPS[x['stop']]
                if not x['eligible']:
                    reason='未延长' if x['assessment']=='earlier_stop' else '不判读'
                    lines.append('|'+title+'|—|—|—|—|—|—|'+why+'，'+reason+'|')
                    continue
                def val(k):
                    value=x[k+('_ms' if held else '_N')]
                    if value=='':return '未确认' if k=='release' else '未见'
                    return f'{value:.2f}' if held else f'{value/1000:.2f}'
                start='、'.join(PARTS[p] for p in x['first_parts'].split('+') if p) or '未见'
                mm='—' if x['release_mm']=='' else f"{x['release_mm']:.2f}"
                lines.append('|'.join(['',title,start,val('first'),val('side'),val('release'),mm,
                                      '已断开' if x['split']=='yes' else '未见',why,'']))
        lines.append('')
    lines+=['首个失效件按最先退出承载的单元归类。单侧撕穿取孔到单侧自由边的材料连接中断。'
            '销分离要求完整厚度上仍承载的推杆销和踏板连续至少两个批末可用平面分隔，且后续有效快照没有相反证据。'
            '首次确认可能晚于真正分开的时刻。若销也有单元失效，表格所说的分离只适用于销的剩余部分。','',
            '表中未见、未确认的范围只到最后有效记录。受力区经过推杆位置等几何限制会触发停算。'
            '计算到行程上限也不能推断此后还会保持连接。直接加力与按行程推进是两项不同的试验。','']
    assert len(table)==24
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(table[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(table)
    return out.getvalue(),'\n'.join(lines)


def build(write=False):
    driver.check()
    selected=driver.plan()
    old={r['case']:r for r in load(reach.evidence.ROOT/'summary.json')}
    g2={r['case']:r for r in load(reach.ROOT/'summary.json')}
    g3={r['case']:r for r in load(fine_reach.ROOT/'summary.json')}
    wanted={name+'-'+key for (key,name),run in selected.items() if run}
    if write:
        ROOT.mkdir(parents=True,exist_ok=True)
        paths=[reach.WORK/(case+'.npz') for case in sorted(wanted)]
        assert all(p.is_file() for p in paths)
        for p in paths:reach.evidence.write(p,CASES,driver.LAWS)
    assert wanted=={p.stem for p in CASES.glob('*.csv')}=={p.stem for p in CASES.glob('*.json')}
    with driver.registered():
        rows=[station(CASES,name,key,old,run) for (key,name),run in selected.items()]
    report,title=comparison(rows,g2,g3)
    if write:dump(ROOT/'summary.json',rows)
    assert load(ROOT/'summary.json')==rows
    for basename,s in [('comparison.csv',report),('COMPARISON.md',title),('planes.csv',reach.plane_table(rows)),
                       ('events.csv',reach.evidence.summary([r['events'] for r in rows]))]:
        path=ROOT/basename
        if write:path.write_text(s,encoding='utf8',newline='\n')
        assert path.read_text(encoding='utf8')==s
    print(len(rows),'G4 slots,',len(wanted),'extensions,',sum(len(r['frames']) for r in rows),
          'poses,',sum(bool(r['first_sustained']) for r in rows),'confirmed sequences')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    build(cli.parse_args().write)
