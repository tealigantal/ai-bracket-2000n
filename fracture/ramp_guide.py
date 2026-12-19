"""A separate reading guide for externally imposed pedal force, in solver time."""
from .force_ramp import ROOT,PROFILES
from .evidence import load
from .tracking import NAMES

PAGE=ROOT/'TRIALS.md'
LABEL=dict(zip(NAMES,['豆包','Qwen','DeepSeek','Kimi'],strict=True))
MODE={'rise':'标准速率','slow':'速率减半','slower':'四分之一速率','coarse':'粗网格','fine':'细网格',
      'step':'时间步缩短','right':'右偏 35 mm','hold14':'14 kN 保压','hold15':'15 kN 保压'}
STOPS={'time':'程序到时','stroke':'踏面到行程','arm_span':'整臂路径中断','shoe_free':'踏面路径中断',
       'face_turned':'踏面背转','patch_lost':'加载面脱离','crossed_fork':'越过推杆',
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
    return '未见单元退出'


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
    line=lines.append
    def table(header,items):
        line('|'+'|'.join(header)+'|')
        line('|'+'|'.join(['---']*len(header))+'|')
        for row in items:
            assert len(row)==len(header)
            line('|'+'|'.join(map(str,row))+'|')
        line()
    line('# 直接规定脚力，踏板会怎样')
    line()
    line('[项目首页](../../../README.md) · [加力方法](../../../FRACTURE.md#直接加力的独立对照) · [事件表](events.csv) · [逐案复核](summary.json) · [按行程驱动的另一组](../RESULTS.md)')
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
        records=[]
        for r in current:
            x=tear(r)
            fields=[fmt(r['first_loss']),fmt(x),fmt(x,'time_ms',1),fmt(x,'shoe_mm',1),
                    fmt(r['paths']['arm_span']),fmt(r['paths']['shoe_free'])]
            if r['numerically_censored']:fields=['—']*6
            records.append([link(r),*fields,f"{r['observed_N']*.001:.2f}",status(r),STOPS[r['status']]])
        table(['答卷','首次局部破坏 kN','孔边撕穿 kN','撕穿时刻 ms','撕穿时位移 mm',
               '整臂中断 kN','踏面路径中断 kN','记录到 kN','材料状态','停止原因'],records)
        if profile.startswith('hold'):
            def elapsed(k):
                if k is None:return '—'
                if k['force_N']<prg.cap-.001:return '升力阶段'
                return f"{k['time_ms']-(prg.cap/prg.rate+6):.2f} ms"
            details=[]
            for r in current:
                if r['numerically_censored']:continue
                max_t=min(prg.end(),r['end_ms'])
                hold=min(prg.hold,max(0.,max_t-(prg.cap/prg.rate+6)))
                if r['observed_N']<prg.cap-.001:hold=0.
                details.append([link(r),f'{hold:.2f}',elapsed(r['first_loss']),elapsed(tear(r))])
            if details:
                table(['答卷','保压记录约 ms','达到设定力后多久首次局部破坏','达到设定力后多久撕穿'],details)
    assert seen==set(index)
    line('## 这些力对网格和加力速度有多敏感')
    line()
    line('每格为首次局部破坏与单侧撕穿时施加的力，单位 kN。中止后不补数字。保持几何及假设材料不变。')
    line()
    data=[]
    for profile in ['coarse','rise','fine','step','slow','slower']:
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
    line('## 如何核对')
    line()
    line('一行 CSV 对应一个完整积分批次。end_command_N 为末端指令，mean_foot_N 为实际施加力的批次平均。'
         '批次有可能超过终止位移，材料事件只统计至首次到达限位的步。'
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
    line('检查通过只支持所列数值实现。压力分布、材料断裂参数、焊缝、车身、摩擦、止挡和人体运动都没有实物标定。')
    return '\n'.join(lines)+'\n'


def save():
    PAGE.write_text(render(),encoding='utf8',newline='\n')


def verify():
    assert PAGE.read_text(encoding='utf8')==render()
    print('Verified the force-control guide')


if __name__=='__main__':
    save()
    verify()
