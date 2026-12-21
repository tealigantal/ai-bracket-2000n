# 四家 AI，给同一辆虚拟 MPV 设计制动踏板总成

[**直接看四家脚力与断裂读数**](#多大的脚力能踩断) · [**一共算了多少次**](TESTS.md) · [**到 15 kN 后的两种结果**](#到-15-kn-后保持脚力销也会脱出吗) · [**每家交了什么**](#原稿成本与强度对照) · [**试验依据**](#试验依据及边界)

**四家都只交了一套设计，均在 100 点预算内一次装配成功，2000 N 筛查全部通过。** 下面只看一组持续加力试验，每家一条完整记录。使用同一虚拟工装和中网格 G2，从零正踩，平滑起步后每毫秒加力 200 N，踏面行程上限 300 mm。

|原稿|销孔一侧撕穿|首次确认推杆销脱出|踏板臂断成两段|
|---|---:|---:|---|
|[豆包](results/fracture/reach/cases/doubao-beyondRise.csv)|15.85 kN|16.69 kN|未见|
|[Qwen](results/fracture/reach/cases/qwen-beyondRise.csv)|15.86 kN|16.69 kN|未见|
|[DeepSeek](results/fracture/reach/cases/deepseek-beyondRise.csv)|16.13 kN|16.98 kN|未见|
|[Kimi](results/fracture/reach/cases/kimi-beyondRise.csv)|16.02 kN|16.88 kN|未见|

**销脱出后，原来的传力路径已经断开，踏板臂仍然相连。** 四条记录都没有测到整臂断开力。1 kN 等于 1000 N。[查看这四次的分离证据](results/fracture/reach/PULLOUT.md#持续升力)

**模拟机复核单列。** [网格加密两次](#加密网格后销还会脱出吗)后，豆包、Qwen、Kimi 都仍有脱销记录，DeepSeek 两次都先坏在支架，触发几何停止前未确认脱销。后面的复算沿用原稿，不给模型重做的机会。材料损伤未经实物标定，不能据此给真实车辆判定安全性或预测断裂力。

[**150 秒 4K 一镜到底**](https://github.com/tealigantal/ai-bracket-2000n/releases/download/passage-1/pedal-passage-4k.mp4) · [**手机看 1080p**](https://github.com/tealigantal/ai-bracket-2000n/releases/download/passage-1/pedal-passage-1080p.mp4) · [同步销孔观察台](https://github.com/tealigantal/ai-bracket-2000n/releases/download/passage-1/pedal-passage.html) · [字幕时间轴](https://github.com/tealigantal/ai-bracket-2000n/releases/download/passage-1/pedal-passage.srt)

**从一根销的刻线出发，最后穿过四个销孔。** 压头按相同行程推进，镜头依次跟随四个工位。**00:42** 看 Kimi 的孔边先撕穿，**01:18** 看到 DeepSeek 也出现裂口，**01:36** 四根销都已确认脱开。**01:54** 开始依次飞过四个空出来的孔。全程只有一台连续运动的虚拟相机，24 帧/秒，共 3600 帧。脚力是这组行程控制下的阻力。

[![同一帧里的视频、四套销孔网格、两路力和事件时间](results/fracture/film/passage-video.png)](https://github.com/tealigantal/ai-bracket-2000n/releases/tag/passage-1)

[**离线销孔观察台**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/film/pedal-passage.html) · [四格画面](results/fracture/film/passage-view.png) · [**连续穿孔镜头的 12 张选帧**](results/fracture/film/passage.png) · [3600 帧相机与四组读数](results/fracture/film/passage.csv) · [怎样核对穿孔位置](FRACTURE.md#镜头能从销孔穿过去吗)

用桌面浏览器打开观察台，默认停在第 1871 帧。此时四个销孔都出现单侧裂口，还没有一组能从三维快照确认整根销已经离开。点选任一工位，再点「整销脱开」「看整根销的分离平面」，就能对照销和孔的位置。点「载入连续镜头」选择本地视频，校验后可从「起点」同步播放。

### 看持续加力和预算对照

[**150 秒 4K 七章回放**](https://github.com/tealigantal/ai-bracket-2000n/releases/download/fracture-1/pedal-study-4k.mp4) · [**手机看 1080p**](https://github.com/tealigantal/ai-bracket-2000n/releases/download/fracture-1/pedal-study-1080p.mp4) · [四个分段镜头](https://github.com/tealigantal/ai-bracket-2000n/releases/tag/fracture-1) · [逐帧播放器](https://github.com/tealigantal/ai-bracket-2000n/releases/download/fracture-1/pedal-study.html)

这段试验从一根指针开始。**00:17** 看四套在同一脚力下的差别，**01:36** 跟着 DeepSeek 的推杆销看力怎么传过去，**02:04** 把同一份原稿换个网格再测。前 42 秒和后面的 28 秒各是一条连续镜头。全片分七章，4K 版 3840 × 2160，24 帧/秒。声音为合成演示。

[播放器的仓库副本](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/film/pedal-study.html) · [使用方法和关键帧](FRACTURE.md#逐帧查脚力和破坏位置) · [3600 帧读数表](results/fracture/film/study.csv) · [定格截图](results/fracture/film/monitor.png)

[**下载 1080p 录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/pedal-bench.mp4) · [**离线交互试验台**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/report.html) · [成绩截图](results/summary.png) · [整个仓库 ZIP](https://github.com/tealigantal/ai-bracket-2000n/archive/refs/heads/main.zip)

[脚力与破坏](#多大的脚力能踩断) · [整销脱出时的脚力](#脚力继续增加整根销什么时候脱开) · [五档保压](#脚力保持不变多久会撕穿) · [卸载后剩余位移](#松开脚踏板能回到原位吗) · [14.50 kN 分组](#1450-kn-持续-16-毫秒四套还在传力吗) · [保持力和推杆反力](#脚力还在推杆还能传多少力) · [网格影响](#同一份-deepseek-设计换网格还会撕穿吗) · [推杆销脱开](#继续压销会不会从裂口里跑出来) · [三档网格看失效位置](#同一套踏板哪里先坏了) · [四家设计及预算](#原稿成本与强度对照) · [标准与适用范围](#试验依据及边界)

[920 行时程 CSV](results/history.csv) · [主试验和逐档补测核验](results/audit.json) · [原始题面](brief.txt) · [建模和计价方法](METHOD.md) · [完整复算步骤](REPRODUCE.md)

**2000 N 刚度赛，豆包、Qwen、Kimi 并列第一。** 四家都在 100 点预算内一次装配成功，均通过预先锁定的数值筛查。DeepSeek 最轻，比豆包少约 153 g，但最差踩点的加载位移比豆包多 5.34%。[完整判定](results/ranking.json)按三个踩点的最大挠度比较，距最小值 2% 以内并列。

## 多大的脚力能踩断

**四套都撕穿了推杆销孔的一侧，随后推杆销脱出。到 300 mm 行程上限，四条踏板臂都还连着。** 在中网格、正踩、持续加力这组试验里，孔边单侧撕穿的读数为 **15.85 至 16.13 kN**。第一次能确认整根销已脱开的快照对应 **16.69 至 16.98 kN**。这两组数都不能当作整臂断开力。销脱出后，原来的传力路径已经丢失。

[**在一张图里看四家什么时候撕穿、什么时候脱销**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/limits/chart.html) · [事件和步号](results/fracture/reach/limits/events.csv) · [图上各标记的含义](FRACTURE.md#怎样把四家结果放在同一张图上)

[![持续加力时四套踏板的试验记录，圆点表示首个单元失效，菱形表示孔边单侧撕穿，青色竖条表示开始有持续脱销证据](results/fracture/reach/limits/chart.png)](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/limits/chart.html)

下载网页后可离线打开。点任一行，查看该次试验最先失效的零件、前两帧分离间隙和停止原因。切换到 14.50、14.75 或 15.00 kN 时，横轴改为达到目标脚力后的毫秒数。未确认只描述这次观察的结果。

### 直接加大脚力

[**下载同力三维观察台**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/inspect.html) · [**55 秒 1080p 录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/observe.mp4) · [**各档脚力下的位移和破坏**](results/fracture/ramp/TRIALS.md) · [逐步事件 CSV](results/fracture/ramp/events.csv) · [计算和复核方法](FRACTURE.md#直接加力的独立对照)

从静止状态正踩，平滑起步 12 ms，随后每毫秒加力 200 N。四家分别用 8424 个八节点实体，材料、预算和接口均按交卷记录。模拟的试验机持续跟随踏面运动。1 kN 等于 1000 N。这是一场动态过载试验，没有实车断裂力或安全名次。

|中网格正踩|2000 N 时踏面位移|首个单元失效|孔边单侧撕穿|撕穿时踏面位移|整臂断开力|
|---|---:|---:|---:|---:|---|
|[豆包](results/fracture/ramp/cases/doubao-rise.csv)|0.734 mm|15.64 kN|15.85 kN|76.71 mm|未测到|
|[Qwen](results/fracture/ramp/cases/qwen-rise.csv)|0.737 mm|15.64 kN|15.86 kN|77.03 mm|未测到|
|[DeepSeek](results/fracture/ramp/cases/deepseek-rise.csv)|0.795 mm|16.00 kN|16.13 kN|93.45 mm|未测到|
|[Kimi](results/fracture/ramp/cases/kimi-rise.csv)|0.749 mm|15.86 kN|16.02 kN|66.48 mm|未测到|

最先触发材料损伤的是哪个零件？豆包、Qwen 和 DeepSeek 先在推杆销出现软化，Kimi 先在踏板臂。四套最先退出承载的单元都在踏板臂。**在同一时刻施加约 15.94 kN，豆包和 Qwen 孔边已撕穿，Kimi 局部破坏，DeepSeek 仍在软化。** [第 408 帧起的定格读数](results/fracture/film/prescribed.csv)保留这一时刻。

豆包与 Qwen 的撕穿力实际只差约 2 N。表中保留两位小数用于回查，不能据此分出安全高低。撕穿前一整批次的踏面平均速度已达 9.10 至 10.25 m/s。随后运动继续加速，四套末段动能与内力功之比约 53% 至 107%。数值加载器没有人体速度限制。

![同一脚力、同一视角下的四个销孔。豆包和 Qwen 单侧撕穿，Kimi 局部破坏，DeepSeek 开始软化](results/fracture/film/same-force.png)

在七章回放的播放器中点“只看数据”，跳到「15.94 kN 同力」。四套都承受约 15.94 kN 的脚力，推杆反力却从 **28.89 到 59.98 kN** 不等。把推杆反力平均时长从约 0.96 ms 改为 0.24 ms，豆包的读数从 28.91 降到 5.90 kN。孔边刚撕穿，较长的窗口还包含撕穿前的高反力。[同一时刻的四种读数](FRACTURE.md#定格时推杆反力为什么会随读数设置改变) · [逐帧反力 CSV](results/fracture/film/pushrod.csv)

[同角度 4K 原图](results/fracture/film/same-force.png) · [相机和数据说明](FRACTURE.md#同角度查看-1594-kn) · [可旋转网格效果图](results/fracture/ramp/inspect.png)

下载 HTML 后在浏览器打开。选 500 N、1500 N 或 2 kN 查看踏面位移。选某一家的“孔边撕穿”可定格四个工位，切到“整套总成”看变形。**力和破坏读自积分步，几何在相邻快照之间插值**，不同工位到行程后分别停止。数值模型没有实测标定的断裂参数、真实焊缝、鞋底和车辆止挡。

### 脚力继续增加，整根销什么时候脱开

用同样的升力程序从零重算，把踏面受力斑的行程上限从 160 mm 延长到 300 mm。**下表的脚力是取到分离证据时的读数，脱开可能发生得更早。** 每批约 0.240 ms，约相差 48 N。从这张快照起，到该工位最后一次有效观察，至少两张连续的全厚度记录都能把销和踏板分隔开。四根输出销都没有失效单元。

|设计|销孔单侧撕穿|首次确认整销脱出|该帧踏面位移|该帧间隙下界|整臂断开力|
|---|---:|---:|---:|---:|---:|
|[豆包](results/fracture/reach/cases/doubao-beyondRise.csv)|15.85 kN|16.69 kN|245.17 mm|0.62 mm|未测到|
|[Qwen](results/fracture/reach/cases/qwen-beyondRise.csv)|15.86 kN|16.69 kN|245.60 mm|1.58 mm|未测到|
|[DeepSeek](results/fracture/reach/cases/deepseek-beyondRise.csv)|16.13 kN|16.98 kN|252.55 mm|1.84 mm|未测到|
|[Kimi](results/fracture/reach/cases/kimi-beyondRise.csv)|16.02 kN|16.88 kN|245.22 mm|3.99 mm|未测到|

[![同一施力程序延长到 300 mm。四套都已确认整根销脱出，先到行程上限的工位停在各自末态](results/fracture/ramp/released.png)](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/inspect.html)

在[同力三维观察台](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/inspect.html)里选豆包，点「确认销脱出」。这帧脚力为 16.69 kN，豆包与 Qwen 都已确认脱开，Kimi 和 DeepSeek 的孔边都撕穿了，还没取得整销脱出的证据。再选 DeepSeek 点同一按钮，能看到上图。先到行程上限的工位停在各自的末态，组内显示停下时的脚力。没有模拟真实地板、鞋底或人体速度限制。

[连续分离记录](results/fracture/reach/PULLOUT.md) · [逐批读数与分离平面](results/fracture/reach/planes.csv) · [首段一致性检查](FRACTURE.md#直接加力后推杆销何时脱开)

### 到 15 kN 后保持脚力，销也会脱出吗

**中网格下会。** 同一份答卷分别跑两次，都从零用 81 ms 升到 15 kN。接着一次保持 15 kN，另一次每毫秒再加 200 N。下表两组从达到 15 kN 计时，单位为毫秒。「脱出」记录首次能持续确认整根销脱出的快照。

|设计|继续加力 · 单侧撕穿|继续加力 · 脱出|保持 15 kN · 单侧撕穿|保持 15 kN · 脱出|
|---|---:|---:|---:|---:|
|[豆包](results/fracture/reach/cases/doubao-beyond15.csv)|4.27|8.44|4.83|9.16|
|[Qwen](results/fracture/reach/cases/qwen-beyond15.csv)|4.28|8.44|4.80|9.16|
|[DeepSeek](results/fracture/reach/cases/deepseek-beyond15.csv)|5.66|9.88|7.50|12.04|
|[Kimi](results/fracture/reach/cases/kimi-beyond15.csv)|5.11|9.40|6.12|10.60|

[**下载两组同步观察台**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/pair.html) · [**33 秒录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/compare.mp4) · [逐批脚力、反力、间隙](results/fracture/reach/pair.csv) · [两条轨迹起步是否一致](results/fracture/reach/matched.csv)

[![达到 15 kN 后 8.439 毫秒，上组继续加力到 16.69 kN，豆包、Qwen 的推杆销均可与踏板分隔。下组保持 15 kN，此时没有一根得到确认](results/fracture/reach/compare.png)](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/pair.html)

到第 **8.439 ms**，上排有两根销已确认脱出。下排此时还没有。点「+1 批」三次走到 **9.158 ms**，下排的豆包和 Qwen 也出现了分离平面。点「全部脱出」，能看到另一侧金属仍然相连。页面只用实际保存的批末切面。某工位停止时，读数停在该工位最后一个未超限的批末。

### 加密网格后，销还会脱出吗

**同一份 DeepSeek 原稿，同样保持 15 kN，在同一时刻，推杆反力能差 48 kN。** 看截图下排。约 12.04 毫秒时，G2 的推杆销已脱出，推杆反力接近零。G3 的反力还有 45.05 kN，G4 还有 48.31 kN。三张快照的时刻相差不到 8 微秒。这里量的是推杆上的力，踏面上仍为 15 kN。

[**换网格看最后几毫秒**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/grids/bench.html) · [**49 秒 1080p 同步录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/grids/clock.mp4) · [每一张三维快照的读数](results/fracture/reach/grids/frames.csv) · [时间和间隙怎样核对](FRACTURE.md#同一时刻看不同网格的整根销)

[![上排继续加力，下排保持脚力。同一份 DeepSeek 原稿，各栏使用查询时刻之前或当时的三维快照](results/fracture/reach/grids/bench.png)](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/grids/bench.html)

进入观察台，点「定位脱开」就能跳到该栏首次确认销分离的批末。青线两边分别是销和踏板。点「支架」看安装端，或点「末态」看各组最后一次有效记录。时间从到达 15 kN 起算。不同网格每批的截止时间略有差别，各格列出了快照时刻。

|原稿|G2 加力|G3 加力|G4 加力|G2 保持|G3 保持|G4 保持|
|---|---:|---:|---:|---:|---:|---:|
|豆包|16.69 kN|16.83 kN|16.88 kN|9.16 ms|10.37 ms|11.15 ms|
|Qwen|16.69 kN|16.83 kN|16.88 kN|9.16 ms|10.37 ms|11.15 ms|
|DeepSeek|16.98 kN|未确认|未确认|12.04 ms|未确认|未确认|
|Kimi|16.88 kN|16.93 kN|16.96 kN|10.60 ms|11.08 ms|11.59 ms|

前三列是持续加力时首次有持续脱销证据的脚力，后三列是保持 15 kN 后到同一事件的时间。G2、G3、G4 依次为 8,424、22,608、47,280 个实体。[三档共 24 个工位的撕穿、分离和停止记录](results/fracture/reach/fourth/COMPARISON.md) · [保持脚力时的四种反力读法](results/fracture/reach/grids/hold.csv)

**DeepSeek 在 G3 和 G4 都先坏在支架。** 两侧几乎同时出现失效，右侧只早 1 至 3 个积分步。 持续加力时，首个支架单元分别在 17.39 和 16.92 kN 失效，最后一个有效批末为 17.93 和 17.67 kN。保持 15 kN 时，首次失效分别在 13.68 和 10.58 ms，有效记录止于 17.30 和 14.91 ms。这四次都因踏面受力区到达推杆站位而停止。[两侧支架仍有材料相连](results/fracture/supports/SUPPORTS.md)，剩余强度没有测出。

**再把保持力调低。** 每档从零独立加力，以下读数从达到该档脚力起算。只列[首次有持续整销脱出证据的批末](results/fracture/reach/PULLOUT.md)。

|保持脚力|豆包|Qwen|DeepSeek|Kimi|
|---|---:|---:|---:|---:|
|14.50 kN|18.37 ms|18.61 ms|未见撕穿|未见撕穿|
|14.75 kN|11.61 ms|11.61 ms|未见撕穿|14.01 ms|
|15.00 kN|9.16 ms|9.16 ms|12.04 ms|10.60 ms|

“未见撕穿”的三次记录均已保持满 60 ms。其余工位因触及行程上限而停止。首次确认脱出的时刻可能晚于实际分离，未测试相邻两档之间的脚力。**这里比较的是给定模型的加载历程，不能据此给出连续的临界值或实车安全排名。**

### 看见两个缺口，算不算整条踩断

下面两帧来自同一个连续镜头。**橙色推杆销左边的裂口通到外缘，右边新增的缺口只切进孔壁一部分。** 右图仍有金属把上、下两段连在一起。表面切口呈方块状，是模型把整块小单元移出承载后的形状，与真实金属断口的纹理不同。

[![第 744 帧与 808 帧对照。豆包销孔一侧贯穿，另一侧有缺口但仍相连](results/fracture/film/ligaments.png)](results/fracture/film/ligaments.png)

在七章回放的播放器中选「豆包两处缺口」可跳到第 808 帧。[原始单元编号和两种连通检查](results/fracture/film/ligaments.json) · [相机和网格如何对齐](FRACTURE.md#怎样判读画面中的两个缺口)

### 同一份 DeepSeek 设计，换网格还会撕穿吗

**同一份 DeepSeek 原稿在四档网格里，只有 G2 在 160 mm 以内观察到孔边单侧撕穿。** G1、G3、G4 都出现材料软化，到行程上限还没有单元退出。豆包、Qwen、Kimi 在 G2 至 G4 里都出现撕穿。网格加密改变了撕穿读数。粗网格遇到数值保护的工位保留中止标记。

|孔边单侧撕穿|G1 · 1,848 个实体|G2 · 8,424 个实体|G3 · 22,608 个实体|G4 · 47,280 个实体|
|---|---:|---:|---:|---:|
|豆包|数值中止|[15.85 kN](results/fracture/ramp/cases/doubao-rise.csv)|[16.02 kN](results/fracture/ramp/cases/doubao-fine.csv)|[16.15 kN](results/fracture/ramp/cases/doubao-g4.csv)|
|Qwen|数值中止|[15.86 kN](results/fracture/ramp/cases/qwen-rise.csv)|[16.02 kN](results/fracture/ramp/cases/qwen-fine.csv)|[16.15 kN](results/fracture/ramp/cases/qwen-g4.csv)|
|DeepSeek|[至 16.91 kN 未见](results/fracture/ramp/cases/deepseek-coarse.csv)|[16.13 kN](results/fracture/ramp/cases/deepseek-rise.csv)|[至 17.00 kN 未见](results/fracture/ramp/cases/deepseek-fine.csv)|[至 16.76 kN 未见](results/fracture/ramp/cases/deepseek-g4.csv)|
|Kimi|数值中止|[16.02 kN](results/fracture/ramp/cases/kimi-rise.csv)|[16.11 kN](results/fracture/ramp/cases/kimi-fine.csv)|[16.21 kN](results/fracture/ramp/cases/kimi-g4.csv)|

打开[离线网格对照图](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/columns.html)，选「持续加力」和 DeepSeek，拖到 **16.20 kN**。下图中间的红色带表示这些位置沿厚度的所有单元都已退出，左、右两栏均为 0 个退出。颜色叠在原形上，实际变形请看三维观察台。

![同一份 DeepSeek 原稿在相同的 16.20 kN 脚力下，只有中间一格出现贯穿孔边的退出带](results/fracture/hull/columns-rise.png)

**只看豆包，同一脚 16.08 kN，三档网格有两种结果。** G2 和 G3 已经从孔边撕穿到外缘。G4 只有局部单元失效，图中选中的一列有 8 层，其中 2 层退出。打开上面的对照图，选「持续加力 · G2 至 G4」和豆包可复看。

![豆包承受 16.08 kN 脚力，G2 和 G3 的红色带贯通，G4 只有局部单元退出](results/fracture/hull/columns-rise4.png)

2000 N 时，豆包这三档的踏面位移依次为 **0.734、0.735、0.736 mm**。孔边撕穿时的位移则是 **76.71、84.63、91.67 mm**。两次细化都改变了破坏时刻，小位移接近不能证明断裂结果也收敛。表中「至某脚力未见」只说明到 160 mm 时还没看到孔边撕穿。[第四档各组记录](results/fracture/ramp/TRIALS.md#加密网格-g4)

G1 的三条数值中止记录均因接触搜索保护而停止，整个工位都不参与比较。[中止原因和独立复核](FRACTURE.md#粗网格为什么会停算) · [第四档网格方案](FRACTURE.md#网格加到第四档) · [不同控制方式下的破坏位置](#换网格会改变最先坏的零件吗)

**粗网格另做一次接触搜索复核。** 我们保留原有数值中止的三条升力记录及三条保压记录。另从零开始计算，把可能发生接触的零件对从每 64 步更新一次改为每 16 步一次。每一步仍检查接触，保护阈值、几何、材料和加载历程均保持不变。八次复核都走到 160 mm 行程上限。

|粗网格，16 步更新|持续升力，单侧撕穿|保持 15 kN，单侧撕穿|
|---|---:|---:|
|豆包|[15.91 kN](results/fracture/ramp/cases/doubao-rapidG1.csv)|[5.28 ms](results/fracture/ramp/cases/doubao-pauseG1.csv)|
|Qwen|[15.92 kN](results/fracture/ramp/cases/qwen-rapidG1.csv)|[5.32 ms](results/fracture/ramp/cases/qwen-pauseG1.csv)|
|DeepSeek|[至约 16.90 kN 未见](results/fracture/ramp/cases/deepseek-rapidG1.csv)|[至 10.85 ms 未见](results/fracture/ramp/cases/deepseek-pauseG1.csv)|
|Kimi|[16.11 kN](results/fracture/ramp/cases/kimi-rapidG1.csv)|[7.42 ms](results/fracture/ramp/cases/kimi-pauseG1.csv)|

在网格对照图里选择带「粗网格复核」的试验可以单独查看。DeepSeek 在这两次粗网格复核中都没有单元退出。中网格的销孔撕穿结论在这里仍未复现。

### 2000 N 下位移相近，过载时也会一起撕穿吗

DeepSeek 的四档网格在 **2000 N** 时，踏面位移最大相差不到 **0.005 mm**。升至 **15 kN** 并保持 **9 毫秒** 后，四档都还在运动。G2 的孔边已单侧撕穿，推杆压缩反力只有 **7.49 kN**。另外三档已进入材料软化，均没有单元退出，推杆反力仍在 **40 至 45 kN** 之间。

|网格|2000 N 位移|保持 7.1 ms 推杆反力|保持 9 ms 推杆反力|保持 9 ms 踏面位移|孔边单侧撕穿|到 160 mm 的保持时间|
|---|---:|---:|---:|---:|---|---:|
|[G1](results/fracture/ramp/cases/deepseek-hold15G1.csv)|0.7912 mm|46.63 kN|40.34 kN|123.76 mm|未见|10.87 ms|
|[G2](results/fracture/ramp/cases/deepseek-hold15.csv)|0.7947 mm|54.05 kN|7.49 kN|122.55 mm|7.50 ms|10.04 ms|
|[G3](results/fracture/ramp/cases/deepseek-hold15G3.csv)|0.7956 mm|50.66 kN|44.81 kN|115.76 mm|未见|11.68 ms|
|[G4](results/fracture/ramp/cases/deepseek-hold15G4.csv)|0.7960 mm|43.53 kN|43.58 kN|145.94 mm|未见|9.74 ms|

这里的 15 kN 是踏面上的脚力。推杆靠近转轴，反力可大于脚力。G4 先到了行程上限，故在核对 G4 记录后另选 9 毫秒作共同观察点。原有的 [G1 至 G3 的 10 毫秒截图](results/fracture/hull/columns-keep.png)和读数保留。下图按初始几何排列，颜色显示对应位置有多少层单元退出。在[网格对照图](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/columns.html)选「保持 15 kN · G2 至 G4」，拖到 9 毫秒可复看。

![DeepSeek 在 15 kN 保持 9 毫秒后，G2 在推杆孔边已经撕穿，G3 和 G4 均无失效单元](results/fracture/hull/columns-keep4.png)

[第 9 毫秒的对照数据](results/fracture/ramp/hold_9ms.csv) · [原有七个观察时刻](results/fracture/ramp/hold_grids.csv) · [四家保压对照](results/fracture/ramp/TRIALS.md#15-kn-保压对网格的敏感性) · [更换反力平均时长的结果](FRACTURE.md#保压时怎样区分读数差异和网格差异)

### 两家的先后顺序可信吗

**在直接加力组，把每个计算步从 49.30 ns 缩短至 32.87 ns，豆包和 Qwen 的撕穿顺序就反转了。** 原来豆包约早 2 N，复算后 Qwen 约早 4 N。两次都是每毫秒增加 200 N，四套都在踏面走到 160 mm 前观察到孔边单侧撕穿。下表以牛顿列出事件读数，方便核对这次反转。

|正踩，孔边单侧撕穿|49.30 ns|32.87 ns|变化|
|---|---:|---:|---:|
|[豆包](results/fracture/ramp/cases/doubao-step.csv)|15,854.7 N|15,866.1 N|+11.4 N|
|[Qwen](results/fracture/ramp/cases/qwen-step.csv)|15,856.8 N|15,862.4 N|+5.5 N|
|[DeepSeek](results/fracture/ramp/cases/deepseek-step.csv)|16,132.5 N|16,174.7 N|+42.2 N|
|[Kimi](results/fracture/ramp/cases/kimi-step.csv)|16,022.6 N|16,025.2 N|+2.6 N|

变化按原始值相减后四舍五入，最大约 0.26%。这只是两档时间步的对照，仍须另查网格、加力速度和材料假设的影响。[完整敏感性表](results/fracture/ramp/TRIALS.md#这些力对网格和加力速度有多敏感)

### 脚力保持不变，多久会撕穿

**在五档试验中，豆包和 Qwen 最低在 14.50 kN 观察到孔边单侧撕穿，Kimi 在 14.75 kN，DeepSeek 在 15.00 kN。** 中网格正踩，每档相差 250 N。各档均从零重新施力，达到目标力后开始计时。

|保持脚力|豆包|Qwen|DeepSeek|Kimi|
|---|---:|---:|---:|---:|
|14.00 kN|未见|未见|未见|未见|
|14.25 kN|未见|未见|未见|未见|
|14.50 kN|13.84 ms|14.06 ms|未见|未见|
|14.75 kN|7.08 ms|7.06 ms|未见|9.43 ms|
|15.00 kN|4.83 ms|4.80 ms|7.50 ms|6.12 ms|

“未见”表示保持 60 毫秒内没有观察到单侧撕穿，材料仍可能损伤。相邻两档中间没有实算，表中的数字不能用作连续临界力、安全额定值或整条踏板的断裂力。[各工位的时程和停止原因](results/fracture/ramp/TRIALS.md#不再增加脚力裂口还会继续吗) · [复核接触搜索中止](FRACTURE.md#粗网格为什么会停算)

**换成细网格 G3 后，保持 15 kN 的结果有一处定性变化。** 豆包、Qwen、Kimi 仍能观察到销孔单侧撕穿，分别在保持 5.99、5.97、6.72 ms 后出现。DeepSeek 到保持 11.68 ms 时踏面已走完 160 mm，计算按行程停下。它在约 14.49 kN 时开始软化，停下前未见单元退出。这一组不能填作“保持 60 ms 未断”。

### 14.50 kN 持续 16 毫秒，四套还在传力吗

**在中网格 G2 上保持 14.50 kN，四个推杆的反力分成了两组。** 加载位置、升力速度、材料模型、预算规则和观察时刻相同。此时没有工位到达 160 mm 的行程上限，四根踏板臂仍然连接。反力是模型中沿推杆约束方向的读数，包含杠杆放大和动态效应。

|设计|孔边单侧撕穿时间|保持 16 ms 时踏面位移|此时推杆反力|此时孔边状态|
|---|---:|---:|---:|---|
|[豆包](results/fracture/ramp/cases/doubao-hold14500N.csv)|13.84 ms|135.33 mm|7.46 kN|单侧撕穿|
|[Qwen](results/fracture/ramp/cases/qwen-hold14500N.csv)|14.06 ms|128.02 mm|6.87 kN|单侧撕穿|
|[DeepSeek](results/fracture/ramp/cases/deepseek-hold14500N.csv)|60 ms 内未见|73.75 mm|57.54 kN|已软化|
|[Kimi](results/fracture/ramp/cases/kimi-hold14500N.csv)|60 ms 内未见|51.31 mm|57.93 kN|已软化|

[14.50 kN 对照图](results/fracture/ramp/hold-14500.png) · [各时刻的数值](results/fracture/ramp/hold_windows.csv) · [平均时长对反力的影响](FRACTURE.md#观察时长如何影响判读)

16 ms 是看过数据后挑选的展示时刻。表中反力均取截至 15.975 ms 的四个完整批次，约 0.96 ms。改用一、二、六、八个批次复核，两组差异仍然存在。右偏、换网格、慢加力和延长行程分开计算，不把这一帧当作安全排名。

### 同样是 14.50 kN，多等几毫秒会怎样

**豆包和 Qwen 的销在三档网格里都脱开了，但等候时间相差一倍多。** 在中网格 G2 上，同一脚力保持到第 16 毫秒，两套的销孔都已单侧撕穿。换成 G3 和 G4，第 16 毫秒时两套还没有单元退出，推杆反力都在 57 kN 左右，随后才出现破坏。仅截取第 16 毫秒不足以判断还能传力多久。

|原稿|G2 保持 14.50 kN|G3 保持 14.50 kN|G4 保持 14.50 kN|
|---|---|---|---|
|豆包|18.37 ms 脱销|23.39 ms 脱销|40.17 ms 脱销|
|Qwen|18.61 ms 脱销|23.15 ms 脱销|39.50 ms 脱销|
|DeepSeek|60 ms 无单元退出|24.80 ms 支架局部失效|15.43 ms 支架局部失效|
|Kimi|60 ms 无单元退出|60 ms 无单元退出|60 ms 无单元退出|

DeepSeek 的 G3 和 G4 分别在 28.65 和 20.06 ms 触发几何停止，均未确认销分离。Kimi 的三档都保持满 60 ms，没有单元退出。再多 250 N，Kimi 在 G2、G3 分别于 14.01、14.73 ms 确认脱销。14.75 kN 的 G4 没有启动。无单元退出仍可能已经出现材料软化。这些观测不能确定相邻档之间的真实断裂力。

[**逐档读数和停止条件**](results/fracture/reach/levels/LEVELS.md) · [批次与反力明细](results/fracture/reach/levels/comparison.csv) · [保持力复核方法](FRACTURE.md#加密网格复核两个保持力)

[![相同的 14.50 kN 下，失效部位和出现时刻随网格的变化](results/fracture/reach/limits/hold.png)](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/reach/limits/chart.html)

### 脚力停在 14 kN 和 15 kN，结果一样吗

将 `pedal-study.html` 与七章回放的 4K 或 1080p 影片放在同一目录，保留原文件名，用浏览器打开 HTML。也可选择下方 38 秒节选，或点“只看数据”查全部七章。用左右键逐帧看脚力、位移和破坏状态，点“导出当前帧”保存这张表。

[**38 秒视频，先看四份原稿，再看保压过程**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/film/panels.mp4) · [逐帧对照方法](FRACTURE.md#把镜头与试验逐帧对齐)

[**下载保压位移和推杆反力交互图**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/hold.html) · [界面截图](results/fracture/ramp/hold.png) · [各档保压记录](results/fracture/ramp/TRIALS.md#不再增加脚力裂口还会继续吗)

选 14.50 kN 和「推杆反力」，点下方的「16 ms」查看分组。切到 15 kN，拖到 5.50 ms。此时豆包和 Qwen 已经单侧撕穿，Kimi 出现局部破坏，DeepSeek 已经软化。点某一家的撕穿时间，可把四套踏板对齐到这一瞬间。再切到 14 kN 和“全 60 ms”观察后续位移。

在曲线下方点 **5 ms、7.10 ms、10 ms**，看四家的孔边撕穿状态。保持 15 kN 时，这三个时刻累计出现撕穿的方案数依次是 **2、3、4**。星号表示工位已提前停止，保留末次读数。[七个时刻的 CSV](results/fracture/ramp/hold_windows.csv) · [每个观察时长内见到撕穿的最低已测档位](results/fracture/ramp/TRIALS.md#同样的脚力保持多久会影响结果吗)

**在这组动态试验里，14 kN 保持 60 ms，四套都没撕穿。15 kN 保持不到 8 ms，四套都单侧撕穿。** 到 14 kN 后，加载器没有继续加力，四块踏面都继续移动，所有方案都触发了材料软化。没有单元退出也不能当作完好无损。

|14 kN 保持|达到设定力时的位移|约 60 ms 后的位移|先触发损伤的零件|孔边单侧撕穿|
|---|---:|---:|---|---|
|[豆包](results/fracture/ramp/cases/doubao-hold14.csv)|30.48 mm|56.81 mm|推杆销|未观察到|
|[Qwen](results/fracture/ramp/cases/qwen-hold14.csv)|30.65 mm|58.30 mm|推杆销|未观察到|
|[DeepSeek](results/fracture/ramp/cases/deepseek-hold14.csv)|34.39 mm|58.47 mm|推杆销|未观察到|
|[Kimi](results/fracture/ramp/cases/kimi-hold14.csv)|20.06 mm|38.42 mm|踏板臂|未观察到|

14 kN 组的末段位移取保持到约 59.96 ms 的完整积分批次。下表与上表使用不同试样的数值副本，每次从零开始。保持结果只适用于给定的升力速率和观察时间。[各档结果及未完成记录](results/fracture/ramp/TRIALS.md#不再增加脚力裂口还会继续吗)

持续升力时看到的 15.85 至 16.13 kN 不能当作最低撕穿力。15 kN 组从达到设定力的 81 ms 开始重新计时。

|15 kN 保持|达到设定力时的位移|多久出现局部破坏|多久出现单侧撕穿|多久到达 160 mm|
|---|---:|---:|---:|---:|
|[豆包](results/fracture/ramp/cases/doubao-hold15.csv)|50.01 mm|3.52 ms|4.83 ms|7.48 ms|
|[Qwen](results/fracture/ramp/cases/qwen-hold15.csv)|50.04 mm|3.46 ms|4.80 ms|7.44 ms|
|[DeepSeek](results/fracture/ramp/cases/deepseek-hold15.csv)|57.13 mm|6.44 ms|7.50 ms|10.04 ms|
|[Kimi](results/fracture/ramp/cases/kimi-hold15.csv)|35.46 mm|5.06 ms|6.12 ms|9.04 ms|

[逐批对照](results/fracture/ramp/TRIALS.md#保压前和持续加力组能否重合)核对了四套各自保压前的 337 个完整批次。与持续升力组相比，脚力、位移、能量等 24 列完全一致，支座反力的最大差小于 0.001 N。四套都因达到 160 mm 行程提前结束，整臂仍相连。保压期间仍有动能，不能从这些毫秒数推断材料的长期寿命。

### 脚力还在，推杆还能传多少力

[切换到推杆反力](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/hold.html) · [7.10 ms 定格](results/fracture/ramp/fork.png) · [反力表和不同平均时长](results/fracture/ramp/TRIALS.md#同样保持脚力推杆还有多少反力)

**保持 15 kN 时，四套总成的推杆反力都从接近 60 kN 大幅下降。** 在交互图中将读数切换到「推杆反力」，拖动到 7.10 ms。豆包、Qwen 和 Kimi 已单侧撕穿。DeepSeek 此刻还有较大反力，约 0.40 ms 后也撕穿。

|推杆反力|14 kN 保持 7.10 ms|15 kN 保持 1.50 ms|15 kN 保持 7.10 ms|15 kN 各自末次读数|
|---|---:|---:|---:|---:|
|豆包|57.80 kN|58.58 kN|7.59 kN|6.57 kN|
|Qwen|57.73 kN|58.54 kN|7.24 kN|6.11 kN|
|DeepSeek|58.29 kN|59.20 kN|54.05 kN|8.27 kN|
|Kimi|57.37 kN|58.68 kN|8.62 kN|3.80 kN|

每一档从到达目标脚力开始计时。推杆反力读数使用当时已完成的最后四个积分批次平均，约 0.96 ms。末次读数分别截至保持 7.24 至 9.88 ms。这里的反力来自固定支座，不能直接换算成车轮制动力或制动距离。

### 松开脚，踏板能回到原位吗

**把脚力加到 14 kN，保持 60 毫秒，撤到零后再观察 120 毫秒。四套都没有单元退出，剩余位移却达到 33.14 至 54.15 mm。** 各次都从未受损的数值副本开始。第一次加到 2,000 N 是第 16 ms，过载后降回 2,000 N 是第 196 ms，比较的是同一个受力斑。

[**下载同一脚力的加力和撤力对照图**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/rebound.html) · [**22 秒录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/ramp/rebound.mp4) · [7 档同力读数](results/fracture/ramp/rebound.csv) · [核对方法](FRACTURE.md#同一脚力在加力和撤力时的差别)

|试样|升到 2,000 N|降回 2,000 N|刚撤到零|末 20 ms 均值|末 20 ms 极差|
|---|---:|---:|---:|---:|---:|
|[豆包](results/fracture/ramp/cases/doubao-unload14.csv)|0.734 mm|53.490 mm|52.596 mm|52.370 mm|0.0010 mm|
|[Qwen](results/fracture/ramp/cases/qwen-unload14.csv)|0.737 mm|55.181 mm|54.327 mm|54.149 mm|0.0008 mm|
|[DeepSeek](results/fracture/ramp/cases/deepseek-unload14.csv)|0.795 mm|53.735 mm|52.860 mm|52.726 mm|0.0006 mm|
|[Kimi](results/fracture/ramp/cases/kimi-unload14.csv)|0.749 mm|34.083 mm|33.275 mm|33.144 mm|0.0006 mm|

![同样是 2,000 N，加力和撤力方向的两次踏面位移](results/fracture/ramp/rebound.png)

点选一家突出对应曲线。将脚力改到 0，左标线指起点，右标线指刚撤完力的时刻。阴影内的末 20 ms 位移仍有变化。这些是中网格动态过载后的有限时段观测，不能当作已达到静态平衡的永久变形，也不能直接给出安全排名。

### 加力快慢会改变答案吗

**会。中网格正踩，把升力速率降到四分之一，四套的孔边单侧撕穿力都降低了，降幅为 593 至 763 N。** 三组的 12 ms 平滑起步、受力斑、材料参数、时间步和 160 mm 行程上限相同。下表前三个数字列是撕穿时的脚力，降幅用原始读数相减。

|设计|[200 N/ms](results/fracture/ramp/TRIALS.md#基准速率)|[100 N/ms](results/fracture/ramp/TRIALS.md#速率减半)|[50 N/ms](results/fracture/ramp/TRIALS.md#四分之一速率)|200 降至 50 的差值|50 N/ms 组撕穿时位移|
|---|---:|---:|---:|---:|---:|
|[豆包](results/fracture/ramp/cases/doubao-slower.csv)|15.85 kN|15.52 kN|15.15 kN|706 N|79.68 mm|
|[Qwen](results/fracture/ramp/cases/qwen-slower.csv)|15.86 kN|15.51 kN|15.16 kN|697 N|79.62 mm|
|[DeepSeek](results/fracture/ramp/cases/deepseek-slower.csv)|16.13 kN|15.84 kN|15.54 kN|593 N|93.07 mm|
|[Kimi](results/fracture/ramp/cases/kimi-slower.csv)|16.02 kN|15.53 kN|15.26 kN|763 N|68.15 mm|

豆包和 Qwen 的先后随加力速率两次交换。即使在每毫秒只增加 50 N 的一组，撕穿前最后一个完整批次的踏面平均速度仍约为 6.90 至 8.75 m/s。模型没有实测的材料应变率曲线，差异包含惯性和载荷历程的影响，不能外推到静态踩断力。

### 模拟机能算出彻底断开吗

[**24 秒截面录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/perforated/section.mp4) · [**下载钢板截面对照图**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/perforated/section.html) · [看定格](results/fracture/perforated/section.png)

选孔角半径 2 mm，拖到总伸长 **11.6 mm**。粗网格的钢板已经完全断开，细网格连第一个单元都还没有退出。改为半径 4 mm，拉长 **10.7 mm** 时也会看到这种差异。斜纹表示退出承载的单元原来占了多少截面。

[六次带孔钢板拉伸](results/fracture/RESULTS.md#用公开拉伸试验检验材料假设)都算到了完全分离。用相同的材料假设与[公开的 S355MC 试验](https://doi.org/10.3390/ma13163460)比较，计算的净截面峰值高约 2.3% 至 3.3%，两种孔角的强弱顺序却相反。加密网格后，计算到完全断开所需的伸长量增加约 48% 至 50%。**算出断开过程和能预测实际断裂力是两件事。** 这组试样的误差不能作为踏板的精度。

### 改用压头控制行程

[**四家三维观察台**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/inspect.html) · [**45 秒录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/observe.mp4) · [快照与插值说明](FRACTURE.md#四家同步三维观察台)

**只差一帧，Qwen 的销孔就从内部开到了表面。** 打开[离线播放器](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/film/pedal-study.html)，点“只看数据”和「Qwen 只剩表层」。用左右键查第 2141 至 2143 帧。由孔边通往外缘的 12 个单元依次退出 8 个、10 个、12 个。在中间一帧，两侧表面还连着，中间两层已经失去承载能力。四家用同一条压头行程，脚下阻力不同。

[4K 四分屏定格](results/fracture/film/sync-221.png) · [逐层看第 2142 帧](results/fracture/film/section-2142.png) · [判读方法和四路画面校验](FRACTURE.md#四家同程对比)

下载 HTML 后用浏览器打开。试试选豆包，点“单侧撕穿前”，再点“隐藏推杆销”和“网格”。压头走到 80.08 mm 时，豆包和 Kimi 的孔边已经撕穿，Qwen 尚有一小段金属相连，DeepSeek 还没有单元退出。切回整套总成可以对照变形。

![四套踏板在同一压头行程下的推杆孔，红色表示失效后新露出的材料面](results/fracture/hull/inspect.png)

**同样的总成，为什么这次撕穿时的脚力小了？** 这次试验规定压头走多远，力由压头弹簧压缩量决定。孔边软化后即使压头继续前进，阻力也可能下降。四套总成都先经过接近 15 kN 的峰值，随后孔边单侧撕穿。两种试验中都没有测到整臂断开。

|实体间距对照组|第一次局部破坏前峰值|局部破坏前脚力|单侧撕穿前脚力|单侧撕穿行程|整臂断开力|
|---|---:|---:|---:|---:|---|
|[豆包](results/fracture/hull/cases/doubao-centre-main.csv)|14.81 kN|14.81 kN|10.67 kN|79.8 mm|未测到|
|[Qwen](results/fracture/hull/cases/qwen-centre-main.csv)|14.81 kN|14.81 kN|11.22 kN|80.4 mm|未测到|
|[DeepSeek](results/fracture/hull/cases/deepseek-centre-main.csv)|15.26 kN|15.23 kN|8.81 kN|93.8 mm|未测到|
|[Kimi](results/fracture/hull/cases/kimi-centre-main.csv)|14.93 kN|14.83 kN|4.25 kN|67.5 mm|未测到|

每套总成用 8424 个八节点实体，压头正对踏面中心，沿同一路径持续推进至 160 mm。1 kN 等于 1000 N。脚力用行程后向 1 mm 平均，行程含压头弹簧压缩。初次局部失效后阻力仍有可能回升。以豆包为例，压到一侧撕穿前曾到过 14.85 kN。峰值和撕穿前的力都不能直接当作恒力加载的断裂门槛。

四家在推杆孔处都用了 12 mm 厚、52 mm 高的 S 级钢臂，孔径同为 14.2 mm。它们在主轴、推杆销的材料和支架几何上有差异。[每家的原答卷](entries)与[初始截面估算](fracture/section.py)可以说明为什么峰值彼此接近。

这组计算保留整圈分力，在销轴和踏板金属接近时增加短程斥力。相对原 CalculiX 单向承压测点，8 个 2000 N 对照的位移差为 +0.19% 至 +0.57%。[两根销的独立几何检查](results/fracture/hull/spacing.json)在原定行程内的 176 张快照里均未检出金属穿透。没有逐步之间的连续碰撞证明。材料损伤、断裂能、焊缝和真实车内边界没有实测标定。真实断裂力仍然未知。

[全部工况和中止记录](results/fracture/RESULTS.md) · [四家同程逐帧读数](results/fracture/film/synchronized.csv) · [算法与复算](FRACTURE.md) · [几何对照](results/fracture/hull/checkpoints.json) · [载荷明细](results/fracture/comparison.csv)

### 只改销孔接触的计算方法，裂口还在吗

**DeepSeek 在这两组里的阻力峰值只差约 0.11 kN，孔边有没有撕穿却变了。** 两组都有 8424 个实体，固定材料参数和踏面位置，正踩到压头行程 160 mm。连续镜头展示第一组。表中距离为首次单侧撕穿时的压头行程，力为首次单元退出前的阻力峰值。没有单元退出时用实际观测峰值。

|设计|主算法峰值|主算法单侧撕穿|加密孔壁取样峰值|加密孔壁取样单侧撕穿|
|---|---:|---:|---:|---:|
|豆包|14.81 kN|79.82 mm|14.95 kN|77.01 mm|
|Qwen|14.81 kN|80.37 mm|14.94 kN|76.92 mm|
|DeepSeek|15.26 kN|93.80 mm|15.37 kN|软化，未见单元退出|
|Kimi|14.93 kN|67.45 mm|14.98 kN|66.54 mm|

第一组按整圈分配接触力，并检查相邻实体之间的距离。第二组在孔壁上使用 864 个位置计算接触，再把压力传回原网格节点。第二组 170 张保存的快照里，两根销与踏板金属都得到正的间距下界。两组都没测到整臂断开力。**无法靠峰值接近来确认真实破坏方式。**

[主算法记录](results/fracture/hull/summary.json) · [加密取样记录](results/fracture/dense/summary.json) · [间距计算](FRACTURE.md#如何核对加密取样的销轴间距)

### 材料参数能把结果改变多少

**几何和选材都不变，换一组材料参数，DeepSeek 就从孔边撕穿变成走完行程也没有单元退出。** 这里用压头推进行程的台架。每格前一个数是脚下阻力峰值，单位 kN，后一个数是孔边单侧撕穿时压头走过的距离，单位 mm。

|材料假设|豆包|Qwen|DeepSeek|Kimi|
|---|---:|---:|---:|---:|
|较早损伤|14.32 / 50.30|14.34 / 50.34|14.39 / 59.64|14.38 / 40.19|
|原假设|14.81 / 79.82|14.81 / 80.37|15.26 / 93.80|14.93 / 67.45|
|较晚损伤|15.33 / 109.61|15.31 / 110.19|15.49 / 无单元退出|15.34 / 95.05|
|低硬化|13.21 / 70.71|13.23 / 70.68|13.30 / 75.93|13.31 / 56.09|
|高硬化|16.89 / 94.50|16.89 / 95.79|16.10 / 无单元退出|17.05 / 90.88|

同一设计的材料参数变化足以盖过方案之间的微小差距。例如豆包的阻力峰值从低硬化时的 13.21 kN 变到高硬化时的 16.89 kN。峰值按首次单元退出之前的 1 mm 平均阻力取最大值，无单元退出时取本次观测最大值。20 次都走到 160 mm，均未发生整臂分离。

较早和较晚两组一起改变损伤起始应变与临界位移。低、高硬化只改屈服后的强度增量与末段斜率。S 和 Q 各自的初始屈服值不变。四组扰动是人为选择的对照，不能当成材料实测区间或换料建议。

[打开五条曲线的截图](results/fracture/metal.png) · [全部试验记录](results/fracture/RESULTS.md#哪些结果对计算条件敏感) · [参数和出处](FRACTURE.md#材料假设)

下载[承载曲线对比页](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/forces.html)，选择「同一设计看材料」「DeepSeek」「正踩 · 160 mm」「实体间距对照」，可查看同一行程下的阻力或推杆反力。

### 只改推进速度或计算步长，还能看出谁先撕穿吗

中网格正踩，每次都从静止开始。“速度减半”组只把压头匀速段从 2 m/s 改成 1 m/s。“时间步缩短三分之一”组恢复原速度，把模拟中每次更新的时间间隔从 49.30 ns 缩到 32.87 ns。比较的是孔边单侧撕穿时的压头行程。

|设计|基准|速度减半|时间步缩短三分之一|缩步后破坏前峰值变化|
|---|---:|---:|---:|---:|
|豆包|79.82 mm|[82.33 mm](results/fracture/hull/cases/doubao-centre-half_speed.json)|[78.21 mm](results/fracture/hull/cases/doubao-centre-small_step.json)|+0.43%|
|Qwen|80.37 mm|[83.40 mm](results/fracture/hull/cases/qwen-centre-half_speed.json)|[78.21 mm](results/fracture/hull/cases/qwen-centre-small_step.json)|+0.34%|
|DeepSeek|93.80 mm|[95.49 mm](results/fracture/hull/cases/deepseek-centre-half_speed.json)|[92.85 mm](results/fracture/hull/cases/deepseek-centre-small_step.json)|+0.10%|
|Kimi|67.45 mm|[69.51 mm](results/fracture/hull/cases/kimi-centre-half_speed.json)|[66.44 mm](results/fracture/hull/cases/kimi-centre-small_step.json)|+0.20%|

**豆包和 Qwen 在四分屏里看得出先后，换时间步就几乎同时。** 基准下豆包先撕穿，差约 0.55 mm。缩短时间步后变成 Qwen 略早，差约 0.005 mm。两次结果都支持发生了单侧撕穿，无法稳定区分两家的先后。仅两档时间步也不足以证明收敛。

四套都在减速时较晚撕穿，在缩短时间步时较早撕穿。峰值变化按首个单元退出前、回看 1 mm 的最大平均阻力计算。两组到 160 mm 都没看到整臂分成两段。[各工况和停止原因](results/fracture/RESULTS.md#哪些结果对计算条件敏感)

### 换网格会改变最先坏的零件吗

[**下载销孔网格图，逐层查看**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/columns.html) · [**18 秒录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/columns.mp4) · [图例和复算](FRACTURE.md#沿厚度看退出的单元)

**会。以 DeepSeek 为例，粗网格先坏在推杆销，中网格先坏在踏板臂，细网格到 160 mm 仍没有单元退出。** 这三次正踩用同一份答卷和材料。网格决定把同一块金属拆成多少个小体积来计算。例如，12 mm 厚的踏板臂，粗、中、细网格分别沿厚度分 2、4、6 层。

![DeepSeek 在 94 mm 时，粗网格有 8 个退出单元，中网格有 12 个，细网格为 0](results/fracture/hull/columns.png)

在图里选 DeepSeek，将压头行程放到 **94 mm**。左边的斜纹在推杆销内，中间的红色单元从孔边连到外缘，右边还没有单元退出。点选四边形可逐层看原始单元编号和退出时刻。图上只标失效位置，撕穿另按三维连通性判断。

下表比较**销孔单侧撕穿时的压头行程**。每次都推进至 160 mm，均未见踏板臂断成两段。

|同一套装配|粗网格，1848 个实体|中网格，8424 个实体|细网格，22608 个实体|
|---|---:|---:|---:|
|豆包|68.25 mm|79.82 mm|87.91 mm|
|Qwen|68.21 mm|80.37 mm|88.18 mm|
|DeepSeek|销内局部破坏|93.80 mm|未见单元退出|
|Kimi|63.26 mm|67.45 mm|72.91 mm|

[DeepSeek 粗网格](results/fracture/hull/cases/deepseek-centre-coarse.json)到终点有 16 个单元退出，都位于销内。三种网格在局部破坏前或未破坏时观测到的最大阻力分别为 14.28、15.26、15.01 kN。**载荷峰值接近，破坏位置和发生行程仍会变，不能用这组结果排安全名次。**

还可以下载[承载曲线对比页](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/forces.html)，选「同一设计看网格」、DeepSeek 和「实体间距对照」。切换脚下阻力和推杆反力，查看[同一行程下的三条曲线](results/fracture/mesh.png)。

### 右偏 35 mm，加载器还能跟住踏面吗

[**正踩与偏踩并排看**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/lateral/paired.html) · [**32 秒四家录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/lateral/paired.mp4) · [加载区倾角和侧移](results/fracture/hull/lateral/measurements.csv) · [核验步骤](FRACTURE.md#踏面偏转到什么角度)

![正踩单侧撕穿，右偏还在传力，但受力区局部已接近侧转](results/fracture/hull/lateral/paired.png)

打开下载的 HTML，选 Kimi，按「初始」和「播放」。黄色是加载区。看右边的指针，到压头行程 160 mm 时，最近一个完整批次记录到 **89.43°** 的局部倾角，加载区在原先右偏 35 mm 的基础上又侧移了 **50.71 mm**。左右两次从不同的未受损数值副本开始。

实体间距对照、中网格、压头推进至 160 mm。四套都在踏板臂先出现软化，到行程上限均没有单元退出。下表的角度取受力区各小面法线与加载方向的最大夹角，90° 表示该面已转到与加载方向平行。

|右偏踩|首次软化时行程|最高平均阻力|最大局部倾角|整臂断开力|
|---|---:|---:|---:|---|
|[豆包](results/fracture/hull/cases/doubao-right-main.json)|21.55 mm|11.56 kN|81.93°|未测到|
|[Qwen](results/fracture/hull/cases/qwen-right-main.json)|20.96 mm|11.57 kN|82.35°|未测到|
|[DeepSeek](results/fracture/hull/cases/deepseek-right-main.json)|18.36 mm|12.62 kN|87.67°|未测到|
|[Kimi](results/fracture/hull/cases/kimi-right-main.json)|17.78 mm|13.09 kN|89.43°|未测到|

**不能由此判断偏踩更安全。** 最高阻力取回看 1 mm 的平均值，局部倾角取 5 至 160 mm 内完整批次的记录。越到后面踏板越偏，数值加载器仍追踪同一块金属，并沿原方向施力。模型中没有鞋底滑移、车身限位或压头与踏面脱离的真实几何条件。[不同接触模型的右偏对照](results/fracture/RESULTS.md#右偏-35-mm)

#### 直接加力时，哪个条件先让计算停下来

改为每毫秒增加 200 N 的直接加力台架，仍右偏 35 mm。**四套都触发踏面背转保护，末次有效观察时均已局部软化，均无单元退出。** 数值加载器一直沿原方向加力。受力斑中最倾斜的一小片金属已经接近侧对加载器。

|右偏直接加力|末次有效脚力|踏面位移|受力斑最大局部倾角|已触发软化的单元数|终止记录|
|---|---:|---:|---:|---:|---|
|[豆包](results/fracture/ramp/cases/doubao-right.csv)|13.71 kN|157.90 mm|89.24°|232|踏面背转|
|[Qwen](results/fracture/ramp/cases/qwen-right.csv)|13.76 kN|158.75 mm|89.85°|250|踏面背转|
|[DeepSeek](results/fracture/ramp/cases/deepseek-right.csv)|13.95 kN|145.23 mm|89.87°|12|踏面背转|
|[Kimi](results/fracture/ramp/cases/kimi-right.csv)|13.95 kN|141.54 mm|89.67°|7|踏面背转|

背转指受力斑至少一个面片的法向与原法向夹角达到 90°。方向每约 0.24 ms 检查一次，上表取首次触发前一个完整批末。[原始末批也保留](results/fracture/ramp/TRIALS.md#右偏-35-mm)。豆包和 Qwen 在触发背转的同一批里还越过 160 mm，现有采样无法判定二者先后。表内脚力只说明观察到哪里，未测到有效接触下的偏踩撕穿力。

### 继续压，销会不会从裂口里跑出来

[各网格与速度下的脱开证据](results/fracture/hull/extended/pin-travel/PIN.md) · [延长段全部快照的判据和读数](results/fracture/hull/extended/pin-travel/frames.csv) · [如何确定脱开](FRACTURE.md#换网格或速度还能确认推杆销脱开吗)

**在中网格、压头每毫秒推进 2 mm 的这一组里，四根推杆销都脱开了。** 将同一条正踩路径延长到约 300 mm，先逐步核对前 160 mm 的脚力、位移及失效记录。下表列的是第一次找到分离平面的快照，实际脱开可能更早。之后每张快照都能证明整根推杆销与踏板分开。踏板臂仍连成一件，传到推杆的反力已经很小。

|实体间距对照|首次确认销臂分开的行程|末帧间距下界|150 至 160 mm 推杆反力|290 至 300 mm 推杆反力|
|---|---:|---:|---:|---:|
|[豆包](results/fracture/hull/extended/cases/doubao-centre-main.csv)|243.1 mm|21.38 mm|6.00 kN|3.2 N|
|[Qwen](results/fracture/hull/extended/cases/qwen-centre-main.csv)|242.2 mm|22.20 mm|5.89 kN|7.3 N|
|[DeepSeek](results/fracture/hull/extended/cases/deepseek-centre-main.csv)|247.9 mm|20.84 mm|6.47 kN|21.6 N|
|[Kimi](results/fracture/hull/extended/cases/kimi-centre-main.csv)|229.2 mm|26.13 mm|4.29 kN|6.6 N|

[推杆反力](results/fracture/transmission.csv)取每 0.1 mm 的区间平均值的绝对值，再按 10 mm 平均。包含延长段的 [311 张快照](results/fracture/hull/spacing.json)都能逐对确认两根销轴与踏板实体存在正间距。另用[整根销的分离平面](results/fracture/hull/extended/separation.json)判断销是否完全脱出。这里没有车内地板或限位件，约 300 mm 只为看清模型后续运动。

**把压头速度减半，四根销还能脱开吗？** 中网格按每毫秒 1 mm 再跑一次。四套都找到从某张快照起、连续到终点的分离证据，另一侧金属仍然连接。下表按压头行程对照，单位 mm。

|设计|首次确认脱开，2 mm/ms|首次确认脱开，1 mm/ms|半速组末 10 mm 推杆反力|
|---|---:|---:|---:|
|[豆包](results/fracture/hull/extended/pin-travel/doubao-centre-half_speed.json)|243.129|244.788|0.3 N|
|[Qwen](results/fracture/hull/extended/pin-travel/qwen-centre-half_speed.json)|242.170|244.384|0.3 N|
|[DeepSeek](results/fracture/hull/extended/pin-travel/deepseek-centre-half_speed.json)|247.925|253.673|1.7 N|
|[Kimi](results/fracture/hull/extended/pin-travel/kimi-centre-half_speed.json)|229.222|233.076|0.5 N|

两组的快照通常相隔约 4 mm，单元退出时会加存。表中行程沿用逐帧文件的小数位以便定位记录，两组相差几毫米不能直接解释为真实脱开时刻的先后。反力为末 10 mm 内各小区间反力绝对值的均值。每毫秒 1 mm 仍是动态试验。

### 同一套踏板，哪里先坏了

**DeepSeek 的原稿没动，三档网格先坏的却是三个不同的零件。** 在压头每毫秒推进 2 mm 这组试验中，粗网格最先失效的单元藏在推杆销内部，中网格从踏板臂的销孔一侧撕穿，细网格先在支架根部失效。其余三份答卷在这三档里都确认了整销脱开。[16 个工位的分离判定和停止原因](results/fracture/hull/extended/pin-travel/PIN.md)

[**48 秒三档网格录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/extended/comparison/inspection.mp4) · [**下载三档网格联动观察台**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/extended/comparison/inspect.html) · [四份原稿的 8412 行读数](results/fracture/hull/extended/comparison/values.csv) · [三维数据及复核方法](FRACTURE.md#同一压头位置的三档网格对照)

[![DeepSeek 的同一份原稿，压头行程都是 230 mm。中间一栏孔边已经撕穿，左右两栏孔边未撕穿](results/fracture/hull/extended/comparison/comparison.png)](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/hull/extended/comparison/inspect.html)

|DeepSeek|首个失效单元所在零件|首个失效时压头行程|压头到 230 mm 时踏面阻力|此时推杆压缩反力|
|---|---|---:|---:|---:|
|[G1 粗网格](results/fracture/hull/extended/cases/deepseek-centre-coarse.csv)|推杆销|74.77 mm|9.05 kN|34.13 kN|
|[G2 中网格](results/fracture/hull/extended/cases/deepseek-centre-main.csv)|踏板臂|88.86 mm|0.00 kN|约 0 kN|
|[G3 细网格](results/fracture/hull/extended/cases/deepseek-centre-fine.csv)|左支架|186.16 mm|14.67 kN|52.79 kN|

在观察台点「只看首个失效件」再点「原位标红」，能看到[销轴内部失效的单元](results/fracture/hull/extended/comparison/interior.png)。**230 mm 是看完试验后选的共同观察点。** 两路力取 229 至 230 mm 的均值。踏面会与压头短暂分开，即使阻力已经降到零，也不能据此宣布销已脱开。中网格到 247.93 mm 才有持续分离证据。

粗、细网格在压头走到 237.95、238.18 mm 时，受力区到达推杆站位，按预设条件停止。到停算前都没有确认单侧撕穿、整销脱开或整臂断开。支架已出现局部破坏，无法由此判断还能制动。

**支架根部有损伤，支架整块掉了吗？** 从左右安装面分别查到转轴孔，即便要求沿途每两个单元共享一个完整面，DeepSeek 粗、细网格的两块支架仍各有材料相连。两档都在每侧固定端失去一格，粗网格一格占原始安装面积的 1/4，细网格一格只占 1/24。这也说明失效单元数不能拿来排强弱。[支架逐侧核对](results/fracture/supports/SUPPORTS.md) · [如何判断仍相连](FRACTURE.md#从安装面查到转轴孔)

## 早期整圈分力对照及接触误差

[**读完整工况表**](results/fracture/RESULTS.md) · [**下载承载曲线对比页**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/forces.html)　保存后用浏览器打开。拖动压头行程查看同一位置的脚力和推杆反力。选中名称可以单独突出一条曲线。切换比较对象，可查看同一设计在不同接触算法下的结果。

[**查看 63 秒延长试验录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/extended/extended.mp4) · [**下载交互回放**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/extended/extension.html) · [空间间隔核验](results/fracture/extended/clearance.json)

![豆包的正踩延长计算，绿色虚线将推杆销与踏板臂隔开](results/fracture/extended/extended.png)

**四家的完整断裂力都没有测到。** 在三维中网格、整圈分力、参考材料假设下，正踩的阻力峰值约 15 kN。四组都是推杆孔通到一侧外缘的金属被撕开，另一侧仍然相连。到 160 mm 原定行程后，在模型中继续压至约 300 mm，推杆销均已与踏板臂彻底分开。[推杆反力](results/fracture/transmission.csv)在 150 至 160 mm 这一段平均还有 3.59 至 6.42 kN，延长到 290 至 300 mm 时只剩约 7 至 21 N。这里的脱开是极端几何下的数值结果，无法推断量产车的踩断力。

|整圈分力模型|破坏前脚力峰值|首处破坏前脚力|单侧撕穿行程|首次能明确隔开销与臂的快照|末帧间距下界|
|---|---:|---:|---:|---:|---:|
|[豆包](results/fracture/extended/cases/doubao-centre-main.csv)|14.83 kN|14.72 kN|77.2 mm|235.5 mm|24.33 mm|
|[Qwen](results/fracture/extended/cases/qwen-centre-main.csv)|14.83 kN|14.71 kN|77.2 mm|230.2 mm|25.07 mm|
|[DeepSeek](results/fracture/extended/cases/deepseek-centre-main.csv)|15.18 kN|15.03 kN|89.9 mm|245.5 mm|21.42 mm|
|[Kimi](results/fracture/extended/cases/kimi-centre-main.csv)|14.88 kN|14.67 kN|66.0 mm|229.2 mm|24.86 mm|

脚力读数按压头行程向后平均 1 mm。第一次删除单元、单侧撕穿、销轴脱开是三个不同事件。表中的快照行程仅能证明当时已经脱开。延长计算保留相同的前 160 mm，未建模座舱止挡、真实鞋底及裂面再接触。[全厚度几何复核](results/fracture/extended/interference.json)发现豆包和 Qwen 的局部单元凸包重叠指标最大约 0.49 mm。[单元内部检查](results/fracture/inclusion.json)还确认了部分帧存在局部穿透。例如豆包、Qwen 的首个确认穿透快照都在压头行程 16.8 mm，早于各自的阻力峰值。末帧分离不能抵消此前的接触误差。另测的[三维面搜索](results/fracture/surface/proof.json)在 2000 N 下相对参照计算的位移偏差为 +2.51% 到 +4.17%，超出原来的 2% 对照范围。接触方式会影响结果，不同网格也未必都会开裂。不能根据表中小数判断安全名次。[方法及局限](FRACTURE.md) · [所有工况对照](results/fracture/comparison.csv)

### 初版接触模型与偏踩

[**下载断裂试验 1080p 录屏**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/record.mp4) · [**下载离线交互回放**](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/replay.html) · [右偏 35 mm 截图](results/fracture/offset.png)

![推杆销孔一侧撕穿的计算剖面及脚力曲线](results/fracture/centre.png)

**目前没有测到四家踏板完整断开的力。中网格正踩时，首次局部破坏前的最大脚力约 15 kN。** 四套踏板在这一组假设下都从推杆销孔撕穿到一侧外缘，另一侧仍有金属相连。表内力是压头作用在踏面的力，按压头行程后向 1 mm 平均。单侧撕穿后继续压入，10 mm 区间平均承载力均下降到各自峰值的一半以下。

|中网格正踩|初始损伤部件|首次局部破坏前峰值|首次局部破坏前脚力|单侧撕穿时压头行程|
|---|---|---:|---:|---:|
|[豆包](results/fracture/cases/doubao-centre-main.csv)|推杆销|14.86 kN|14.76 kN|78.3 mm|
|[Qwen](results/fracture/cases/qwen-centre-main.csv)|推杆销|14.86 kN|14.76 kN|77.5 mm|
|[DeepSeek](results/fracture/cases/deepseek-centre-main.csv)|踏板臂|15.18 kN|15.03 kN|89.9 mm|
|[Kimi](results/fracture/cases/kimi-centre-main.csv)|踏板臂|14.88 kN|14.67 kN|66.0 mm|

表内为与录屏对应的初版算法，保留两位小数便于复核，不能据此评出安全名次。压头行程含弹簧压缩量，踏面实际变形另记。真实断裂力未知，零件材料、工艺及接头没有实测标定。

**细化网格后，开裂结果并不一致。** 初版正踩，Kimi 仍出现单侧撕穿，DeepSeek 在 160 mm 内没有单元退出，豆包和 Qwen 因轴心附近网格畸变在约 59 mm 中止。改用[整圈分力模型](results/fracture/ring/summary.json)复核，中网格正踩四家的破坏前峰值依次为 14.83、14.83、15.18、14.88 kN。整圈分力细网格下，豆包、Qwen、Kimi 分别在压头行程 84.8、84.6、72.1 mm 时单侧撕穿。DeepSeek 到 160 mm 仍未出现单元退出，观测到的最大脚力为 15.01 kN。两种模型的峰值接近，不足以证明裂口稳定复现。

**初版轴心算法右偏 35 mm 时，四家都没有可靠的断裂力。** 豆包和 Qwen 推杆销局部网格发生严重畸变，计算中止，失效标记不能视为销轴断裂。DeepSeek 和 Kimi 走完 160 mm 压头行程，出现软化但没有单元退出承载，末段踏面已近乎侧转。带实体间距约束的右偏复算中，豆包和 Qwen 也走完了 160 mm。数值中止的记录单独保留。

[断裂附加试验方法](FRACTURE.md) · [逐案对照表](results/fracture/comparison.csv) · [论文试样回算](results/fracture/gauges.json) · [事件和峰值](results/fracture/summary.json) · [时程与单元记录](results/fracture/cases) · [低载荷和单元校验](results/fracture/validation.json) · [拉断验证](results/fracture/notch.json)

## 原刚度赛

**原试验能判断是否踩断吗？** 不能。原试验能区分加载变形、局部塑性与卸载残余。在中网格、理想轴套假设下，逐档正踩至 5000 N 四家均未检出塑性，右偏 35 mm 后四家均出现了局部塑性。改成只压不拉的销孔接触后，单次正踩也有方案检出局部塑性。5000 N 不能当成踏板的安全上限或断裂力。

|原始记录|成本点|净金属 kg|中心 mm|左偏 35 mm|右偏 35 mm|距最小值|
|---|---:|---:|---:|---:|---:|---:|
|[豆包](results/doubao)|99.74|2.373|0.7031|1.1172|1.1172|0.00%|
|[Qwen](results/qwen)|99.29|2.351|0.7044|1.1185|1.1185|0.12%|
|[Kimi](results/kimi)|99.49|2.317|0.7170|1.1312|1.1312|1.26%|
|[DeepSeek](results/deepseek)|99.18|2.221|0.7625|1.1768|1.1768|5.34%|

表中读数取踩点相对同位置 15 N 预载的法向位移。四家左右偏踩相同，偏踩比正踩多约 0.41 mm。**脚力同为 2000 N，踩偏 35 mm 额外产生 70 N·m 的扭矩**。这与单独施加 15 N·m 纯扭矩的工况不同。12 组中网格计算的推杆反力幅值均约为 8000 N，卸载再加同样预载后与原预载位置的差值均为 0 mm，未检出塑性。

三档网格指用 1848、8424、22608 个小实体近似同一套几何。中、细网格在 2000 N 下的线弹性位移相对差，正踩为 0.206% 至 0.232%，右偏为 0.736% 至 0.779%。刚度读数比局部塑性峰值稳定。

四家共 80 个主算例、680 个主试验输出时刻。计入右偏逐档过载与显式换向保载复核后，[时程表](results/history.csv)共 96 条载荷历史、920 行数据。每行 `source` 指向 `results` 下的原始文件。[离线核验](audit.py)重建输入，核对测点、受力、反力、加载时序、108 帧表面场数据和排名。主算例最大归一化平衡误差约为 3.84 × 10⁻⁷。间隙试算和 5000 N 单次加载对照另存，不混入这 920 行。

![四套踏板与各自的支架厚度、销轴材料、净金属质量和核价](results/overview.png)

### 观看和操作

录屏为 3 分 19 秒、1920 × 1080、25 帧每秒的无声 MP4，内含 [16 个章节](results/chapters.txt)。画面直接录自离线网页，展示 CalculiX 和独立弹性计算的已存结果。屏幕回放时间与试验加载时间分开。视频没有模拟实车或断裂画面。

|视频位置|内容|视频位置|内容|
|---|---|---|---|
|00:07|试验标准与校验件|01:44|正踩、偏踩逐档过载|
|00:25|1500 N 加卸载五次|02:02|四套总成的局部塑性位置|
|00:33|豆包|02:26|推杆销升级对照|
|00:47|Qwen|02:35|网格细化|
|01:00|DeepSeek|02:44|单次 5000 N 接触复核|
|01:13|Kimi|02:58|最高规格与接触刚度|
|01:26|节点位移和销孔间隙|03:08|最终刚度成绩与断裂判断边界|

将试验台链接另存为 `report.html` 后用浏览器打开，或解压整个仓库后打开 `results/report.html`。GitHub 在线预览可能会显示源码。可以旋转、分解六件总成，切换踩点、显示节点位移、比较材料和三档网格，也可以点击“依次回放”。在“过载复核”中点“复核最高规格”，可以看同一根销在不同接触条件下的读数。

[查看 2000 N 右偏的节点位移，放大 30 倍](results/deflection.png) · [查看 5000 N 右偏的推杆销塑性应变](results/offset.png) · [五套总成的接触复核](results/peak.png) · [最高规格对照](results/premium.png) · [下载四套三维数据](results/geometry)

这一轮从踏面一直测到车身安装处。此前的单片支架试验、视频、成绩及算例已从当前版本移出，保留 Git 历史供查证。旧榜不能用来推断总成表现。

## 发题前锁定的比赛规则

[四家相同题面](brief.txt) · [冻结文件摘要](protocol.json) · [计价与机构](METHOD.md) · [自动判定](scoring.py) · [台架验证](results/checks/verified.json)

每套限 100 个虚拟成本点。先检查预算、装配和以下门槛。通过数值筛查后，取中网格 2000 N 正踩、左偏、右偏三处相对各自 15 N 预载的最大受载挠度，越小越好。与最好值相差不超过 2% 的并列。这个排序只比较给定条件下的刚度。省钱、轻量化和过载演示都不加分。允许无人入围。

预算按单套核算，固定 20 点包含加工、装配和质检，剩余 80 点用于按毛坯体积和出材率折算材料。常规参考件 81.29 点，允许用剩余 18.71 点加厚或升级材料。目录全部组合中 65.18% 符合预算。计价只用于统一比较设计取舍，没有真实采购报价。

**为什么定 100 点？** [按目录穷举计价](results/budget.json)，80 点连常规参考件都买不起。120 点则能直接选最大尺寸的全普通钢件。100 点既能容纳 91.08 点的高强钢臂参考方案，又让加厚支架与升级销轴之间有真实取舍。以下只计算预算能覆盖的参数组合比例，不代表装配、强度或生产良率。

|单套预算点|80|90|95|**100**|105|110|120|
|---|---:|---:|---:|---:|---:|---:|---:|
|目录中符合预算的比例|20.55%|42.96%|54.44%|**65.18%**|74.70%|82.60%|93.10%|

|项目|虚拟加载及测点|判读|
|---|---|---|
|预动作|±9° 五次往返，检查共同空间和连杆输出|刚体几何，不模拟磨合|
|换向|纵向和侧向分别 +20 N、卸载、−20 N，两端各保持 5 s|两端差值分别 ≤2、4 mm|
|刚度|中心预载 15 N，500 N 保持 5 s，卸载，共 5 次|第五次受载相对预载位移 ≤5 mm，500 N 为题设档，未核得表 1|
|强度对照|中心预载 15 N，1500 N 保持 5 s 后卸载，共 5 次|末次卸载相对预载零点绝对值 ≤5 mm，另报重加 15 N 的同力残余|
|抗扭|沿踏面与臂的连接线施加正、反 15 N·m|只观察变形，焊缝和裂纹未验证|
|加严挑战|中心、左偏 35 mm、右偏 35 mm 各自独立预载、2000 N 保持 5 s、卸载|每处卸载读数沿用 5 mm 作为比赛线|
|附加观察|中心 2000 至 5000 N 每 500 N 一档，逐档卸载并继承塑性历史|不计名次，不推断断裂力|

**收稿后增加的探索性对照**　初看 2000 N 线弹性结果，偏踩提高了踏板臂、推杆销局部应力。为检查这个现象，四家各自追加一组[右偏 35 mm 逐档过载](offset.py)，使用同一套 2000 至 5000 N 正踩过载时程，在新初始状态开始。另存粗、中、细三档记录。逐档报告最大等效塑性应变、零力位移和最早观察到局部塑性的离散档位。超过 0.00000001 作为塑性读数检出线。该组未写入原题，不参与排名，不修改原稿或主试验。

主比较要求粗、中两档的门槛结论一致。中细两档线弹性位移差除以细网格位移，正踩须小于 2%，右偏须小于 3%。合力、合矩误差按每组满载力和 300 mm 力臂归一化，须小于 0.1%。理论杠杆反力、左右镜像及独立弹性解均要复核。主试验踏面测点法向位移超过 15 mm、最大等效塑性应变超过 0.10 或求解失败均标为待核。这些是模型适用范围和质量控制规则。

首轮请求仅含模型、同一题面和流式开关。只有服务商以长度原因结束且正文全空，才可按原题使用官方最高输出参数重取一次。仅实物几何干涉允许改对应的尺寸，锁住其他参数。所有已装配答卷在力学计算前锁定。无强度、成本、格式返修或挑选性重抽。参赛 API 消费与零件预算互相独立。

### 收稿通信记录

Qwen [首次流](entries/transport/qwen.json)在 12:13:44 UTC 结束，收到模型标识，未收到可见正文或终止原因。为此在收稿时新增了[通信恢复脚本](reconnect.py)，只处理已关闭、无任何正文、缺失正常终止的连接。先排他保存原记录，再调用冻结的收稿程序，同题同参数重连一次。重连收到唯一完整方案。没有增加长度额度。正常交卷、部分正文、拒答、超支或强度问题均不触发重连。

## 原稿、成本与强度对照

![相同相机比例下的四套总成、预算和正踩位移](results/fracture/film/designs.png)

[查看 4K 原图](results/fracture/film/designs.png) · [几何和读数来源](FRACTURE.md#四份原稿的同视角对照)

图中 500、1500 和 2000 N 的踏面位移取自直接加力试验。原始刚度赛的成绩按独立的静力筛查计算。

四家均已锁稿并通过装配，无返修。全部选择 12 mm 普通钢臂、8 mm 普通钢面板和直径 14 mm 的推杆销。S 指 355 级普通钢，Q 指 750 级调质钢。两种钢的弹性模量在模型中都取 210 GPa，换用 Q 主要提高屈服门槛。计价时同直径 14 mm 的 Q 推杆销比 S 多 1.41 点。

|官方原稿|返回模型|单片支架厚度|枢轴销|推杆销|每套成本点|
|---|---|---:|---|---|---:|
|[豆包](entries/doubao.json)|doubao-seed-2-1-pro-260915|6 mm|S 14 mm|S|[99.74](results/doubao/design.json)|
|[Qwen](entries/qwen.json)|qwen4-max|6 mm|S 16 mm|S|[99.29](results/qwen/design.json)|
|[DeepSeek](entries/deepseek.json)|deepseek-v4-pro|4 mm|Q 16 mm|Q|[99.18](results/deepseek/design.json)|
|[Kimi](entries/kimi.json)|kimi-k3.1-pro|5 mm|S 16 mm|Q|[99.49](results/kimi/design.json)|

豆包原稿估算 99.73 点，按分项四舍五入得 99.74 点，采用统一计算器的数值。

下表拆开单套材料费。固定的五道加工、装配和质检合计 20 点，各列均按题面单独取到 0.01 点。四家都没有靠省下预算拿额外分数。

|设计|踏板臂|双支架|踏面板|枢轴销|推杆销|剩余预算|
|---|---:|---:|---:|---:|---:|---:|
|豆包|44.39|18.57|13.67|1.91|1.20|0.26|
|Qwen|43.35|18.57|13.67|2.50|1.20|0.71|
|DeepSeek|44.39|13.06|13.67|5.45|2.61|0.82|
|Kimi|44.39|16.32|13.67|2.50|2.61|0.51|

豆包和 Qwen 都把更多预算给了支架。Qwen 把枢轴眼全高从同组其他三家的 44 mm 缩到 38 mm，枢轴销用到 16 mm。Kimi 保留 5 mm 支架并升级推杆销。DeepSeek 两根销都用 Q，支架最薄，净金属也最轻。四家都在同一参数目录内设计，题目没有开放任意拓扑、焊缝形式或车身结构改造。

四家均用同一流程完成 500 N 和 1500 N 两组五周期中网格求解。以下相对预载读数以各自 15 N 位置为零点，最后一列在 1500 N 工况卸载后回到相同 15 N 再测。

|原始时程|500 N 第五次受载 mm|1500 N 第五次受载 mm|1500 N 第五次卸载 mm|同力残余 mm|
|---|---:|---:|---:|---:|
|[豆包](results/doubao/proof-2.json)|[0.17178](results/doubao/stiffness-2.json)|0.52596|−0.00531|0.00000|
|[Qwen](results/qwen/proof-2.json)|[0.17210](results/qwen/stiffness-2.json)|0.52696|−0.00532|0.00000|
|[DeepSeek](results/deepseek/proof-2.json)|[0.18631](results/deepseek/stiffness-2.json)|0.57046|−0.00576|0.00000|
|[Kimi](results/kimi/proof-2.json)|[0.17520](results/kimi/stiffness-2.json)|0.53642|−0.00542|0.00000|

四套几何已用 [Blender 4.5.17 后台重新导入](results/geometry/blender.json)。每套均检出六个闭合、有正体积的独立网格。Blender 只检查导出及展示数据，受力由 CalculiX 计算。

[节点位移展示脚本](blender_display.py)另给每套模型的 6160 个显示顶点写入三个 2000 N 静态形态键。[保存、重新打开并核对](results/geometry/nodal-check.json)的最大坐标误差小于 0.000016 mm，反映数字文件转换精度。屏幕上的白色细线标示未变形轮廓，放大位移不参与计算。

### 如果尺寸和材料都拉满

两个非参赛件都选最大尺寸，只更换材料。下表按中网格线弹性、初始零力位置比较。两套都超过 100 点。普通钢和高强钢的弹性模量相同，因此这组工况下两套读数一致。改用高强度材料降低了应力相对于屈服强度的比例。两项对照都没有做失效破坏试验。

|非参赛对照|成本点|中心 2000 N，mm|右偏 2000 N，mm|右偏时最高应力与初始屈服之比|
|---|---:|---:|---:|---:|
|[全普通钢，尺寸最大](results/checks/max_steel)|115.06|0.6271|1.0440|58.7%|
|[高强钢板和调质销，尺寸最大](results/checks/max_premium)|177.92|0.6271|1.0440|30.6%|

为单独考察推杆销材料的作用，另用[三套最大尺寸对照件](material_checks.py)运行相同的右偏过载历史。三件分别为全 S、只把推杆销换成 Q、板件 H 加两根 Q 销。仅使用非参赛的目录极值几何，四份答卷保持不动。

|最大尺寸非参赛件|点数|2000 N 中网格受载 mm|5000 N 中网格受载 mm|卸载回零力后，粗 / 中网格 mm|中网格峰值塑性位置|
|---|---:|---:|---:|---:|---|
|[全普通钢](results/checks/all_sizes/ordinary)|115.06|1.04396|2.61806|0.00366 / 0.00816|推杆销|
|[仅升级推杆销](results/checks/all_sizes/output_only)|116.47|1.04396|2.61259|0.00120 / 0.00269|踏板臂|
|[高强钢板和调质销](results/checks/all_sizes/premium)|177.92|1.04396|2.60990|约 0 / 约 0|未检出|

只多花 1.41 点升级推杆销，2000 N 挠度没变。在中网格上，5000 N 卸载后的零力位移少了约 **0.00547 mm**，约为原值的三分之一。粗网格方向相同，绝对值差异明显。最高规格对照件在这两档网格均未检出塑性。这组对照仅隔离材料因素，无法推出某个参赛件换销后的数值或真实车辆的安全性。

### 同样逐档过载，换一个踩点

正踩的中网格记录中，[豆包](results/doubao/overload-2.json)、[Qwen](results/qwen/overload-2.json)、[DeepSeek](results/deepseek/overload-2.json)、[Kimi](results/kimi/overload-2.json) 在 5000 N 的位移分别是 1.77092、1.77426、1.92073、1.80614 mm。各档峰值均未检出塑性，卸载后相对初始坐标均回到数值零附近。

这一组取 2000 N 起每隔 500 N 加载并卸载一次，最后一次踏面输入 5000 N，偏离中心 35 mm。下表的零力位移相对无载初始位置，未扣 15 N 预载。所有结果都来自中网格，数值不计入比赛。

|右偏补测|5000 N 受载 mm|回到零力后 mm|最大等效塑性应变|峰值所在件|
|---|---:|---:|---:|---|
|[豆包](results/supplement/doubao/offset-2.json)|2.82280|0.00874|0.1812%|推杆销|
|[Qwen](results/supplement/qwen/offset-2.json)|2.82615|0.00873|0.1818%|推杆销|
|[DeepSeek](results/supplement/deepseek/offset-2.json)|2.96702|0.00269|0.1225%|踏板臂|
|[Kimi](results/supplement/kimi/offset-2.json)|2.85208|0.00269|0.1225%|踏板臂|

中网格与细网格在 5000 N 检出塑性的部件相同。豆包和 Qwen 的踏板臂及推杆销都有塑性应变。Kimi 和 DeepSeek 仅在踏板臂检出。下面每列按粗、中、细顺序列出三次计算，零力位移相对各自初始几何。

|右偏补测|首次检出局部塑性的档位 N|5000 N 卸载后 mm|5000 N 最大等效塑性应变|
|---|---|---|---|
|[豆包](results/supplement/doubao/offset-3.json)|4000 / 3500 / 3000|0.00388 / 0.00874 / 0.01159|0.0679% / 0.1812% / 0.2735%|
|[Qwen](results/supplement/qwen/offset-3.json)|4000 / 3500 / 3000|0.00387 / 0.00873 / 0.01159|0.0677% / 0.1818% / 0.2736%|
|[DeepSeek](results/supplement/deepseek/offset-3.json)|4500 / 3500 / 3000|0.00120 / 0.00269 / 0.00449|0.0390% / 0.1225% / 0.2110%|
|[Kimi](results/supplement/kimi/offset-3.json)|4500 / 3500 / 3000|0.00120 / 0.00269 / 0.00448|0.0390% / 0.1225% / 0.2110%|

**为什么不能说 3000 N 就会断？** 同样是豆包的 5000 N 右偏工况，网格从中档加密到细档，受载位移从 2.82280 到 2.84776 mm，变化不到 1%。局部等效塑性应变却从 0.1812% 增至 0.2735%，首次检出档位也提前了 500 N。局部峰值和卸载残余都未显示稳定收敛。模型还没有裂纹或断裂判据。

### 同样 5000 N，销孔如何传力会改变判断吗？

**会。** 另做[单次峰值对照](peak_contact.py)，从零直接加到 5000 N，只改变两处臂孔传力方式。正踩时，[豆包](results/supplement/doubao/peak-centre-2.json)和 [Qwen](results/supplement/qwen/peak-centre-2.json)的中网格理想轴套均未检出塑性。改成零间隙、只压不拉，两根普通钢推杆销的等效塑性应变峰值分别达到 0.02051%、0.02048%。这一变化在粗网格上没有出现。

右偏单次加载也有差别。[豆包](results/supplement/doubao/peak-right-2.json)中网格的最大等效塑性应变从 0.1837% 增至 0.3463%，[Qwen](results/supplement/qwen/peak-right-2.json)从 0.1843% 增至 0.3458%。两者的接触受压范围都在重算后才满足峰值开闭检查。单次加载没有预载、保载或卸载。峰值接触复核不能确认全过程接触历史，不能推断最终残余或断裂。五件的粗、中、细档对照单列在 `results/supplement` 下。

单次 5000 N 的中网格比较如下。各栏均为全部零件中最大的等效塑性应变。正踩和右偏各有两套独立计算。未检出表示读数未超过 10⁻⁸。

|总成|正踩，理想轴套|正踩，只压不拉|右偏，理想轴套|右偏，只压不拉|
|---|---:|---:|---:|---:|
|[豆包](results/supplement/doubao)|未检出|0.0205%|0.1837%|0.3463%|
|[Qwen](results/supplement/qwen)|未检出|0.0205%|0.1843%|0.3458%|
|[DeepSeek](results/supplement/deepseek)|未检出|未检出|0.1229%|0.1229%|
|[Kimi](results/supplement/kimi)|未检出|未检出|0.1229%|0.1229%|
|[最高规格非参赛件](results/supplement/max_premium)|未检出|未检出|未检出|未检出|

**细网格上，最高规格仍出现了一处极小的塑性读数。** 五套总成用同一方法加密。[完整 30 对结果](results/supplement/peak-contact.json)包含 5 套 × 2 踩点 × 3 档网格，每一对各有一次理想轴套求解和至少一次弹塑性接触求解。下表依然是单次加载的最大等效塑性应变。

|细网格|正踩，理想轴套|正踩，只压不拉|右偏，理想轴套|右偏，只压不拉|
|---|---:|---:|---:|---:|
|[豆包](results/supplement/doubao/peak-right-3.json)|未检出|0.0279%|0.2788%|0.5095%|
|[Qwen](results/supplement/qwen/peak-right-3.json)|未检出|0.0279%|0.2790%|0.5086%|
|[DeepSeek](results/supplement/deepseek/peak-right-3.json)|未检出|未检出|0.2127%|0.2127%|
|[Kimi](results/supplement/kimi/peak-right-3.json)|未检出|未检出|0.2127%|0.2127%|
|[最高规格非参赛件](results/supplement/max_premium/peak-right-3.json)|未检出|未检出|未检出|0.0060%|

最高规格件的推杆销在细网格右偏、只压不拉条件下，局部等效应力约为 750.13 MPa，刚超过 750 MPa 的设定初始屈服强度。粗、中网格在相同接触条件下只读到约 545、664 MPa。这个微小信号对建模敏感，不能判为断裂或真实零件不合格。DeepSeek 和 Kimi 的细网格右偏接触解在推杆销上也检出局部塑性，但两者最大塑性应变依然在踏板臂。

### 最高规格那根销的读数有多可靠？

为核查上面这处很小的读数，另对同一套 177.92 点的非参赛件做[接触刚度复核](results/supplement/max_premium/contact-stiffness.json)。右偏 35 mm、单次 5000 N 和零间隙均不变。只把两处臂孔的单位面积法向刚度减半与加倍。基准档沿用原记录，另算六组。应力单位为 MPa。

|接触刚度 N/mm³|推杆销峰值应力，粗 / 中 / 细|细网格峰值等效塑性应变|细网格踏面位移 mm|
|---:|---:|---:|---:|
|50000|551.42 / 678.15 / 750.37|0.0178%|2.74110|
|100000|545.07 / 664.18 / 750.13|0.0060%|2.72519|
|200000|541.51 / 655.82 / 749.09|未检出|2.71643|

三档接触刚度的粗、中网格都没有检出塑性。细网格上，踏面位移最大差约 0.025 mm，局部塑性却会从检出变为未检出。**仅凭最高配置或一张应力图，无法给出“肯定踩不断”的结论。** 九组来自同一套虚拟几何，不能把两组检出解释成 2/9 的失效概率。

### 交卷时，它们担心的地方和结果一致吗？

以下对照采用四份原稿中的判断，以及中网格逐档加载至 5000 N 的结果。正踩一栏按各部件峰值等效应力除以各自初始屈服强度比较。右偏是收稿后才加入的补测，不据此给预测打分。

|原稿|交卷时重点担心的部位|正踩应力比最高处|右偏后检出局部塑性的部件|
|---|---|---|---|
|[豆包](entries/doubao.json)|偏踩扭转、踏面边缘和输出销支撑|推杆销 95.50%|踏板臂、推杆销|
|[Qwen](entries/qwen.json)|普通钢推杆销可能先屈服，另担心吊耳孔边及踏面连接|推杆销 95.45%|踏板臂、推杆销|
|[DeepSeek](entries/deepseek.json)|调质推杆销可能先接近屈服|双支架 70.0%|踏板臂|
|[Kimi](entries/kimi.json)|踏面与臂的连接区、输出眼与推杆销接触区|踏板臂 58.3%|踏板臂|

例如 [DeepSeek 正踩](results/deepseek/overload-2.json)时，推杆销的应力约 339 MPa，高于支架的 249 MPa。换成各自的材料尺度，推杆销只有 750 MPa 初始屈服强度的约 45%，支架却达到 355 MPa 的约 70%。单看应力数值很容易把高强度零件当成最薄弱处。

### 不同脚力下的位移

在共同的虚构回位和推杆阻力曲线下，[机构运动](results/doubao/design.json)中 65、250、500 N 对应踏面行程 22.29、56.71、81.94 mm。四家的安装点和杠杆臂长相同，所以刚体行程相同。下面锁住输出销、撤去回位弹簧，测金属总成的弹性变形。两组数据不能直接相加。

下表取[独立求解](sensitivity.py)的中网格、理想轴套、正踩，从零力位置起算，单位 mm。1480 和 1520 N 用来查看名义 1500 N 上下各偏 20 N 的读数变化。表内各点均为线弹性静力结果，不包括五次循环的读数置零。

|脚力 N|豆包|Qwen|DeepSeek|Kimi|
|---:|---:|---:|---:|---:|
|65|0.02302|0.02307|0.02497|0.02348|
|250|0.08855|0.08871|0.09604|0.09031|
|500|0.17709|0.17743|0.19207|0.18061|
|1000|0.35418|0.35485|0.38415|0.36123|
|1480|0.52419|0.52518|0.56854|0.53462|
|1500|0.53127|0.53228|0.57622|0.54184|
|1520|0.53836|0.53938|0.58390|0.54907|
|2000|0.70837|0.70970|0.76829|0.72246|

### 销孔装配状态会影响多少

下表均为 2000 N 从初始位置算起的中网格线弹性位移，单位 mm。右偏量为 35 mm。只压不拉分支在两处臂孔同时改变径向间隙，未扣预载，未计算残余，也不计入排名。

|数据|理想轴套正踩|理想轴套右偏|单侧接触正踩，零间隙|单侧接触正踩，0.05 mm 间隙|单侧接触右偏，0.05 mm 间隙|
|---|---:|---:|---:|---:|---:|
|[豆包](results/doubao/contact-2.json)|0.7084|1.1256|0.7314|1.1163|1.5511|
|[Qwen](results/qwen/contact-2.json)|0.7097|1.1270|0.7344|1.1224|1.5571|
|[DeepSeek](results/deepseek/contact-2.json)|0.7683|1.1857|0.7916|1.1774|1.6127|
|[Kimi](results/kimi/contact-2.json)|0.7225|1.1398|0.7458|1.1316|1.5664|

在只压不拉的接触模型里，两处径向间隙从 0 增至 0.05 mm，正踩总位移增加约 0.39 mm。**以 15 N 预载位置为零点后，增加量只剩 0.034 至 0.037 mm。** 计算方式为各间隙下分别用 N2000 的中心位移减去 N15 的中心位移，再比较差值。预载时销孔已经贴合，先消除了相当一部分间隙。间隙是敏感性假设，未从某款车上测得。

[单侧接触的补充计算](bearing.py)把四家的零间隙受压区带回 CalculiX 弹塑性模型，核查正踩和右偏。粗、中网格合计 16 次峰值计算都满足接触开闭检查。所有踏面位移与线弹性预测的绝对差小于 0.000001 mm，均未检出塑性。这里检验的是相同假设下的计算一致性，不能代替真实轴套的标定。

### 换成有间隙的销孔，还会并列吗？

**六组接触条件，粗、中两档共 12 次比较，并列名单都不变。** [同踩点预载复核](results/supplement/clearance.json)中，对四家各做 3 个踩点 × 2 个载荷 × 6 组接触假设 × 2 档网格，共 288 个独立弹性平衡点。下表取中网格。每一行都先对各自的踩点用 2000 N 位移减去 15 N 位移，再选最大的一个。与上表的总位移基准不同。

|径向间隙 mm|接触刚度 N/mm³|豆包 mm|Qwen mm|DeepSeek mm|Kimi mm|
|---:|---:|---:|---:|---:|---:|
|0|100000|1.1530|1.1560|1.2133|1.1674|
|0.02|100000|1.1775|1.1830|1.2387|1.1928|
|0.05|100000|1.1916|1.1976|1.2528|1.2069|
|0.10|100000|1.2037|1.2097|1.2651|1.2190|
|0.05|50000|1.1998|1.2055|1.2609|1.2148|
|0.05|200000|1.1870|1.1932|1.2484|1.2025|

在这六组中网格条件下，Qwen 距最小值 0.26% 至 0.52%，Kimi 距最小值 1.25% 至 1.30%，DeepSeek 为 5.09% 至 5.23%。最高等效应力与该件设定屈服强度之比为 81.2%。这项补测只回答所选接触参数对比较结果的影响。没有按实车公差采样，不能据此推断生产合格率。

已公开[结构和计价方案](METHOD.md)、[预算分布](results/budget.json)及[参考总成三档网格数据](results/checks/reference)。非参赛参考件在中行程锁住输出端，踏面中心施力 2000 N。粗、中、细网格位移依次为 1.318061、1.324335、1.326355 mm。中细差约 0.15%。三档推杆反力幅值均为 8000 N 左右。

## 自己复核

解压完整仓库，在含 Python 3.12、NumPy、SciPy 的环境中运行 `python -B verify_release.py`。它核对[文件摘要](SHA256SUMS)、运行仓库中的单元测试、复核数值记录，并重新生成 CSV 和交互页与发布版逐字比较。无需模型密钥。这个命令不重新做有限元求解。

要从头求解，按[复算说明](REPRODUCE.md)设置 CalculiX 2.24。也可先运行 `python bench.py reference --cases reference --levels 1 2 3` 做三档网格的参考件试算。结果写入 `work/replay`，保留公开数据。

## 试验依据及边界

本项目借用大型 MPV 的使用场景。没有任何在售车型的踏板图纸、车辆标定或厂商验收标准。作为新闻背景，[市场监管总局 2026 年 12 月 19 日公布的召回信息](https://www.samr.gov.cn/zw/zh/art/2026/art_c149d770cdfe410d8734b52ec7fcb5b3.html)涉及制动踏板总成，未列断裂力。这里的四份 AI 答卷不对应公告中的车辆，也不能用来重建事故原因。下列数值只在各自试验范围内使用。

- [GB 21670—2025](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=5CC330073FDA2E395D2554FEFC1256DF) 的[公开条文](https://www.huaxiajianyan.com/ueditor/php/upload/file/20250904/1756946195992205.pdf)中，5.2.2 j）与 7.4.2.2 涉及制动踏板和支架强度及检查。表 3 的 65–500 N 属于整车 O 型制动性能试验，本项目不测制动距离或整车减速度。
- [GB 7258—2017](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=06A0C376A0CA7B14E93106194C99730F) 的[第 7.2.9 条](https://jjzd.quanzhou.gov.cn/jtfg/201801/W020180110305858072424.pdf#page=30)规定，乘用车的行车制动在产生最大制动效能时，所需踏板力不超过 500 N。该值回答驾驶员需要多大操作力，不能用来判断金属何时断开。[GB 7258—2026 实施时间公告](https://www.sac.gov.cn/xw/bzhdt/art/2026/art_1ac09dacebde4c9c8ad56b6b9c6a8408.html)列明自 2027 年 7 月 1 日实施。本次按 2026 年 12 月的标准状态记录。
- [QC/T 788—2018](https://std.samr.gov.cn/hb/search/stdHBDetailed?id=8B1827F26987BB19E05397BE0A0AB44A) 是机械铰接式金属踏板装置的推荐性行业标准。依据[公开条文摘录](https://www.gb-gbt.com/PDF/Chinese.aspx/QCT788-2018)，模拟中行程约束、正反向位移、踏面预载置零和 5 次加载卸载。4.4、6.4 要求考察永久变形（≤5 mm）并检查裂纹和损坏。
- 载荷出处单列。1500±20 N 见[第一财经](https://m.yicai.com/news/103386641.html)与[每日经济新闻](https://www.nbd.com.cn/articles/2026-10-10/4600689.html)的转述。刚度档 500 N 也见[分析测试百科网解读](https://www.antpedia.com/standard/1923439716-10.html)。正式表 1、表 2 原表均未核得，保留 500 N 为赛题设定、1500 N 为公开资料对照的口径。二者均未作为国标断裂限值。
- 与实物台架的差别包括固定输出销代替实际夹具、等温材料参数和理想连接。台架每项建议至少 3 件样品，三档网格只代表同一虚拟几何的三种离散精度，不能充当独立样本。未进行温度、疲劳、振动、腐蚀、焊缝损伤或制造偏差验证。
- 2000 N、偏踩和更高载荷属于附加挑战。预算、排序和未获原表确认的加载档均单独标明。若没有经过标定的破坏模型和实物检查，断裂情况记为未验证。求解中断不算踩断。

## 对照品能否分出超限

[小悬臂](results/checks/beam.json)细网格与解析挠度相差 0.33%。三件对照在 1500 N 五次加载后，按相同 15 N 预载零点计算的粗 / 中网格有符号读数如下。

|非参赛对照|粗网格 mm|中网格 mm|同力残余，中网格 mm|
|---|---:|---:|---:|
|[弹性参考](results/checks/reference)|−0.0099|−0.0099|0.0000|
|[局部塑性](results/checks/pliant)|2.5179|3.0346|3.0761|
|[超限对照](results/checks/weak)|5.1270|6.3832|6.4294|

弹性参考的微小负值来自卸去 15 N 预载。两个塑性算例的结果随网格明显变化，只验证能区分阈值两侧。细网格单次 1500 N 加卸载另得到 [3.323 mm](results/checks/pliant/refine-3.json) 和 [7.020 mm](results/checks/weak/refine-3.json)，相对原始位置测量，无预载或五次历史。独立复核参考件 2000 N，理想轴套得到 1.3243 mm，换成只压不拉接触并留 0.05 mm 径向间隙后得到 1.7479 mm。变化包含了消除空隙所需的运动。具体记录见[接触敏感性](results/checks/reference/contact-2.json)。

换向项的原始 basic 输入使用 5 s 斜坡端点。另用[复核脚本](reverse_hold.py)分开 1 s 加载和 5 s 保载，参考件[换向读数](results/checks/reference/hold20-1.json)和四份答卷各自的换向读数都与对应原计算一致。评分沿用冻结流程。500 N、1500 N 和 2000 N 各次主试验峰值均已包含独立 5 s 平台。

|中网格复核|纵向换向 mm|侧向换向 mm|正向 15 N·m 下左右测点法向差 mm|
|---|---:|---:|---:|
|[豆包](results/doubao/hold20-2.json)|0.01417|0.29698|[0.16912](results/doubao/basic-2.json)|
|[Qwen](results/qwen/hold20-2.json)|0.01419|0.29952|[0.16912](results/qwen/basic-2.json)|
|[DeepSeek](results/deepseek/hold20-2.json)|0.01537|0.31447|[0.16920](results/deepseek/basic-2.json)|
|[Kimi](results/kimi/hold20-2.json)|0.01445|0.29645|[0.16914](results/kimi/basic-2.json)|

反向扭矩的测点差大小相等、方向相反。此处采用完好连接，没有焊缝损伤判据。

仅用于虚拟教学。没有真实车型图纸或样件，也不涉及供应商报价、实车、制造、采购、认证及安全建议。
