"""Generate the Chinese reading guide from the published records. No case selection by outcome."""
import csv
import math
from pathlib import Path

from .evidence import RESULT, load
from .forces import LABELS

TARGET=RESULT/'RESULTS.md'
NAMES={'doubao':'豆包','qwen':'Qwen','deepseek':'DeepSeek','kimi':'Kimi'}
SOLVER={'hull':'实体间距对照','ring':'整圈分力','surface':'三维面搜索','smooth':'三维曲面搜索','dense':'加密孔壁取样','axis':'初版轴心'}
PROFILES=['coarse','main','fine','half_speed','quarter_speed','small_step','tighter','volume','short','long','soft','hard',
          'qt1000','qt1100','qt1200']
STOPS={'contact_search':'接触搜索中止','numerical_limit':'网格畸变中止',
       'face_turned':'踏面背转','patch_lost':'加载面脱离','crossed_fork':'越过推杆位置',
       'arm_span':'臂跨度中断','shoe_free':'踏面路径中断','travel_limit':'到达行程'}


def num(x,d=2,scale=1):
    return f'{float(x)*scale:.{d}f}' if x not in ('',None) else '—'


def span(q):
    if not q:
        return '—'
    assert len(q)==2 and 0<=q[0]<=q[1]
    return f'{math.floor(1000*q[0])/1000:.3f}–{math.ceil(1000*q[1])/1000:.3f}'


def kn(n):
    return num(n,2,.001)


def censored(r):
    return r['stage']=='censored_numerics'


def lost(r):
    return bool(r['arm_span_lost_mm'] or r['shoe_free_mm'])


def side(r):
    return min((float(v) for v in [r['negative_ligament_cut_mm'],r['positive_ligament_cut_mm']]
                if v),default=None)


def what(r):
    if censored(r):return STOPS[r['stop']]
    if lost(r):return '臂或踏面路径中断'
    if r['output_end_to_end_lost_mm'] or r['pivot_end_to_end_lost_mm']:return '销轴路径中断'
    if side(r) is not None:return '两侧撕穿' if r['positive_ligament_cut_mm'] and r['negative_ligament_cut_mm'] else '单侧撕穿'
    if r['loss_part']:return {'arm':'臂','output':'推杆销','pivot':'主轴','pad':'踏面'}.get(
        r['loss_part'],r['loss_part'])+'局部破坏'
    return '未见局部破坏'


def rowlink(r,text):
    return '['+text+']('+r['evidence']+')'


def compact(r):
    if not r:return '—'
    if censored(r):return rowlink(r,'中止 @ '+num(r['end_head_mm'],1))
    number=kn(r['max_before_first_or_observed_N'])
    value=num(side(r),1) if side(r) is not None and not lost(r) else what(r)
    return rowlink(r,number+' / '+value)


def markdown():
    with (RESULT/'comparison.csv').open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f))
    D={(r['solver'],int(float(r['travel_limit_mm'])),r['case']):r for r in rows}
    assert len(D)==len(rows)
    assert all(r['solver'] in SOLVER for r in rows)
    out=[]
    def line(s=''):
        out.append(s)
    def table(cols,records):
        line('| '+' | '.join(cols)+' |')
        line('|'+'|'.join(['---']*len(cols))+'|')
        for data in records:
            assert len(data)==len(cols)
            line('| '+' | '.join(map(str,data))+' |')
        line()
    def grid(solver,position='centre',profile='main',limit=160):
        return [D.get((solver,limit,f'{name}-{position}-{profile}')) for name in NAMES]
    line('# 踏板在哪里先坏，脚下用了多大的力')
    line()
    line('[回到项目](../../README.md) · [下载离线曲线](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/forces.html) · [逐案数据](comparison.csv) · [求解与判定方法](../../FRACTURE.md)')
    line()
    invalid=sum(censored(r) for r in rows)
    sub=[r for r in rows if not censored(r)]
    split=[r for r in sub if lost(r)]
    without=sum(not r['loss_part'] for r in sub)
    if (RESULT/'ramp'/'TRIALS.md').is_file():
        line('直接规定脚力的另一套试验见 [逐步加力与保压](ramp/TRIALS.md)。两种加载程序分别统计。')
        line()
    line(f'合计 {len(rows)} 条按行程驱动的过载时程，其中 {invalid} 条因数值问题中止。在其余 {len(sub)} 条中，'
         f'{without} 条未见实体单元退出，{len(split)} 条检测到踏板臂整体跨度或踏面到两孔的金属路径中断。'
         '延长段包含与基础行程相同的前段。不同设置的结果相关，不能用这些数字估计故障率。')
    line()
    if not split:
        line('**没有得到四家踏板臂断成两截的力。** 下表的脚力峰值指首次局部破坏前跨过的最大阻力。一个销孔撕穿一侧，或推杆销整体从孔中脱开，踏板臂都可能仍然相连。')
    else:
        line('**只对已失去金属路径的案例列出断开前力。** 峰值表示之前跨过的最大阻力。只有一侧撕开时，另一侧仍可能连接。')
        line()
        table(['模型','算例','断开前 kN','到断开时曾达到 kN','臂跨度中断 mm','踏面脱离 mm'],
              [[SOLVER[r['solver']],rowlink(r,r['case']),kn(r['before_metal_path_lost_N']),
                kn(r['max_until_metal_path_lost_N']),num(r['arm_span_lost_mm'],1),num(r['shoe_free_mm'],1)] for r in split])
    line()
    line('## 同一脚踩下去，阻力如何变化')
    line()
    line('中网格正踩，参考材料，压头目标 160 mm。力取 1 mm 后向平均，破坏前力避开跨越事件的采样区间。撕穿前一刻往往已经过了峰值。若无单元退出，峰值只表示本次观测最大值。中止的时程不判破坏，短横线表示没有相应记录。')
    line()
    for solver,title in SOLVER.items():
        selected=grid(solver)
        if not any(selected):continue
        line('### '+title)
        line()
        rec=[]
        for name,r in zip(NAMES.values(),selected):
            if not r:continue
            vals=[kn(r['max_before_first_or_observed_N']),num(r['at_head_mm'],1),
                  kn(r['last_before_loss_N']),num(r['loss_head_mm'],1),
                  kn(r['before_ligament_cut_N']),num(side(r),1),num(r['below_half_10mm_end'],1)]
            rec.append([rowlink(r,name),*(vals if not censored(r) else ['—']*7),what(r)])
        table(['答卷','峰值 kN','峰值行程 mm','局部破坏前 kN','局部破坏 mm','撕穿前 kN',
               '撕穿 mm','降至半载 mm','材料状态'],rec)
    line('降至半载按首次局部破坏后的完整 10 mm 区间平均判断，记录第一次不超过前述峰值一半的窗口终点。压头短暂离开踏面时也可能出现零读数。')
    line()
    line('## 哪些结果对计算条件敏感')
    line()
    line('每格为「峰值 kN / 单侧撕穿行程 mm」，点开可查算例。只有局部破坏或未破坏时写明状态。「中止 @」后为最后可用的压头行程，单位 mm。每行只改变所列条件。较早或较晚破坏、低硬化和高硬化对 S 与 Q 同时调整。只改变 Q 抗拉强度的三组仅适用于原答卷中使用 Q 的设计。')
    line()
    shown=set()
    for where,name in [('centre','正踩'),('right','右偏 35 mm')]:
        record=[]
        for solver,title in SOLVER.items():
            for profile in PROFILES:
                selected=grid(solver,where,profile)
                if not any(selected):continue
                shown.update(r['evidence'] for r in selected if r)
                record.append([title,LABELS[profile],*map(compact,selected)])
        if record:
            line('### '+name)
            line()
            table(['模型','条件',*NAMES.values()],record)
    line('## 撕穿以后，推杆还受到多少力')
    line()
    line('对照实体间距和整圈分力两种算法。推杆反力取轴向每 0.1 mm 行程平均值的绝对值，再向后平均 10 mm。参照值为首次单元失效以前的最大 10 mm 均值，无失效就取观测最大值。末段为正踩行程的最后 10 mm。推杆反力和脚力分别在不同位置测量，不能混用。')
    line()
    with (RESULT/'transmission.csv').open(encoding='utf8',newline='') as f:
        transmission={r['source']:r for r in csv.DictReader(f)}
    for solver in ['hull','ring']:
        rec=[]
        for profile in ['coarse','main','fine','half_speed']:
            for i,name in enumerate(NAMES.values()):
                row=grid(solver,profile=profile)[i]
                if not row or row['stop']!='travel_limit' or float(row['end_head_mm'])!=160:continue
                a=transmission[str(Path(row['evidence']).with_suffix('.csv').as_posix())]
                ext=grid(solver,profile=profile,limit=300)[i]
                b={}
                if ext and ext['stop']=='travel_limit' and float(ext['end_head_mm'])==300:
                    b=transmission[Path(ext['evidence']).with_suffix('.csv').as_posix()]
                rec.append([LABELS[profile],rowlink(row,name),kn(a['reference_10mm_N']),
                            kn(a['end_10mm_N']),num(a['end_percent'],1)+'%',num(b.get('end_10mm_N'),1),
                            num(b.get('stays_below_1pct_mm'),1)])
        if rec:
            line('### '+SOLVER[solver])
            line()
            table(['条件','答卷','参照 kN','150–160 mm 平均 kN','占参照','290–300 mm 平均 N','持续低于 1% 的行程 mm'],rec)
    line('最后一列取延长段中从此到终点所有 10 mm 窗口都低于参照值 1% 的首个窗口终点，并要求后面至少还有 10 mm 数据。暂时降到零、随后再次受力时，前一次降到零不计入。这是事后描述，不能据此确定接触已消失，更不能当作制动失效标准。[全部推杆数据](transmission.csv)还给出 20%、10%、5% 三种读数。中止和未满足条件的记录留空。')
    line()
    line('## 延长段的几何检查')
    line()
    line('只延长前 160 mm 已完整走完的工况。只有找到可以隔开全部剩余踏板与推杆销节点的平面，才给间距下界。留空可能因为凸包仍重叠。即使证实几何脱开，也不能反推脱开的瞬间或真实踏板断裂力。')
    line()
    for solver,folder in [('ring',RESULT/'extended'),('surface',RESULT/'surface'/'extended'),('smooth',RESULT/'smooth'/'extended'),('dense',RESULT/'dense'/'extended'),('hull',RESULT/'hull'/'extended')]:
        if not (folder/'terminal.json').is_file():continue
        cases={r['case']:r for r in load(folder/'terminal.json')}
        rec=[]
        for profile in PROFILES:
            for name,r in zip(NAMES.values(),grid(solver,profile=profile,limit=300)):
                if not r:continue
                shown.add(r['evidence'])
                item=cases[r['case']]
                cert=item['certificate']
                lower=num(cert['lower_mm']) if cert and not censored(r) else '—'
                rec.append([LABELS[profile],rowlink(r,name),what(r),STOPS[r['stop']],
                            num(item['snapshot_mm'],1),lower])
        line('### '+SOLVER[solver])
        line()
        table(['条件','答卷','材料状态','停止原因','末快照 mm','末快照间距下界 mm'],rec)
    if (RESULT/'hull'/'extended'/'separation.json').exists():
        rec=[]
        for r in load(RESULT/'hull'/'extended'/'separation.json'):
            proof=r['certificates']
            if r['stop']!='travel_limit':continue
            rec.append([NAMES[r['case'].split('-')[0]],num(proof[0]['head_mm'],1) if proof else '—',
                        len(proof),'是' if r['certified_to_end'] else '未确认',
                        num(proof[-1]['lower_mm']) if r['certified_to_end'] else '—',
                        num(r['final_10mm_abs_fork_N'],1)])
        if rec:
            line('中网格正踩的[逐帧推杆销脱开证据](hull/extended/separation.json)分开计算整根销与全部仍承载的踏板金属。只有首次找到分离平面后每张快照都能证明分开，才记为持续到末帧。间隔未采样的运动仍有不确定性。')
            line()
            table(['实体间距对照','首张确认行程 mm','已确认快照数','持续到末帧','末帧间距下界 mm','末 10 mm 推杆反力 N'],rec)
    assert shown=={r['evidence'] for r in rows}
    line('## 数值检查')
    line()
    line('2000 N 与原 CalculiX 单向承压工况按同一测点对照。按模型汇总四家正踩和右偏共八次。低载差值越小，只说明这一段越接近参照计算。')
    line()
    compare=[]
    for solver,src in [('axis',RESULT/'validation.json'),('ring',RESULT/'ring'/'proof.json'),
                       ('surface',RESULT/'surface'/'proof.json'),('smooth',RESULT/'smooth'/'proof.json'),('dense',RESULT/'dense'/'proof.json'),('hull',RESULT/'hull'/'proof.json')]:
        if not src.is_file():continue
        data=load(src)
        def span(field):
            vals=[s[field]*100 for s in data['low']]
            return f'{min(vals):+.2f}% 至 {max(vals):+.2f}%'
        compare.append([f'[{SOLVER[solver]}]({src.relative_to(RESULT).as_posix()})',
                        span('relative_displacement'),span('relative_fork'),
                        num(max(abs(s['balance_N']) for s in data['low']),1)])
    table(['接触模型','踏面位移差','推杆反力差','最大合力不平衡 N'],compare)
    diag=[]
    for solver,title in SOLVER.items():
        selected=[r for r in grid(solver) if r and not censored(r)]
        if not selected:continue
        diag.append([title,len(selected),*[num(max(abs(float(r[field])) for r in selected),3,100)+'%'
                   for field in ('peak_KE_internal','peak_force_imbalance','max_work_error')]])
    table(['中网格正踩最大值','有效条数','峰值动能占内力功','峰值力不平衡','5 mm 后最大功差占比'],diag)
    line('显式动力计算会有惯性和振动。360° 孔壁一圈上的接触力平衡、整体支承反力平衡、功差和实体间是否重叠是不同的检查。凸包重叠指标取离散快照的最大值，不能当作实际穿透深度。对应重叠也可能发生在首次删除以前。')
    line()
    overlap=[]
    for solver,folder in [('ring',RESULT/'extended'),('surface',RESULT/'surface'),('smooth',RESULT/'smooth'),('dense',RESULT/'dense'),('hull',RESULT/'hull')]:
        if not (folder/'interference.json').is_file():continue
        data=load(folder/'interference.json')
        checks=data['cases'] if solver=='ring' else data
        for item in checks:
            key=item['name'] if solver=='ring' else item['case'].split('-')[0]
            overlap.append([SOLVER[solver],NAMES[key],len(item['samples']),num(item['samples'][-1][1],1),
                            num(item['max_deficit_mm'],3),num(item['max_after_first_loss_mm'],3)])
    table(['方法','答卷','状态数','末帧 mm','最大指标 mm','首次局部破坏后最大 mm'],overlap)
    witness=load(RESULT/'inclusion.json')
    line('进一步用[三线性单元内部检查](inclusion.json)核实几何穿透。每帧只检查凸包重叠指标最大的那一对单元。下表给出两件金属同时占有的小立方体边长的可证下界，单位 mm。这个数值与侵入深度的定义不同。未找到立方体的帧也不能据此认定没有相交。')
    line()
    common=[]
    for solver,title in SOLVER.items():
        for name,label in NAMES.items():
            items=[r for r in witness if r['solver']==solver and r['name']==name]
            if not items:continue
            valid=[r for r in items if r['certificate']]
            before=[r for r in valid if not r['removed']]
            size=max((r['certificate']['cube_edge_mm'] for r in valid),default=None)
            earliest=min((r['head_mm'] for r in valid),default=None)
            common.append([title,label,len(items),len(valid),len(before),num(earliest,1),num(size,4)])
    table(['方法','答卷','候选帧','确认相交帧','其中首次删除前','最早确认帧行程 mm','最大边长下界 mm'],common)
    line('最早确认帧只反映离散快照，不代表相交起点。相交违反理想不可穿透条件。结果只能说明相应数值假设下的响应。即使低载对照、功差和末帧分离证据通过，也不能消除中途的接触误差。')
    line()
    guards=[]
    for r in rows:
        if r['solver']!='hull':continue
        stats=load(RESULT/r['evidence'])['guard']['statistics']
        value=num(stats['projected_minimum_or_threshold_mm'],6)
        if stats['first_active_step'] is None:value='≥ 0.04'
        guards.append([rowlink(r,r['case']),num(r['travel_limit_mm'],0),stats['failure_mask'],
                       stats['first_active_step'] or '—',value,stats['largest_single_pair_N_ceiling'],what(r)])
    if guards:
        line('### 两根销轴和踏板实体间的附加约束')
        line()
        line('沿用整圈分力，另对存活的臂、踏面与两根销轴的实体凸包逐步检查。间距不足 0.04 mm 时增加短程斥力。该附加约束只用来检查接触近似对结果的影响。表内间距来自离散步的投影下界，未在步间进行连续碰撞检测。单对附加力是某一对单元的力，不能当成脚力。')
        line()
        table(['算例','行程上限 mm','异常码','首个激活步','最小间距下界 mm','单对附加力最大值向上取整 N','结果'],guards)
        line('异常码为零只表示附加间距算法没有触发保护。原有网格和接触检查仍可中止计算。遇到中止时，诊断统计可能包含被拒绝的最后批次，不能作断裂判定。')
        line()
        rec=[]
        for item in load(RESULT/'hull'/'spacing.json')['cases']:
            name=item['case'].split('-')[0]
            rec.append([NAMES[name],item['snapshots'],item['positive_both'],
                        num(item['minimum_pivot_mm'],5),num(item['minimum_output_mm'],5)])
        line('用 CPU 再检查[两根销轴与臂、踏面的空间间距](hull/spacing.json)。这里只对照中网格正踩的离散快照，包括初始状态和已发布的延长段。表内数值是扣除取整余量后的保守下界。大于零就能将两个集合分开，零表示不能确认。')
        line()
        table(['答卷','快照数','两根销均无金属穿透的快照','主轴间距下界最小值 mm','推杆销间距下界最小值 mm'],rec)
        line('虚拟衬套仍可在金属表面隔开时传力。此项只检查金属有没有互相穿过。它不能确定推杆是否脱开、踏板是否断裂或实际刹车能否工作。')
        line()
    supplements(out,table)
    return '\n'.join(out).rstrip()+'\n'


def supplements(out,table):
    line=out.append
    line('## 用公开拉伸试验检验材料假设')
    line('')
    line('第一组用同一来源的试验数值设置曲线，属于回算。起始截面轻微减薄用于确定缩颈位置。首个单元退出时的标距应变与文献断后值含义不同。')
    line('')
    coupons=[]
    for path in [RESULT/'gauges.json',*sorted((RESULT/'gauges').glob('*.json'))]:
        for item in load(path):
            coupons.append([item['grade'],num(item['rate_mm_ms'],1),num(item['initial_width_reduction'],2,100),
                            num(item['source_UTS_MPa'],0),num(item['peak_MPa'],1),
                            num(item['source_break_strain'],1,100),num(item['first_loss'],1,100)])
    table(['试样','速度 mm/ms','减薄 %','来源峰值 MPa','回算峰值 MPa','来源断裂应变 %','首个退出时应变 %'],coupons)
    holes=[]
    for path in sorted((RESULT/'perforated').glob('*.json')):
        f=load(path)
        r=f['result']
        holes.append([f"[R{f['radius']}]({path.relative_to(RESULT).as_posix()})",f['grid'],
                      num(f['rate_mm_ms'],1),f['reference_net_UTS_MPa'],num(r['net_peak_MPa'],1),
                      num(r['relative_to_experiment'],2,100)+'%',span(r['first_extension_mm']),
                      span(r['split_extension_mm']),f['stop']])
    if holes:
        line('第二组为独立论文中的 S355MC 带方孔试样，直接沿用踏板 S 参数。下表用净截面名义应力比较，行程是整个试样的延长量。首损和完全分开分别用事件前后两次记录的行程夹住，读数向外取整到 0.001 mm。即使峰值接近，也不能把该误差套用到踏板。')
        line('')
        table(['圆角 mm','网格','速度 mm/ms','来源峰值 MPa','计算峰值 MPa','相对偏差','首损 mm','分开 mm','结束'],holes)
    line('[来源、方法、材料差异与限制](../../FRACTURE.md)应连同结果阅读。工装和答案都是虚拟的，任何表格都不能替代零件台架验证。')


def save():
    TARGET.write_text(markdown(),encoding='utf8',newline='\n')
    from . import columns
    if columns.ready():
        columns.PAGE.write_text(columns.page(),encoding='utf8',newline='\n')


def verify():
    assert markdown()==TARGET.read_text(encoding='utf8')
    print('Verified the reading guide against all released cases and coupon results')


if __name__=='__main__':
    save()
    verify()
