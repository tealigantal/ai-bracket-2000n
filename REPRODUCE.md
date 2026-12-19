# 复核和重算

所有命令从仓库根目录执行。复核公开记录和力学重算都离线运行，无需模型密钥。收稿脚本只用来说明这次如何取得答卷。请勿为重算调用 `invite.py`、`reconnect.py` 或 `retry_empty.py`，它们会访问收费接口。

## 先核对已有记录

本轮使用 Windows、Python 3.12.11、NumPy 2.2.6、SciPy 1.16.0、CalculiX 2.24 和 Blender 4.5.17 LTS。复核已有结果只需前三项 Python 组件。SHA256SUMS 覆盖程序、文档、答卷、数值结果和展示文件。文本统一按 LF 计算。它用于发现复制错误，历史可对照 Git 提交。

**推荐一步核验**　运行 `python -B verify_release.py`。它检查摘要、相对链接、测试用例、成本总数、全部主试验、补测和三档单次过载，最后在临时目录重新生成时程 CSV 与交互网页并逐字核对。此过程不发出网络请求，无需安装求解器。若不同平台浮点末位引起校验差异，可分别运行下列命令定位。

```powershell
python -B manifest.py
python -B -m unittest -v
python -B submissions.py
python -B budget.py
python -B scoring.py --controls --root results/checks
python -B audit.py
python -B clearance.py --root results --check
python -B peak_contact.py --root results --check
python -B premium_contact.py --root results --check
python -B history.py
python -B report.py
```

- [冻结判定](scoring.py)会从答卷重新建模，生成求解输入并比对各工况的摘要，再从位移和反力时程计算入围情况与并列规则。
- [记录复核](audit.py)检查加载步、时间、力矩、测点、表面所属单元、色图峰值范围、正反向明确保载的补测、三处弹性位移图、接触复核结果和计分表。不重算刚度矩阵，也不能独立证实每个应力值。完整独立复核应重新求解。
- [装配间隙](clearance.py)和[单次过载](peak_contact.py)用各自的 `--check` 复核。前者检查三处置零、镜像与原有记录的交叠点。后者按记录的受压点重建输入，复查峰值处每个受压点和分离点的不等式及更新顺序。开闭不满足的记录不作判定。
- `history.py` 与 `report.py` 默认把新文件写入 `work`。前者汇总 CCX 的时程，后者打包离线网页。表面应力和颜色取自计算记录，无外网脚本或字体。
- [原题和冻结清单](https://github.com/tealigantal/ai-bracket-2000n/tree/4b18ccd)早于首次发题。收稿后增加的脚本负责传输恢复、旁证、导出、显示和复核。它们不参与排名。

## 从四份原稿重算

使用已备好的 [CalculiX](https://www.dhondt.de/) 命令行程序，设定当前终端的 `CCX`，或使 `ccx` 能在命令行直接运行。此次求解器可执行文件的 SHA-256 为 `169fd8aa08231db949e8e68ab7cbf84c3b6d477638bf154593ab085936270f71`。不同平台、数值库和求解器构建的末位数可能不同。脚本默认逐项执行，细网格过载耗时较长。

以下 PowerShell 命令使用一个新建目录，已发布的数据不会被改写。若已有相同输入的完整结果，主程序可以按输入摘要复用。要从头重算可另设空目录。

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONUTF8 = '1'
$destination = 'work/replay'
$models = @('doubao', 'qwen', 'deepseek', 'kimi')
python -B experiment.py @models --root $destination --levels 2 1 3
python -B sensitivity.py @models --root $destination --levels 1 2
python -B clearance.py --root $destination
python -B reverse_hold.py @models --root $destination --level 2
python -B bearing.py @models --root $destination --level 1
python -B bearing.py @models --root $destination --level 2
python -B peak_contact.py --root $destination
python -B premium_contact.py --root $destination
python -B deformation.py @models --root $destination
python -B scoring.py --root $destination
python -B offset.py @models --root $destination --levels 1 2 3
python -B audit.py --root $destination --save
python -B history.py --root $destination --out work/replay/history.csv
python -B report.py --root $destination --out work/replay/report.html
```

`scoring.py` 只使用主协议数据。没有所需工况时会标为待核，应先解决缺失再引用名次。右偏逐档过载独立放在 `supplement`，不会把任何设计从入围变为淘汰。网页中的非参赛校验件来自冻结的 [verified.json](results/checks/verified.json)，材料对照来自 [all_sizes](results/checks/all_sizes)。重算参赛件不会覆盖这些对照记录。

可以只做一个较小的检查。以下两行从原稿生成 Qwen 的 2000 N 中心和右偏三档线弹性输入并求解，不触发其他载荷历史。

```powershell
python -B bench.py qwen --cases reference edge --levels 1 2 3 --root work/small
python -B cantilever.py
```

## 重算非参赛对照

```powershell
$checks = 'work/controls'
python -B -c "from bench import write, ROOT; from cantilever import verify; write(ROOT/'work/controls/beam.json', verify())"
python -B bench.py reference pliant weak --cases proof --levels 1 2 --root $checks
python -B bench.py pliant weak --cases refine --levels 3 --root $checks
python -B bench.py reference --cases reference edge --levels 1 2 3 --root $checks
python -B bench.py reference --cases basic stiffness centre left right --levels 1 --root $checks
python -B experiment.py reference --cases centre right --levels 2 --root $checks
python -B sensitivity.py reference --levels 1 2 --stiffness-study --root $checks
python -B reverse_hold.py reference --level 1 --root $checks
python -B bearing.py reference --level 1 --root $checks
python -B bearing.py reference --level 2 --root $checks
python -B bench.py max_steel max_premium --cases reference edge --levels 1 2 --root $checks
python -B material_checks.py --levels 1 2 --root $checks
python -B scoring.py --controls --root $checks
```

## 查一个具体数字

例如打开 [Qwen 右偏记录](results/qwen/right-2.json)。在 `states` 里找 `preload` 和 `hold1`，各取 `patch_mm` 的第三项。用保载末值减预载值，即 1.126967 − 0.008452256 = 1.118514744 mm。相同时间步下 `RF_N.fork` 的第三项约为 −8000 N。原始记录保留符号，图中反力幅值取绝对值。

|文件或字段|解释|
|---|---|
|`design.json`|五组设计参数、单套分项成本、净金属质量、包络检查、预动作及虚构机构工况|
|`reference`、`edge`|2000 N 正踩、右偏 35 mm 的线弹性网格对照，从零力起算|
|`centre`、`left`、`right`|2000 N 三个踩点的独立弹塑性预载、加载、保持、卸载和同力复测|
|`basic`、`hold20`|纵向与侧向换向及抗扭观察，另用有 5 s 保载平台的换向时程复核|
|`stiffness`、`proof`|500 N 和 1500 N 两组五次循环|
|`overload`、`supplement/*/offset`|正踩和右偏逐档过载，各组从自己的初始状态开始|
|`contact`、`bearing`|改变间隙的独立弹性解和零间隙弹塑性受压区复核，另行记录|
|`supplement/*/clearance`|三处独立的 15 N 和 2000 N 平衡点、接触状态及相减后的挠度。两档网格各做六组条件|
|`supplement/*/peak-*`|从静止单次加载 5000 N 的理想轴套对照和只压不拉接触试算，受压点集合、法向相对位移及开闭复核。未计算卸载|
|`supplement/max_premium/contact-stiffness.json`|最高规格对照件的三档接触刚度和三档网格。基准刚度沿用单次过载原始记录，另存六组只压不拉的新解|
|`fields`|各零件最大等效应力、该应力最大单元的中心、最大 PEEQ 和塑性体积估计。应力与应变最大位置不一定相同|
|`-1`、`-2`、`-3`|分别为粗、中、细网格。1848、8424、22608 个 C3D8I 实体单元|

[history.csv](results/history.csv) 每行对应一个输出时刻，`x_mm,y_mm,z_mm` 记录踩点相对无载初始几何的位移。建立预载零点后，`from_preload_z_mm` 给出相对该零点的读数。时间只在同一文件内连续。正力、侧力和力矩分列。空白 PEEQ 表示该线性工况未求解塑性。接触敏感性及受压区验证使用各自的 JSON 文件。每行 `source` 可追溯到对应记录。过载文件的 `summary.levels[].residual_mm` 扣除了首次预载位移，网页和汇总中另报零力相对原始位置的位移。

## Blender 和录屏

Blender 使用独立的后台进程。第一行在重算目录复核 OBJ 封闭性。第二行按已有数据生成四个本地展示文件，每个部件带三种 2000 N 静态形态键。设一个形态键为 1，其他为 0，可以查看该零件的对应位移。生成后自动重新打开文件并检查顶点。Blender 不承担结构求解。

```powershell
blender -b --factory-startup --python-exit-code 1 -P blender_check.py -- work/replay/geometry
blender -b --factory-startup --python-exit-code 1 -P blender_display.py -- results work/blender
```

录屏使用已装的 Chrome 159、Node.js 26.13.0、Playwright 1.66.0-alpha-2026-11-18 及其本地视频编码器，转码使用 FFmpeg 7.1.1。先以无网络的浏览器上下文核查交互、标题和排版，再记录同一网页的内置回放。仅录网页视口，无桌面、麦克风、其他窗口或 API 页面。只看录屏或在本地打开网页均不需要这些开发工具。

```powershell
node capture.cjs results/report.html --preview
node capture.cjs results/report.html
ffmpeg -hide_banner -i work/capture/take.webm -ss 0.08 -c:v libx264 -crf 17 -preset fast -threads 3 -pix_fmt yuv420p -movflags +faststart -an work/replay.mp4
ffmpeg -i work/replay.mp4 -f ffmetadata -i results/chapters.txt -map 0:v:0 -map_metadata 1 -map_chapters 1 -c copy -movflags +faststart work/chaptered.mp4
ffmpeg -v error -xerror -i work/chaptered.mp4 -f null -
```

本次先核查了 26 个视图、页签、交互和 43 步回放。录屏开头两帧处于视口调整阶段，裁掉 0.08 秒后共 4984 帧、199.36 秒。第二次封装只添加章节。新录制的打开速度、渲染耗时和视频长度可能不同。先检查开头，再按 `work/capture/timing.json` 和实际画面核对裁切量和章节时刻。`results/chapters.txt` 的 16 个时间点只对应发布版。
