"""A separate reading guide for externally imposed pedal force, in solver time."""
from .force_ramp import ROOT
from .force_levels import HOLDS,ORDER
from .fourth import PROFILES,CROSS
from .contact_refresh import REFERENCE
from . import unload
from .evidence import load
from .tracking import NAMES

PAGE=ROOT/'TRIALS.md'
LABEL=dict(zip(NAMES,['豆包','Qwen','DeepSeek','Kimi'],strict=True))
MODE={'rise':'基准速率','slow':'速率减半','slower':'四分之一速率','coarse':'粗网格','fine':'细网格',
      'step':'时间步缩短','right':'右偏 35 mm','hold14':'14 kN 保压','hold15':'15 kN 保压'}
MODE.update({k:f'{n/1000:g} kN 保压' for n,k in HOLDS.items()})
MODE[unload.KEY]='14 kN 后卸载'
MODE['g4']='加密网格 G4'
MODE['rapidG1']='粗网格 · 每 16 步更新接触候选'
MODE.update({k:'15 kN 保压 · '+MODE[src] for k,src in CROSS.items()})
STOPS={'time':'程序到时','stroke':'踏面到行程','arm_span':'整臂路径中断','shoe_free':'踏面路径中断',
       'face_turned':'踏面背转','patch_lost':'加载面脱离','crossed_fork':'受力斑到达推杆站位',
       'numerical_limit':'数值中止','contact_search':'接触中止'}
PARTS={'arm':'踏板臂','pad':'踏面','output':'推杆销','pivot':'主轴','left':'左吊耳','right':'右吊耳'}


def first(*events):
    return min((v for v in events if v),key=lambda a:a['step'],default=None)


def tear(r):
    return first(*(r['paths'][k] for k in ('negative_z','positive_z')))


def split(r):
    return first(*(r['paths'][k] for k in ('arm_span','shoe_free')))


def status(r):
    if r['numerically_censored']:return STOPS[r['status']]
    if split(r):return '臂或踏面路径中断'
    if r['paths']['output_pin'] or r['paths']['pivot_pin']:return '销轴路径中断'
    if tear(r):return '两侧撕穿' if r['paths']['negative_z'] and r['paths']['positive_z'] else '孔边单侧撕穿'
    if r['first_loss']:return '、'.join(PARTS[k] for k in r['first_parts'])+'局部破坏'
    if r['first_damage']:return '发生软化，未见单元退出'
    return '未触发损伤'


def fmt(event,field='force_N',scale=.001):
    return f'{event[field]*scale:.2f}' if event else '—'


def render():
    rows=load(ROOT/'summary.json')
    index={r['case']:r for r in rows}
    assert len(index)==len(rows)
    seen=set()
    def group(profile):
        for key in NAMES:
            r=index.get(key+'-'+profile)
            if r:
                seen.add(r['case'])
                yield r
    def link(r):
        return '['+LABEL[r['name']]+'](cases/'+r['case']+'.csv)'
    lines=[]
    def line(value=''):
        lines.append(value)
    def table(header,items):
        line('|'+'|'.join(header)+'|')
        line('|'+'|'.join(['---']*len(header))+'|')
        for row in items:
            assert len(row)==len(header)
            line('|'+'|'.join(map(str,row))+'|')
        line()
    line('# 直接规定脚力，踏板会怎样')
    line()
    line('[项目首页](../../../README.md) · [加力方法](../../../FRACTURE.md#直接加力的独立对照) · [同力三维观察台](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/inspect.html) · [回放方法](../../../FRACTURE.md#同一脚力下观察四套踏板) · [事件表](events.csv) · [逐案复核](summary.json) · [按行程驱动的另一组](../RESULTS.md)')
    line()
    good=[r for r in rows if not r['numerically_censored']]
    broken=[r for r in good if split(r)]
    line(f'共 {len(rows)} 条独立起步的力控时程，{len(rows)-len(good)} 条数值中止。其余 {len(good)} 条中，'
         f'{sum(bool(tear(r)) for r in good)} 条出现至少一侧孔边撕穿，{len(broken)} 条失去整臂或踏面到两孔的材料路径。'
         '不同工况不能当作重复抽样，不能由此计算断裂概率。')
    line()
    if not broken:line('**本组没有测到整臂断成两段的力。**')
    else:line('**整臂与踏面按材料路径逐项判断。** 踏面脱离也可能发生在踏板臂仍相连时。')
    line()
    line('台架按时间持续加力。首个实体单元退出、推杆孔边一侧撕穿、整臂连接消失是三个不同事件。'
         '表格按各自发生的那一积分步读施加力，不做行程平均。位移取受力斑的实际位移。横线表示本次未观察到或记录中止。'
         '峰后失稳时理想加载器仍追着踏面施力，不能用这些动态结果推算真实车辆的踩断力。')
    line()
    primary=list(group('rise'))
    if len(primary)==4:
        line('## 同一瞬间的踏面位移与损伤')
        line()
        line('每格先列位移，单位 mm，再列到达该力时整套总成已经出现的现象。'
             '“未触发”只表示还未达到损伤起始条件，可能已经屈服或存在塑性变形。'
             '“软化”指至少一个积分点触发损伤模型，“局部破坏”指已经有实体单元停止传力。'
             '以首次达到各档的时刻为准，行程结束后不外推。位移按相邻批次插值。')
        line()
        cells={k:{v['force_N']:v for v in r['levels']} for k,r in zip(NAMES,primary,strict=True)}
        phases={'before_damage':'未触发','softening':'软化','lost':'局部破坏','one_side':'单侧撕穿',
                'arm_span':'整臂中断','shoe_free':'踏面脱离'}
        matrix=[]
        for f in sorted(set().union(*(set(t) for t in cells.values()))):
            entry=[f'{f} N']
            for r in primary:
                v=cells[r['name']].get(f)
                entry.append('—' if not v or r['numerically_censored'] else
                             f"{v['shoe_mm']:.3f}　{phases[v['stage']]}")
            matrix.append(entry)
        table(['正踩，200 N/ms',*LABEL.values()],matrix)
        def location(items):
            return '、'.join(PARTS[p] for p in items) if items else '—'
        def stages(r):
            d=r['first_damage']
            if r['numerically_censored']:return [link(r),*['—']*5]
            return [link(r),fmt(d),location(d['parts'] if d else []),fmt(r['first_loss']),
                    location(r['first_parts']),fmt(tear(r))]
        table(['答卷','触发损伤 kN','最早软化的零件','首个单元退出 kN','最早退出的零件','孔边撕穿 kN'],
              [stages(r) for r in primary])
    plateau=[n for n in ORDER if any(k+'-'+HOLDS[n] in index for k in NAMES)]
    if plateau:
        line('## 不再增加脚力，裂口还会继续吗')
        line()
        if all(k+'-'+p in index for k in NAMES for p in ('hold14','hold15')):
            line('[下载保压位移和推杆反力交互图](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/hold.html) · [查看截图](hold.png)')
            line()
        line('每次从零开始，按前述速率升到目标力后保持不变，最多 60 ms。下表列出到达目标力后多久发生孔边单侧撕穿。'
             '“未见”要求保压记录满 60 ms。提前停止列出原因。若发生在升力途中，则单列当时的施加力。'
             '本测试为动态加载，保压时仍可能有显著运动，不能据此认定材料发生蠕变。')
        line()
        def at_plateau(n,k,force_profile=None):
            force_profile=force_profile or HOLDS[n]
            r=index.get(k+'-'+force_profile)
            if r is None:return '—'
            if r['numerically_censored']:return '数值中止'
            x=tear(r)
            if x is None:
                if r['status']=='time':
                    assert abs(r['accepted_until_ms']-PROFILES[force_profile].end())<.00001
                    return '未见'
                return STOPS[r['status']]
            delay=x['time_ms']-n/200-6.
            return f'{delay:.2f} ms' if delay>=0 else '升力中 '+fmt(x)+' kN'
        table(['目标力',*LABEL.values()],
              [[f'{n/1000:g} kN',*[at_plateau(n,k) for k in NAMES]] for n in plateau])
        line('同一列只给出已计算的离散工况。没有在两个目标力之间插值，也没有假设破坏随保压力单调。'
             '能保持 60 ms 不撕穿的方案仍可能有损伤或明显变形。')
        line()
        if all(k+'-'+p in index for k in NAMES for p in ('hold14','hold15')):
            from .plateau import WINDOWS,build,windows
            series=windows(build())
            line('### 同样的脚力保持多久会影响结果吗')
            line()
            line('每格列出在给定观察时间内，已经看见孔边撕穿的最低已测目标脚力。'
                 '“未见”要求每档都观察到该时刻且均未撕穿。较小档位有观测缺口时另标星号。'
                 '不能当作起裂力、连续门槛或安全限值。')
            line()
            def smallest(t,k):
                cells=[r for r in series if r['window_ms']==t and r['name']==k]
                yes=[r['cap_N'] for r in cells if r['tear_by_time']=='yes']
                missing=[r['cap_N'] for r in cells if r['tear_by_time']=='unknown']
                if not yes:return '记录不足' if missing else '未见'
                val=min(yes)
                return f'{val/1000:.2f} kN'+('＊' if any(n<val for n in missing) else '')
            table(['保持到',*LABEL.values()],
                  [[f'{t:g} ms',*[smallest(t,k) for k in NAMES]] for t in WINDOWS])
            line('[各档位移、反力和孔边状态 CSV](hold_windows.csv)每行只对应一套踏板的一个保持时间。'
                 '推杆反力使用不晚于该时间的最后四个完整批次。'
                 '提前结束时保留末态，没观察到的后续事件标为 unknown。')
            line()
        if any(r['profile'] in CROSS for r in rows):
            line('### 15 kN 保压对网格的敏感性')
            line()
            line('只改变网格。每行从零单独计算，时间以达到 15 kN 为原点。'
                 '未在规定行程内完成全部保持时间时显示停止原因。没有发布的格子标为横线。')
            line()
            table(['网格',*LABEL.values()],
                  [[f'G{PROFILES[key].grid}',*[at_plateau(15000,k,key) for k in NAMES]]
                   for key in ('hold15G1','hold15','hold15G3','hold15G4')
                   if key!='hold15G4' or any(group(key))])
    for profile,prg in PROFILES.items():
        current=list(group(profile))
        if not current:continue
        name=MODE[profile]
        line('## '+name)
        line()
        origin='正踩' if not prg.offset else '右偏 35 mm'
        line(f'{origin}，G{prg.grid}，{prg.rate} N/ms，上限 {prg.cap/1000:g} kN，达到上限后最多保压 {prg.hold} ms。'
             '前 12 ms 平滑起步。受力斑先到 160 mm 或触发保护时提前结束。')
        line()
        if profile in REFERENCE:
            line('接触候选列表改为每 16 步重建。基准组每 64 步重建，两个版本的包围盒扩张限值均为 0.30 mm。'
                 '原记录和复核记录分开列出。接触搜索中止不能算作撕穿。')
            line()
        if profile==unload.KEY:
            line('此组 136 ms 开始减力，212 ms 完全卸载，随后保留 120 ms 自由响应。'
                 '复算首段和既有 14 kN 保压组对齐到开始卸载之前。下表“记录到”列表示最高加载力。')
            line()
        records=[]
        for r in current:
            x=tear(r)
            fields=[fmt(r['first_damage']),fmt(r['first_loss']),fmt(x),fmt(x,'time_ms',1),fmt(x,'shoe_mm',1),
                    fmt(r['paths']['arm_span']),fmt(r['paths']['shoe_free'])]
            if r['numerically_censored']:fields=['—']*7
            records.append([link(r),*fields,f"{r['observed_N']*.001:.2f}",status(r),STOPS[r['status']]])
        table(['答卷','触发损伤 kN','首次局部破坏 kN','孔边撕穿 kN','撕穿时刻 ms','撕穿时位移 mm',
               '整臂中断 kN','踏面路径中断 kN','记录到 kN','材料状态','停止原因'],records)
        if profile.startswith('hold'):
            def elapsed(k):
                if k is None:return '—'
                if k['force_N']<prg.cap-.001:return '升力阶段'
                return f"{k['time_ms']-(prg.cap/prg.rate+6):.2f} ms"
            details=[]
            for r in current:
                if r['numerically_censored']:continue
                max_t=r['accepted_until_ms']
                hold=min(prg.hold,max(0.,max_t-(prg.cap/prg.rate+6)))
                if r['observed_N']<prg.cap-.001:hold=0.
                start=next((v for v in r['levels'] if v['force_N']==prg.cap),None)
                position=f"{start['shoe_mm']:.2f}" if start else '—'
                details.append([link(r),f'{hold:.2f}',position,elapsed(r['first_loss']),elapsed(tear(r)),
                                f"{r['last_complete']['shoe_mm']:.2f}"])
            if details:
                table(['答卷','保压记录约 ms','达到设定力时位移 mm','保压后多久首次局部破坏',
                       '保压后多久撕穿','停止前末个完整批次位移 mm'],details)
        if profile==unload.KEY:
            line('同一测点沿加载方向的位移。尾段指撤力后第 100 至 120 ms。'
                 '回弹量按卸载前的位移减尾段时间平均位移计算。尾段极差和峰值动能用于观察残余运动。'
                 '有限时间内仍有振动，尾段平均不能当作已经达到完全静态平衡的永久变形。')
            line()
            details=[]
            for r in current:
                u=r.get('unload')
                if not u:continue
                details.append([link(r),*[f"{u[k]:.3f}" for k in
                         ['before_unload_mm','at_zero_mm','tail_mean_mm','recovered_mm','tail_range_mm']],
                          f"{u['tail_peak_kinetic_mJ']:.4f}",f"{u['work_returned_J']:.3f}"])
            if details:
                table(['答卷','卸载前 mm','刚回零 mm','尾段平均 mm','回弹量 mm','尾段极差 mm',
                       '尾段动能峰值 mJ','退回的功 J'],details)
            line('[独立卸载指令校验](unload-check.json) · [测量时窗](../../../FRACTURE.md#从-14-kn-撤掉脚力)')
            line()
    assert seen==set(index)
    line('## 这些力对网格和加力速度有多敏感')
    line()
    line('每格为首次局部破坏与单侧撕穿时施加的力，单位 kN。中止后不补数字。保持几何及假设材料不变。')
    line()
    data=[]
    for profile in ['coarse','rise','fine','g4','step','slow','slower']:
        a=list(group(profile))
        if not a:continue
        by={r['name']:r for r in a}
        def cell(key):
            if key not in by:return '—'
            r=by[key]
            if r['numerically_censored']:return '中止'
            if not r['first_loss']:return '未见局部破坏'
            return fmt(r['first_loss'])+' / '+fmt(tear(r))
        data.append([MODE[profile],*[cell(k) for k in NAMES]])
    if data:table(['正踩',*LABEL.values()],data)
    if plateau:
        from .reaction import display,CHECKPOINTS
        line('## 同样保持脚力，推杆还有多少反力')
        line()
        line('表中反力单位为 kN，沿制动方向压缩为正。时钟从脚力达到各自的目标值开始。'
             '在所选时刻读取此前最后四个完整批次的推杆支承反力均值，约覆盖 0.96 ms。'
             '未到时已停止的试验留空。每行的末次反力对应不同时间，不能拿它作同时比较。')
        line()
        table(['答卷','脚力 kN',*[f'保持 {t:.2f} ms' for t in CHECKPOINTS],
               '末次完整批次 ms','末次反力'],
              [[link(r),f'{n/1000:g}',*display(r)] for n in plateau for k in NAMES
               if (r:=index.get(k+'-'+HOLDS[n]))])
        from .reaction import read as reactions
        windows=[]
        for n in plateau:
            for k in NAMES:
                r=index.get(k+'-'+HOLDS[n])
                if not r:continue
                def latest(count):
                    samples=reactions(r,count=count)
                    if not samples or r['accepted_until_ms']-n/r['rate_N_ms']-6<7.1:return '—'
                    return f'{next(z for t,z in reversed(samples) if t<=7.1):.2f}'
                windows.append([link(r),f'{n/1000:g}',*[latest(c) for c in (2,4,6)]])
        line('同在保持 7.10 ms 时，改变计算均值的窗口长短。下列三栏均为推杆反力 kN。')
        line()
        table(['答卷','脚力 kN','约 0.48 ms','约 0.96 ms','约 1.44 ms'],windows)
        line('推杆反力受杠杆、惯性和接触影响。数值模型把推杆销两端的 z 向锁定，'
             '不含主缸、液压和车轮，反力不能换算成制动距离。')
        line()
    line('## 何时开始有明显的动力效应')
    line()
    line('直接加力相当于一个能追着踏面运动的理想加载器。撕穿以后它仍在做功，踏板可能迅速加速。'
         '速度按连续两个批次末位移之差除以时间间隔计算。事件列使用事件前最后一个完整批次。'
         '末段列使用停机条件前最后一个完整批次，剔除跨越行程或保压终点的批次。'
         '这些速度和动能变化只描述数值加载器，不代表人脚的运动能力。')
    line()
    dyn=[]
    for profile in PROFILES:
        for r in group(profile):
            if r['numerically_censored']:continue
            x=tear(r)
            last=r['last_complete']
            def speed(event):
                return f"{event['preceding_batch']['speed_m_s']:.2f}" if event else '—'
            dyn.append([MODE[profile],link(r),speed(r['first_loss']),speed(x),
                        f"{r['max_batch_speed_m_s']:.2f}",f"{last['kinetic_over_internal']*100:.2f}%",
                        f"{last['external_work_J']:.1f}",f"{last['kinetic_J']:.1f}"])
    if dyn:
        table(['工况','答卷','首损前 m/s','撕穿前 m/s','最大批均速 m/s','末段动能 / 内力功','末段外功 J','末段动能 J'],dyn)
    line('## 如何核对')
    line()
    line('一行 CSV 对应一个完整积分批次。end_command_N 为末端指令，mean_foot_N 为实际施加力的批次平均。'
         '终止条件按批次检查。原始末批读数 raw_last_batch_shoe_mm 和 raw_last_batch_ms 可能超出限位或时间。'
         '踏面背转、加载面脱离或到达推杆站位只能在批末识别。出现这些情况时排除整段末批，即使同批也达到 160 mm。'
         '材料事件只统计至 accepted_until_ms。2000 N 位移以相邻批次线性插值。'
         '动能列取首次失效前最后完整批次，未失效时取停止前的完整批次。功差按末批次的动能、内力功、阻尼耗散之和减外力功，再除以外力功。'
         '两根销轴用量化三维坐标独立检查，表中显示能同时证明正间距的快照数及总数。')
    line()
    items=[]
    for profile in PROFILES:
        for r in group(profile):
            q=r['spacing_mm']
            ok=sum(a>0 and b>0 for _,a,b in q)
            disp=r['at_2000_mm']
            items.append([MODE[profile],'['+LABEL[r['name']]+'](cases/'+r['case']+'.json)',
                          '—' if disp is None else f'{disp:.4f}',f"{100*r['kinetic_over_internal']:.3f}%",
                          f"{100*r['end_energy_error_over_work']:+.4f}%",str(ok)+' / '+str(len(q)),r['deleted']])
    table(['工况','答卷','2000 N 时位移 mm','动能 / 内力功','末批功差','快照复核','退出单元数'],items)
    pairs=[(r,r.get('common_ramp')) for r in rows if r.get('common_ramp') and r['profile']!=unload.KEY]
    if pairs:
        line('## 保压前和持续加力组能否重合')
        line()
        line('各次保压从零重新求解。到首次达到上限之前的完整批次，与同一答卷和网格的持续加力组逐列核对。卸载组另与对应的 14 kN 保持组核对。'
             '两列支座反力的浮点求和顺序可能变动，单列最大绝对差。'
             '其余 24 列、已发生的损伤起始及退出记录要求完全相同。核对时不跨越加载曲线分叉的批次。')
        line()
        table(['工况','答卷','完整批次','核对至 ms','吊耳最大差 N','推杆最大差 N'],
              [[MODE[r['profile']],link(r),c['batches'],f"{c['through_ms']:.4f}",
                f"{c['max_body_difference_N']:.6f}",f"{c['max_fork_difference_N']:.6f}"]
                for r,c in sorted(pairs,key=lambda pair:(pair[0]['cap_N'],NAMES.index(pair[0]['name'])))])
    line('## 支座反力和总成运动是否相符')
    line()
    line('把踏面脚力、两端吊耳对总成的约束力、推杆约束力按正负号相加，结合质量和阻尼重算可沿加载方向运动的节点的质心。'
         '表中最大偏差将这个估值与节点坐标比较。重算时每个批次只用一个平均合力，快速变化会带来差异。'
         '再用冲量推算总动量，核对其能否由同一时刻的动能支持。计数只含停机前的快照。'
         '[公式和限制](../../../FRACTURE.md#从支座反力复核运动) · [每张快照的有符号冲量与质心](summary.json)')
    line()
    table(['工况','答卷','可动质量 g','最大质心偏差 mm','动量越界 / 检查数'],
          [[MODE[r['profile']],link(r),f"{m['moving_z_mass_g']:.1f}",
            '—' if m['max_centroid_difference_mm'] is None else f"{m['max_centroid_difference_mm']:.4f}",
            f"{m['exceedances']} / {m['examined']}"]
           for profile in PROFILES for r in group(profile) for m in (r['momentum'],)])
    line('上述复核只针对数值实现。压力分布、材料断裂参数、焊缝、车身、摩擦、止挡和人体运动都没有实物标定。')
    return '\n'.join(lines)+'\n'


def save():
    PAGE.write_text(render(),encoding='utf8',newline='\n')


def verify():
    assert PAGE.read_text(encoding='utf8')==render()
    print('Verified the force-control guide')


if __name__=='__main__':
    save()
    verify()
