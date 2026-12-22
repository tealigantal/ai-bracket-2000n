# 重赛复核与独立重算

在仓库的 **rematch** 目录执行。上层文件属于既有金属赛档案。下列命令不需要任何模型密钥，不会重新收卷。静力与 GPU 试验须分别运行。复核公开数据与重跑求解器是两个步骤。

## 核验现成记录

```powershell
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
python -B submissions.py
python -B check_prices.py
python -B baseline.py
python -B verify.py
python -B controls_extra.py --root results/extra --check
python -B pad_control.py --root results/controls --check
python -B -m fracture.rematch_report --verify
```

- [冻结清单](protocol.json)按 UTF-8、换行 LF 计算，覆盖题面、收卷、材料、几何、静力求解与计分。冻结提交 7184c9f 早于四家首次请求。新增驱动程序调用被冻结的函数。GPU 观察不计分，另用每一项输出的 inputs 校验代码与设计。
- [四家原答](entries)只保存模型可见回复、模型名、时间、请求地址、题面摘要、结束原因和接口返回的可用计数字段。没有记录后台思考。一次官方默认请求，不加输出长度限制。千问第一条连接在取得任何模型回执前发生 URLError，见[原始网络记录](entries/transport/qwen.json)。未带认证的连通性检查复现了 TLS 握手超时。随后经阿里公共 DNS 解析原域名，先校验证书和域名，再在连通的 HTTPS 连接上发原请求。恢复代码见 [reconnect.py](reconnect.py)。无第二份可见答案。四家均正常结束，无截断补交、装配修正或成绩返修。请勿执行收费收卷脚本。
- [verify.py](verify.py)核对预算、装配、力与位移时程、加载步、预载、五次保持、换向复测、输入摘要、计分和显式试验事件。它不会从时程反推所有单元应力。若要独立核实应力，须重解。离线逐项核验对浮点末位敏感。
- 静力原始结果按 `results/英文名/工况-网格.json` 布局。design 给出几何、单项费用、净质量、全行程间隙与五次预动作。fields 目录为中网格显示用的表面单元读数。geometry 为按答卷生成的六件 OBJ。[history.csv](results/history.csv) 每行末尾给出来源。用本轮 verify.py --save 汇总 672 个静力读数。冻结文件 history.py 中只调用 row 函数，不使用其旧目录遍历入口。
- [价格](prices.md)和[标准](standards.md)均列来源和局限。[GPU 材料与验证](fracture/MATERIALS.md)与[金属参数](metals.md)列出分段数据、独立试样、数值停止和网格判据。

## 静力重算

采集和静力使用 Windows、Python 3.11.8、NumPy 2.3.5、SciPy 1.16.0。使用已安装的 CalculiX 2.24，可执行文件 SHA-256 为 `169fd8aa08231db949e8e68ab7cbf84c3b6d477638bf154593ab085936270f71`。将 CCX 指向本机程序，或让 ccx 位于 PATH。下列命令用新的输出目录。初次全算需要较长时间。

```powershell
$dest='work/replay'
python -B compute.py --root $dest --jobs 5
python -B refine_offset.py --root $dest
python -B flex.py --root $dest
python -B scoring.py --root $dest
python -B bench.py reference --cases reference edge proof --levels 1 2 --jobs 4 --root "$dest/controls"
python -B baseline.py --root "$dest/controls"
python -B bench.py poly_arm poly_pad poly_cheeks poly_combo --cases reference edge --levels 1 2 --jobs 2 --root "$dest/controls"
python -B bench.py poly_arm poly_pad poly_cheeks poly_combo --cases centre right --levels 1 --jobs 2 --root "$dest/controls"
python -B pad_control.py --root "$dest/controls"
python -B controls_extra.py --jobs 2 --root "$dest/extra"
Copy-Item -LiteralPath results/catalogue.json -Destination "$dest/catalogue.json"
python -B verify.py --root $dest --save
```

并行数只影响计算调度。实跑按锁卷先后排队，多个 CCX 进程各用单线程。细网格和接触矩阵在主队列内互斥。主队列每个算例的 timing 记录实际墙钟秒数，可能含等待，不能相加当作总耗时。已存在且输入一致的算例可以复用。另建空目录可完全重算。同形材料对照独立归档，不作为参赛答案。

### 读数定义

- 局部 x 从枢轴向下，y 沿销，z 朝踏入方向。两孔中心相距 75 mm，脚力臂 300 mm。踏板臂与踏面共节点，视为完好连接。左右支架上端固支，输出销两端约束 z。理想轴套允许绕轴转动。载荷在 20 × 30 mm 区域均布。刚体预动作 ±9°，结构测试锁在中行程。结构求解不包含整车。
- 1、2、3 级分别采用 1848、8424、22608 个 C3D8I 实体单元。主读数取中网格。basic 做纵、侧 ±20 N 换向和 ±15 N·m。hold20 独立补 5 s 的换向平台。stiffness 和 proof 各做五次，依次为 500 与 1500 N。centre、left、right 从独立初始状态开始，法向力 2000 N，沿 y 分别取 0、−35、+35 mm。challenge 独立正踩 2500 N。每次正向静力保持 5 s 再卸载。静力模型无时间依赖，不包含疲劳及蠕变。
- 对于第 i 次加载，受载挠度取 holdi 的 patch_mm 第三项减 preload 的同一项。卸载读数取 releasei 减 preload，筛查取绝对值。same_force_mm 为末尾重新施加 15 N 后与初始 15 N 的差。完全弹性也可能因预载零点和无载状态不同，出现小的非零卸载读数。不能把偏踩受载的 8 mm 与卸载后 5 mm 的门槛直接比较。
- 钢、铝静力采用 von Mises 等向硬化，塑性模量 0.01E。P 的 60 MPa 是等效转折，硬化段末点为 131.08 MPa、总应变 0.0377。峰值等效塑性应变超过 0.0377−131.08/9228 标超出代理范围。COMPUTE 输入中的 METAL 仅为全部实体单元的历史集合名，实际材料逐件指定。
- reference、edge 是 2000 N 线弹性中央和右偏网格校核。粗中门槛要一致，中细线弹性变化限值分别为 2%、3%。额外 right-3 是弹塑性右偏复算，用于观察敏感性，不回改冻结规则。contact 以独立装配的刚度矩阵检查理想约束及单侧接触间隙的影响。flex 以 20 N 小载荷将应变能按零件积分，核对总和等于外力功的一半。只解释弹性柔度的来源，不用作裂纹位置的判据。
- 计时和图表之外，官方评分只依赖 [scoring.py](scoring.py) 的冻结输入，缺件或程序报错要排查，不能按过关处理。

## 显式过载

运行要求和命令见[材料与显式算法说明](fracture/MATERIALS.md)。推荐在独立检出副本中复算。独立升力和保压记录的原始缓存写入 work/ramp，导出命令会在该副本内重建 results/fracture/ramp。公开的 NPZ 只保留数值数组。所有证据表均能在没有 CUDA 设备的环境下复核。

```powershell
python -B -m fracture.rematch_report --verify
python -B milestones.py
```

[时程节点](results/fracture/ramp/milestones.json)给出持续升力时相邻两个完整输出批次、线性插值的受力区平均位移，未覆盖的载荷标 past_stop 或 not_bracketed。它既不是静力预载挠度，也不是行程停止瞬间的精确位移。命令力先平滑启动，12 ms 后每毫秒加 200 N。60 ms 保持在另一条历史里进行。损伤变量首次启动、首个单元退出、推杆孔一侧材料路径断开、整臂断开和销完全脱开是不同事件。停止时未观察到某一事件，只能报告观察区间内的状态。
