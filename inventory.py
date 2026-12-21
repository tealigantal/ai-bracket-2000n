"""Inventory published inputs once. Keep solver work, reference tests and chart rows separate."""
import argparse
import csv
import io
import json
import re
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE/'results'
FR=BASE/'fracture'
NAMES=('doubao','qwen','deepseek','kimi')
LABEL=dict(zip(NAMES,('豆包','Qwen','DeepSeek','Kimi'),strict=True))
GUARD={'numerical_limit','contact_search'}
EXTRA={'render_displacement','contact_iteration'}
CAPTIONS={
    'press':'压头行程、销孔接触与延长行程',
    'force':'直接加力、保持、卸载和延长行程',
    'primary':'原刚度赛及正踩逐档过载',
    'offset':'偏踩逐档过载',
    'hold':'反向保持复核',
    'bearing':'2000 N 销孔接触复核',
    'peak':'5000 N 理想连接与单侧接触',
    'render_displacement':'为三维显示重算全体节点位移',
    'contact_iteration':'更新接触状态的额外求解'}


def read(p):
    return json.loads(p.read_text(encoding='utf8'))


def refs(x,loc=''):
    if isinstance(x,dict):
        if 'input_sha256' in x:yield x['input_sha256'],loc
        for key,v in x.items():
            if isinstance(v,(list,dict)):yield from refs(v,loc+'/'+key)
    elif isinstance(x,list):
        for i,v in enumerate(x):
            if isinstance(v,(list,dict)):yield from refs(v,loc+'/'+str(i))


def describe(p,z,loc):
    path=p.relative_to(BASE)
    if path.parts[0]=='checks' or path.parent.as_posix()=='supplement/max_premium':
        return '', 'reference'
    if path.parts[0]=='geometry':
        name=p.stem.removesuffix('-U')
        assert name in NAMES and 'source_sha256' in z['records'][loc.split('/')[-1]]
        return name,'render_displacement'
    name=p.parent.name
    assert name in NAMES
    if p.stem.startswith('peak-'):
        if loc.startswith('/unilateral/trace/') and int(loc.split('/')[-1])<len(z['unilateral']['trace'])-1:
            return name,'contact_iteration'
        return name,'peak'
    if p.stem.startswith('offset-'):return name,'offset'
    if p.stem.startswith('bearing-'):return name,'bearing'
    if p.stem.startswith('hold20-'):return name,'hold'
    return name,'primary'


def statics():
    entries={}
    sources=sorted((p for p in BASE.rglob('*.json') if FR not in p.parents),
                   key=lambda p:('fields' in p.parts,p.as_posix()))
    for p in sources:
        z=read(p)
        for key,loc in refs(z):
            if key in entries:continue
            assert 'fields' not in p.parts, 'missing original input for '+str(p)
            name,role=describe(p,z,loc)
            entries[key]=dict(design=name,solver='CalculiX',group=role,
                              design_case=int(bool(name) and role not in EXTRA),
                              source=p.relative_to(HERE).as_posix(),pointer=loc,
                              input_id=key,stop='',cells='',last_step='',step_ms='')
    return list(entries.values())


def steps(p,z):
    if 'diagnostics' in z:
        assert z['diagnostic_columns'][0]=='step'
        seq=[v[0] for v in z['diagnostics']]
    else:
        with p.with_suffix('.csv').open(encoding='ascii') as f:
            seq=[float(r['step']) for r in csv.DictReader(f)]
    assert seq and seq[0]>0 and all(x<y for x,y in zip(seq,seq[1:]))
    assert int(seq[-1])==seq[-1]
    return int(seq[-1])


def dynamics():
    for p in sorted(FR.rglob('cases/*.json')):
        z=read(p)
        name=z.get('name') or z['config']['name']
        branch=p.relative_to(FR).parts[0]
        group='force' if branch in ('ramp','reach') else 'press'
        assert name in NAMES and p.stem==z['case'] and p.with_suffix('.csv').exists()
        assert z['cells']>0 and z['dt_ms']>0
        yield dict(design=name,solver='explicit',group=group,design_case=1,
                   source=p.relative_to(HERE).as_posix(),pointer='',input_id=z['inputs'],
                   stop=z['status'],cells=z['cells'],last_step=steps(p,z),step_ms=z['dt_ms'])


def inventory():
    rows=statics()+list(dynamics())
    keys=[r['input_id'] for r in rows]
    assert len(keys)==len(set(keys)) and all(re.fullmatch('[0-9a-f]{64}',k) for k in keys)
    return sorted(rows,key=lambda r:(r['source'],r['pointer']))


def counts(rows):
    design=[r for r in rows if r['design']]
    cases=[r for r in design if r['design_case']]
    dynamic=[r for r in cases if r['solver']=='explicit']
    total=sum(r['last_step'] for r in dynamic)
    span=sum(r['last_step']*r['step_ms'] for r in dynamic)/1000
    guard=sum(r['stop'] in GUARD for r in dynamic)
    return dict(all=len(rows),inputs=len(design),cases=len(cases),dynamic=len(dynamic),
                checks=len(rows)-len(design),ccx=len(design)-len(dynamic),
                limited=guard,steps=total,seconds=span,additional=len(design)-len(cases))


def report(rows):
    n=counts(rows)
    c=Counter(r['group'] for r in rows)
    def number(v):return f'{v:,}'
    text=['# 一共算了多少次','',
          '**同条件持续加力对比只看四条轨迹，每家一条。** '
          '[四家读数](results/fracture/reach/PULLOUT.md#持续升力)和[改变网格后的差别](results/fracture/reach/fourth/COMPARISON.md)分开列出。'
          '以下是整个项目的计算量，包含开发、对照和复算。四家均未因受力结果重新交稿。','',
          f"四份参赛原稿共有 **{n['inputs']} 份不同的求解输入**，其中 **{n['cases']} 个试验算例**。"
          f"另外 {c['render_displacement']} 份为三维显示重算节点位移，{c['contact_iteration']} 份是在同一个接触工况内修正接触状态的中间求解。"
          '这里单列这些工作，不用它们增加试验数。','',
          f"另有 {n['checks']} 份带输入标识的参考件、对照品和小悬臂求解。"
          f"合计 [**{n['all']} 个求解输入及来源**](results/runs.csv)。"
          '只统计本仓库当前版本中有记录可追溯的输入，不代表计算机历史上运行进程的次数。','',
          '## 四家原稿','',
          '|原稿|常规试验|压头行程|直接加力|试验小计|展示与迭代|求解输入|其中数值或接触中止|',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name in (*NAMES,''):
        sub=[r for r in rows if r['design'] and (not name or name==r['design'])]
        a=counts(sub)
        b=Counter(r['group'] for r in sub)
        values=(a['cases']-a['dynamic'],b['press'],b['force'],a['cases'],a['additional'],a['inputs'],a['limited'])
        text.append('|'+LABEL.get(name,'合计')+'|'+'|'.join(map(str,values))+'|')
    text+=['',
           f"表内 {n['limited']} 条轨迹触发了数值或接触搜索保护。它们占用计算时间，单独标记，不能据此认定踏板断裂或通过。"
           '行程到限、材料路径中断、到时及几何停止是其他停止原因，也需分别判断。'
           '先前跑满时间的记录直接沿用。因行程到限而从零再算的延长组有独立输入。'
           '改变网格、踩点、速率及加载边界算新工况，同一设计的复算不能代替多件实物样品。','',
           '## 时间花在哪里','',
           f"四家共有 {n['ccx']} 份 CalculiX 输入和 {n['dynamic']} 条显式动力求解轨迹。"
           f"后者合计推进到 **{number(n['steps'])} 个积分步**，全部轨迹的数值时间相加约 **{n['seconds']:.2f} 秒**。"
           '逐条使用最后一批记录的步号乘以该条积分步长。这里统计计算工作量，包含触发保护的末批。实际判读只到各自有效截止点。','',
           '|项目|输入数|','|---|---:|']
    for key,title in CAPTIONS.items():text.append(f'|{title}|{c[key]}|')
    assert sum(c[k] for k in CAPTIONS)==n['inputs']
    with (FR/'reach'/'limits'/'events.csv').open(encoding='utf8') as f:
        selected=list(csv.DictReader(f))
    valid=[r for r in selected if int(r['used'])]
    assert len(selected)==len({r['case'] for r in selected})
    assert set(r['case'] for r in selected)<={Path(r['source']).stem for r in rows if r['group']=='force'}
    text+=['','## 读数与验证单列','',
           f"- [断裂对照图](results/fracture/reach/limits/chart.html)选取了 {len(selected)} 条记录。"
           f"有效记录中 {sum(bool(r['release']) for r in valid)} 条确认推杆销分离，"
           f"{sum(bool(r['arm']) for r in valid)} 条出现整臂断开。它们已经包含在上述试验数里。",
           '- [原静力加载历史](results/history.csv)的不同力级、加载与卸载记录属于各自的求解过程，不按表格行数增加次数。',
           '- 材料试样、低载对照、接触算法检查、重复执行的软件测试、画面快照和影片帧数均不加入上述合计。'
           '已删除的旧项目、临时调试、只有中间缓存或尚未核验发布的工位也不加入。','',
           '## 复核方法','',
           '在仓库根目录运行 `python -B inventory.py` 重建统计并比对本页及明细。'
           '常规求解按原始输入文件的 SHA-256 去重，重复出现在位移场和汇总表里的同一输入只算一次。'
           '动力求解按各算例保存的输入摘要识别，对应一份 JSON 与一份 CSV。'
           '明细中 `source` 为源文件，`pointer` 为文件内的记录位置，`design_case=1` 表示计入四家试验小计。'
           '`last_step` 和 `step_ms` 分别为动力计算的末批步号和每步毫秒数。','',
           '[回到试验说明](README.md) · [断裂方法与适用边界](FRACTURE.md)','']
    return '\n'.join(text)


def build(write=False):
    rows=inventory()
    stream=io.StringIO()
    w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    for path,data in [(BASE/'runs.csv',stream.getvalue()),(HERE/'TESTS.md',report(rows))]:
        if write:path.write_text(data,encoding='utf8',newline='\n')
        assert path.read_text(encoding='utf8')==data
    print('Published inputs',counts(rows))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    build(parser.parse_args().write)
