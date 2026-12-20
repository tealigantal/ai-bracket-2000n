"""Timed Chinese captions and numerical checks for a continuous 150-second move."""
from pathlib import Path

if __package__:
    from .readings import FPS,COUNT,NAMES,EVENTS,NICK,OUT,MARKS,read
else:
    from readings import FPS,COUNT,NAMES,EVENTS,NICK,OUT,MARKS,read

# The captions are local to the stroke-controlled series. Do not quote the
# separate force-controlled results on this clock.
CUES=[
 (.30,4.25,'四家 AI 的刹车踏板，哪里先断？','从直径 14 mm 的推杆销看起'),
 (4.65,8.5,'往后退，看整套踏板','橙色是推杆销，青色圆轴是转轴'),
 (8.9,14.12,'同一套安装位，每家 100 点预算','四份方案分开计算，在这里排成一列'),
 (14.75,19.1,'四台压头一起走','每台走过的距离相同，脚下的阻力可以不同'),
 (19.45,24.48,'正踩踏面中央','青色方块是 30 × 20 mm 的受力区'),
 (25.,29.4,'沿着踏板臂往上走','推杆销把力传向制动系统'),
 (30.,33.58,'先看 Kimi 的推杆销','留意销孔和右侧外缘之间的金属'),
 (33.92,37.96,'脚下阻力到了失效前峰值','这时是 14.93 kN，销孔还没撕穿'),
 (38.27,42.05,'孔边开始局部破坏','橙红色标出新露出的面'),
 (42.34,46.6,'Kimi 一侧撕穿','压头走到 67.45 mm，另一侧还有金属连接'),
 (47.2,50.24,'下一个工位是 Qwen','对比相同行程下的另一套设计'),
 (50.74,55.26,'豆包和 Qwen 相继出现局部破坏','两套失效前的峰值都约 14.81 kN'),
 (55.99,60.18,'Qwen 的裂口也通到了外缘','回到 01 号，看看豆包的另一面'),
 (60.58,65.28,'豆包的销孔单侧撕穿','孔边通了一侧，整条踏板臂仍连着'),
 (65.92,71.1,'转向 03 号，DeepSeek','其他三套已经撕穿了销孔一侧'),
 (71.94,74.38,'失效前峰值 15.26 kN','压头行程 85.5 mm'),
 (74.64,77.78,'孔边出现局部失效','推杆还有反力'),
 (78.18,82.76,'四套都出现单侧撕穿','DeepSeek 此时的压头行程为 93.80 mm'),
 (83.13,87.5,'走到 160 mm，继续压','看裂口能不能让整根推杆销脱开'),
 (87.95,91.2,'反力变小，销就脱开了吗？','还要检查销和踏板臂之间有没有间隙'),
 (91.64,95.35,'Kimi 已经确认脱开','镜头里的 DeepSeek 还要继续检查'),
 (95.75,100.12,'四套都确认了推杆销脱开','在保存的几何中，销和踏板臂之间已有间隙'),
 (100.65,105.35,'让压头停在 300 mm','固定四套模型的形状，只移动相机'),
 (105.88,110.46,'先从豆包的孔边进去','下方裂口通向外缘，对面的缺口只进了一部分'),
 (110.94,115.52,'越过孔壁，前面是 Qwen','镜头从厚度方向穿过开口'),
 (116.23,119.96,'看一眼仍然相连的金属','撕穿一侧和整条断开是两件事'),
 (120.43,125.36,'穿过 Qwen 的销孔','踏板臂的设计厚度为 12 mm'),
 (126.12,130.28,'前方是 DeepSeek','橙红色是计算中单元退出后露出的面'),
 (130.8,134.72,'这里有 18 个单元退出承载','方块状边缘来自网格，实物断口会有差别'),
 (135.18,140.95,'最后穿过 Kimi','推杆销已经脱开，整条臂仍有连接'),
 (141.55,145.43,'四套都失去了原有的传力路径','这组试验控制压头行程，没有测到整臂断开力'),
 (145.82,149.95,'销孔撕穿了，踏板臂还连着','材料损伤参数未经实物标定，不能给出实车踩断力')]

# The dials always follow one identified bay. Switch in transit, once the
# previous assembly has left the centre of the frame.
FOCUS=[(0,0),(7.5,None),(17.25,3),(45.76,None),(47.4,1),(59.17,None),
       (60.4,0),(66.6,None),(68.6,2),(99.08,None),(102.8,0),(115.65,1),
       (125.74,2),(133.93,3),(141.55,None)]


def bay(sec):
    return next(i for t,i in reversed(FOCUS) if t<=sec)


def clock(t):
    total=round(t*1000)
    return f'00:{total//60000:02d}:{total//1000%60:02d},{total%1000:03d}'


def subtitle():
    return '\n\n'.join(f'{i+1}\n{clock(a)} --> {clock(b)}\n{first}\n{second}'
                       for i,(a,b,first,second) in enumerate(CUES))+'\n'


def check_cues(rows):
    prev=0
    for a,b,title,detail in CUES:
        assert prev<=a<b<=COUNT/FPS and b-a>=2.
        assert len(title)<=19 and len(detail)<=27,(title,detail)
        prev=b
    assert len(rows)==COUNT and all(n==int(r['frame_zero_based']) for n,r in enumerate(rows))
    assert [r['crossing'] for r in rows if r['crossing']]==list(NAMES)
    for r in rows:
        if r['crossing']:assert NAMES[bay(float(r['second']))]==r['crossing']
    for j,i,expected in [(7,3,1),(8,3,2),(9,3,3),(11,1,2),(11,0,2),(12,1,3),(13,0,3),
                         (14,2,0),(15,2,1),(16,2,2),(17,2,3),(19,2,3),(20,3,4),(21,2,4)]:
        a,b,*_=CUES[j]
        for frame in range(int(a*FPS)+1,int(b*FPS)+1):
            assert rows[frame][NAMES[i]+'_state']==EVENTS[expected],(j,i,expected,frame)
    for name in NAMES:
        phase=[EVENTS.index(r[name+'_state']) for r in rows]
        assert sorted(set(phase))==list(range(5)) and phase==sorted(phase)
        for i,r in enumerate(rows):
            assert bool(int(r[name+'_removed']))==(phase[i]>=2)
            assert bool(r[name+'_certificate_step'])==(phase[i]==4)
        assert rows[round(78.18*FPS)][name+'_state']=='one_side_open'
        assert rows[round(95.75*FPS)][name+'_state']=='separation_certified'
    assert rows[-1]['deepseek_removed']=='18'
    assert float(rows[round(105*FPS)]['head_mm'])==300
    assert all(bay(i/FPS) in (0,1,2,3,None) for i in range(COUNT))


if __name__=='__main__':
    check_cues(read())
    print('Checked',len(CUES),'timed captions')
