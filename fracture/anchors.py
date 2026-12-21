"""Read the adjacent lower force and compare all four plateau levels without fitting a threshold."""
import argparse
import csv
import io

from . import anchor_driver as driver
from . import near
from . import reach
from .evidence import dump,load
from .ramp_guide import LABEL,NAMES,PARTS,STOPS

ROOT=reach.ROOT/'lower'
CASES=ROOT/'cases'
CAPS=(driver.CAP,*near.driver.CAPS,15000)


def study(path):
    x=reach.assess_with(path,driver.LAWS,near.alignment)
    r=x['events']
    name=r['name']
    key=driver.label(r['grid'])
    assert r['cap_N']==driver.CAP and path.stem==name+'-'+key
    return dict(name=name,law=key,mode='extended',**x)


def lower(items):
    original=driver.original()
    old=[dict(name=r['name'],law=driver.SOURCE,mode='previous_full_duration',case=r['case'],
              eligible=True,first_sustained=None,frames=[],events=r) for r in original]
    index={(r['name'],r['events']['grid']):r for r in old+items}
    assert len(index)==len(old)+len(items)==12
    return [index[n,g] for n in NAMES for g in (2,3,4)]


def readouts(items):
    # Derive every 14.25 kN reading from the original batch history, then join
    # the already checked 14.50, 14.75 and 15.00 kN histories on case identity.
    out=[]
    for q in lower(items):
        src=near.evidence.ROOT if q['mode']=='previous_full_duration' else ROOT
        row=near.point(q,src/'cases'/(q['case']+'.csv'))
        x=q['events']
        init=x['first_damage'] if q['eligible'] else None
        row['softening_ms']=round(init['time_ms']-row['start_ms'],6) if init else ''
        row['onset_components']='+'.join(init['parts']) if init else ''
        out.append(row)
    return out


def entry(r):
    if not r['used']:return '未判读'
    if r['arm_break_ms']!='':return f"整臂断开 {r['arm_break_ms']:.2f}"
    if r['release_ms']!='':return f"销分离 {r['release_ms']:.2f}"
    if r['tear_ms']!='':return f"单侧撕穿 {r['tear_ms']:.2f}"
    if r['first_loss_ms']!='':
        names='、'.join(PARTS[k] for k in r['first_components'].split('+'))
        return f"{names}失效 {r['first_loss_ms']:.2f}"
    if r['stop']=='time':
        assert abs(r['observed_ms']-60)<.0001
        return '满 60，无单元退出'
    return f"未见退出至 {r['observed_ms']:.2f}"


def combine(low,other):
    index={(r['name'],r['grid'],r['cap_N']):r for r in low+other}
    assert len(index)==len(low)+len(other)==48
    lines=['# 脚力每次多 250 N，结果怎样变化','',
           '各档均从零独立正踩。平滑起步后以 200 N/ms 加到目标脚力，最多保持 60 ms。'
           '每格只列截至有效终点已经发生的结果和该事件首次出现的时刻，单位为保持后的毫秒。点击可查看该次原始时间轴。','',
           '列出时优先显示整臂断开，其次是确认推杆销脱出、孔边单侧撕穿、首个单元失效。'
           '支架左右两侧可能只差几个积分步，表中写首次记录的位置。'
           '未见单元退出仍可能已经开始软化。结束时间、受力位置和未取得的分离证据分别查下表和逐项记录。','',
           '[14.25 kN 逐项读数](readings.csv) · [其余三档逐项读数](../levels/comparison.csv) · '
           '[三个网格的事件图](../limits/chart.html) · [方法与选档依据](../../../../FRACTURE.md#再少-250-n-会怎样)','',
           '|原稿与网格|14.25 kN|14.50 kN|14.75 kN|15.00 kN|',
           '|---|---:|---:|---:|---:|']
    for n in NAMES:
        for g in (2,3,4):
            cells=[f'{LABEL[n]} · G{g}']
            for cap in CAPS:
                p=index[n,g,cap]
                cells.append(f"[{entry(p)}](../../{p['source']})")
            lines.append('|'+'|'.join(cells)+'|')
    lines+=['','## 14.25 kN 单独核对','',
            '开始软化一栏为相对达到目标的时刻，负数表示在加力途中已经出现。'
            '反力取不晚于保持第 16 ms 的最近四个完整批次，单位为 kN。'
            '最后一列的观察时间截至有效时段上限。末批位移指最后完整批次，单位为 mm。','',
            '|原稿与网格|开始软化 ms|第 16 ms 推杆反力|末批位移|停止原因与观察时长 ms|',
            '|---|---:|---:|---:|---|']
    for r in low:
        a=r['softening_ms']
        text='未见' if a=='' else f'{a:.3f}'
        k=r['fork_4_N']
        force='—' if k=='' else f'{k/1000:.2f}'
        last='—' if not r['used'] else f"{r['last_shoe_mm']:.2f}"
        if not r['used']:text='—'
        end='未判读' if not r['used'] else f"{STOPS[r['stop']]} · {r['observed_ms']:.2f}"
        lines.append(f"|{LABEL[r['name']]} · G{r['grid']}|{text}|{force}|{last}|{end}|")
    lines+=['','[新加密记录](summary.json) · [分离平面与节点检查](planes.csv) · [事件 CSV](events.csv)','',
            '这些结果只适用于给定的虚拟材料、加载速度与约束。各格之间不插值。'
            '观察期内没有脱开不代表仍有足够的承载能力，未标定的仿真数据不能用来评判实车安全。','']
    return '\n'.join(lines)


def build(write=False):
    driver.check()
    planned=[n+'-'+driver.label(g) for g in driver.GRIDS for n in NAMES]
    if write:
        inputs=[reach.WORK/(k+'.npz') for k in planned]
        assert all(p.is_file() for p in inputs)
        for path in inputs:near.evidence.write(path,CASES,driver.LAWS)
    assert set(planned)=={p.stem for p in CASES.glob('*.json')}=={p.stem for p in CASES.glob('*.csv')}
    rows=[study(CASES/(k+'.json')) for k in planned]
    if write:dump(ROOT/'summary.json',rows)
    assert load(ROOT/'summary.json')==rows
    low=readouts(rows)
    other=[]
    with (near.ROOT/'comparison.csv').open(encoding='utf8') as f:
        for row in csv.DictReader(f):
            for key in ('cap_N','grid','used'):row[key]=int(row[key])
            for key in ('arm_break_ms','tear_ms','release_ms','first_loss_ms','observed_ms'):
                if row[key]!='':row[key]=float(row[key])
            other.append(row)
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=list(low[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(low)
    for p,data in [(ROOT/'readings.csv',s.getvalue()),(ROOT/'HOLD.md',combine(low,other)),
                   (ROOT/'planes.csv',reach.plane_table(rows)),
                   (ROOT/'events.csv',near.evidence.summary([r['events'] for r in rows]))]:
        if write:p.write_text(data,encoding='utf8',newline='\n')
        assert p.read_text(encoding='utf8')==data
    print(len(rows),'additional lower controls;',len(low)+len(other),'observations compared,',
          sum(r['stop']=='time' for r in low),'lower records to time')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    build(p.parse_args().write)
