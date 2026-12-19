# 踏板在哪里先坏，脚下用了多大的力

[回到项目](../../README.md) · [下载离线曲线](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/forces.html) · [逐案数据](comparison.csv) · [求解与判定方法](../../FRACTURE.md)

合计 48 条过载时程，其中 11 条因数值问题中止。在其余 37 条中，8 条未见实体单元退出，0 条检测到踏板臂整体跨度或踏面到两孔的金属路径中断。延长段包含与基础行程相同的前段。不同设置的结果相关，不能用这些数字估计故障率。

**没有得到四家踏板臂断成两截的力。** 下表的脚力峰值指首次局部破坏前跨过的最大阻力。一个销孔撕穿一侧，或推杆销整体从孔中脱开，踏板臂都可能仍然相连。

## 同一脚踩下去，阻力如何变化

中网格正踩，参考材料，压头目标 160 mm。力取 1 mm 后向平均，破坏前力避开跨越事件的采样区间。撕穿前一刻往往已经过了峰值。若无单元退出，峰值只表示本次观测最大值。中止的时程不判破坏，短横线表示没有相应记录。

### 整圈分力

| 答卷 | 峰值 kN | 峰值行程 mm | 局部破坏前 kN | 局部破坏 mm | 撕穿前 kN | 撕穿 mm | 降至半载 mm | 材料状态 |
|---|---|---|---|---|---|---|---|---|
| [豆包](ring/cases/doubao-centre-main.json) | 14.83 | 62.2 | 14.72 | 68.0 | 9.98 | 77.2 | 80.8 | 单侧撕穿 |
| [Qwen](ring/cases/qwen-centre-main.json) | 14.83 | 62.1 | 14.71 | 67.8 | 9.59 | 77.2 | 80.8 | 单侧撕穿 |
| [DeepSeek](ring/cases/deepseek-centre-main.json) | 15.18 | 78.7 | 15.03 | 84.7 | 7.59 | 89.9 | 94.7 | 单侧撕穿 |
| [Kimi](ring/cases/kimi-centre-main.json) | 14.88 | 48.4 | 14.67 | 58.1 | 10.60 | 66.0 | 69.5 | 单侧撕穿 |

### 三维面搜索

| 答卷 | 峰值 kN | 峰值行程 mm | 局部破坏前 kN | 局部破坏 mm | 撕穿前 kN | 撕穿 mm | 降至半载 mm | 材料状态 |
|---|---|---|---|---|---|---|---|---|
| [豆包](surface/cases/doubao-centre-main.json) | — | — | — | — | — | — | — | 接触搜索中止 |
| [Qwen](surface/cases/qwen-centre-main.json) | — | — | — | — | — | — | — | 接触搜索中止 |
| [DeepSeek](surface/cases/deepseek-centre-main.json) | 15.21 | 73.1 | 15.11 | 80.7 | 6.62 | 84.8 | 90.6 | 单侧撕穿 |
| [Kimi](surface/cases/kimi-centre-main.json) | 14.93 | 54.3 | 14.46 | 59.9 | 11.61 | 67.6 | 71.0 | 单侧撕穿 |

### 三维曲面搜索

| 答卷 | 峰值 kN | 峰值行程 mm | 局部破坏前 kN | 局部破坏 mm | 撕穿前 kN | 撕穿 mm | 降至半载 mm | 材料状态 |
|---|---|---|---|---|---|---|---|---|
| [豆包](smooth/cases/doubao-centre-main.json) | — | — | — | — | — | — | — | 接触搜索中止 |
| [Qwen](smooth/cases/qwen-centre-main.json) | — | — | — | — | — | — | — | 接触搜索中止 |
| [DeepSeek](smooth/cases/deepseek-centre-main.json) | 15.17 | 78.8 | 15.03 | 84.7 | 7.56 | 89.9 | 94.7 | 单侧撕穿 |
| [Kimi](smooth/cases/kimi-centre-main.json) | 14.88 | 48.4 | 14.67 | 58.1 | 10.54 | 66.1 | 69.5 | 单侧撕穿 |

### 初版轴心

| 答卷 | 峰值 kN | 峰值行程 mm | 局部破坏前 kN | 局部破坏 mm | 撕穿前 kN | 撕穿 mm | 降至半载 mm | 材料状态 |
|---|---|---|---|---|---|---|---|---|
| [豆包](cases/doubao-centre-main.json) | 14.86 | 63.4 | 14.76 | 68.9 | 9.91 | 78.3 | 81.8 | 单侧撕穿 |
| [Qwen](cases/qwen-centre-main.json) | 14.86 | 63.4 | 14.76 | 68.7 | 4.64 | 77.5 | 81.3 | 单侧撕穿 |
| [DeepSeek](cases/deepseek-centre-main.json) | 15.18 | 78.7 | 15.03 | 84.7 | 7.58 | 89.9 | 94.7 | 单侧撕穿 |
| [Kimi](cases/kimi-centre-main.json) | 14.88 | 48.4 | 14.67 | 58.1 | 10.59 | 66.0 | 69.5 | 单侧撕穿 |

降至半载按首次局部破坏后的完整 10 mm 区间平均判断，记录第一次不超过前述峰值一半的窗口终点。压头短暂离开踏面时也可能出现零读数。

## 哪些结果对计算条件敏感

每格为「峰值 kN / 单侧撕穿行程 mm」，点开可查算例。只有局部破坏或未破坏时写明状态。「中止 @」后为最后可用的压头行程，单位 mm。每一行只改变相应条件。强度变体只涉及原答卷实际使用 Q 材料的设计。

### 正踩

| 模型 | 条件 | 豆包 | Qwen | DeepSeek | Kimi |
|---|---|---|---|---|---|
| 整圈分力 | 粗网格 | [14.84 / 64.5](ring/cases/doubao-centre-coarse.json) | [14.83 / 64.4](ring/cases/qwen-centre-coarse.json) | [15.14 / 79.7](ring/cases/deepseek-centre-coarse.json) | [14.91 / 54.2](ring/cases/kimi-centre-coarse.json) |
| 整圈分力 | 中网格 | [14.83 / 77.2](ring/cases/doubao-centre-main.json) | [14.83 / 77.2](ring/cases/qwen-centre-main.json) | [15.18 / 89.9](ring/cases/deepseek-centre-main.json) | [14.88 / 66.0](ring/cases/kimi-centre-main.json) |
| 整圈分力 | 细网格 | [14.84 / 84.8](ring/cases/doubao-centre-fine.json) | [14.83 / 84.6](ring/cases/qwen-centre-fine.json) | [15.01 / 未见局部破坏](ring/cases/deepseek-centre-fine.json) | [14.87 / 72.1](ring/cases/kimi-centre-fine.json) |
| 三维面搜索 | 中网格 | [中止 @ 55.6](surface/cases/doubao-centre-main.json) | [中止 @ 56.0](surface/cases/qwen-centre-main.json) | [15.21 / 84.8](surface/cases/deepseek-centre-main.json) | [14.93 / 67.6](surface/cases/kimi-centre-main.json) |
| 三维曲面搜索 | 中网格 | [中止 @ 58.4](smooth/cases/doubao-centre-main.json) | [中止 @ 58.4](smooth/cases/qwen-centre-main.json) | [15.17 / 89.9](smooth/cases/deepseek-centre-main.json) | [14.88 / 66.1](smooth/cases/kimi-centre-main.json) |
| 初版轴心 | 粗网格 | [14.85 / 64.7](cases/doubao-centre-coarse.json) | [14.85 / 64.6](cases/qwen-centre-coarse.json) | [15.14 / 79.7](cases/deepseek-centre-coarse.json) | [14.91 / 54.2](cases/kimi-centre-coarse.json) |
| 初版轴心 | 中网格 | [14.86 / 78.3](cases/doubao-centre-main.json) | [14.86 / 77.5](cases/qwen-centre-main.json) | [15.18 / 89.9](cases/deepseek-centre-main.json) | [14.88 / 66.0](cases/kimi-centre-main.json) |
| 初版轴心 | 细网格 | [中止 @ 59.2](cases/doubao-centre-fine.json) | [中止 @ 59.2](cases/qwen-centre-fine.json) | [15.01 / 未见局部破坏](cases/deepseek-centre-fine.json) | [14.87 / 72.1](cases/kimi-centre-fine.json) |

### 右偏 35 mm

| 模型 | 条件 | 豆包 | Qwen | DeepSeek | Kimi |
|---|---|---|---|---|---|
| 初版轴心 | 粗网格 | [11.92 / 未见局部破坏](cases/doubao-right-coarse.json) | [11.87 / 未见局部破坏](cases/qwen-right-coarse.json) | [13.36 / 未见局部破坏](cases/deepseek-right-coarse.json) | [13.55 / 未见局部破坏](cases/kimi-right-coarse.json) |
| 初版轴心 | 中网格 | [中止 @ 128.5](cases/doubao-right-main.json) | [中止 @ 129.4](cases/qwen-right-main.json) | [12.75 / 未见局部破坏](cases/deepseek-right-main.json) | [13.03 / 未见局部破坏](cases/kimi-right-main.json) |
| 初版轴心 | 细网格 | [中止 @ 71.2](cases/doubao-right-fine.json) | [中止 @ 77.9](cases/qwen-right-fine.json) | [中止 @ 145.8](cases/deepseek-right-fine.json) | [12.14 / 推杆销局部破坏](cases/kimi-right-fine.json) |

## 撕穿以后，推杆还受到多少力

下表只看整圈分力模型。推杆反力取轴向每 0.1 mm 行程平均值的绝对值，再向后平均 10 mm。参照值为首次单元失效以前的最大 10 mm 均值，无失效就取观测最大值。末段为正踩行程的最后 10 mm。推杆反力和脚力分别在不同位置测量，不能混用。

| 条件 | 答卷 | 参照 kN | 150–160 mm 平均 kN | 占参照 | 290–300 mm 平均 N | 持续低于 1% 的行程 mm |
|---|---|---|---|---|---|---|
| 中网格 | [豆包](ring/cases/doubao-centre-main.json) | 58.75 | 5.63 | 9.6% | 20.4 | 181.4 |
| 中网格 | [Qwen](ring/cases/qwen-centre-main.json) | 58.73 | 5.51 | 9.4% | 7.4 | 180.3 |
| 中网格 | [DeepSeek](ring/cases/deepseek-centre-main.json) | 59.91 | 6.42 | 10.7% | 13.8 | 193.0 |
| 中网格 | [Kimi](ring/cases/kimi-centre-main.json) | 58.88 | 3.59 | 6.1% | 10.6 | 172.9 |
| 细网格 | [豆包](ring/cases/doubao-centre-fine.json) | 58.73 | 8.72 | 14.9% | — | — |
| 细网格 | [Qwen](ring/cases/qwen-centre-fine.json) | 58.71 | 8.70 | 14.8% | — | — |
| 细网格 | [DeepSeek](ring/cases/deepseek-centre-fine.json) | 59.25 | 33.78 | 57.0% | — | — |
| 细网格 | [Kimi](ring/cases/kimi-centre-fine.json) | 58.86 | 7.01 | 11.9% | — | — |

最后一列取延长段中从此到终点所有 10 mm 窗口都低于参照值 1% 的首个窗口终点，并要求后面至少还有 10 mm 数据。暂时降到零、随后再次受力时，前一次降到零不计入。这是事后描述，不能据此确定接触已消失，更不能当作制动失效标准。[全部推杆数据](transmission.csv)还给出 20%、10%、5% 三种读数。中止和未满足条件的记录留空。

## 延长段的几何检查

只延长前 160 mm 已完整走完的工况。只有找到可以隔开全部剩余踏板与推杆销节点的平面，才给间距下界。留空可能因为凸包仍重叠。即使证实几何脱开，也不能反推脱开的瞬间或真实踏板断裂力。

### 整圈分力

| 条件 | 答卷 | 材料状态 | 停止原因 | 末快照 mm | 末快照间距下界 mm |
|---|---|---|---|---|---|
| 中网格 | [豆包](extended/cases/doubao-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 24.33 |
| 中网格 | [Qwen](extended/cases/qwen-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 25.07 |
| 中网格 | [DeepSeek](extended/cases/deepseek-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 21.42 |
| 中网格 | [Kimi](extended/cases/kimi-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 24.86 |

## 数值检查

2000 N 与原 CalculiX 单向承压工况按同一测点对照。按模型汇总四家正踩和右偏共八次。低载差值越小，只说明这一段越接近参照计算。

| 接触模型 | 踏面位移差 | 推杆反力差 | 最大合力不平衡 N |
|---|---|---|---|
| [初版轴心](validation.json) | +0.19% 至 +0.57% | -0.17% 至 -0.11% | 4.5 |
| [整圈分力](ring/proof.json) | +0.19% 至 +0.57% | -0.17% 至 -0.11% | 4.5 |
| [三维面搜索](surface/proof.json) | +2.51% 至 +4.17% | +2.42% 至 +2.77% | 4.5 |
| [三维曲面搜索](smooth/proof.json) | +0.18% 至 +0.56% | -0.17% 至 -0.10% | 4.5 |

| 中网格正踩最大值 | 有效条数 | 峰值动能占内力功 | 峰值力不平衡 | 5 mm 后最大功差占比 |
|---|---|---|---|---|
| 整圈分力 | 4 | 0.233% | 1.038% | 0.002% |
| 三维面搜索 | 2 | 0.215% | 2.064% | 0.002% |
| 三维曲面搜索 | 2 | 0.233% | 1.042% | 0.002% |
| 初版轴心 | 4 | 0.233% | 1.038% | 0.002% |

显式动力计算会有惯性和振动。360° 孔壁一圈上的接触力平衡、整体支承反力平衡、功差和实体间是否重叠是不同的检查。凸包重叠指标取离散快照的最大值，不能当作实际穿透深度。对应重叠也可能发生在首次删除以前。

| 方法 | 答卷 | 状态数 | 末帧 mm | 最大指标 mm | 首次局部破坏后最大 mm |
|---|---|---|---|---|---|
| 整圈分力 | 豆包 | 78 | 300.2 | 0.489 | 0.414 |
| 整圈分力 | Qwen | 78 | 300.2 | 0.485 | 0.416 |
| 整圈分力 | DeepSeek | 78 | 300.2 | 0.040 | 0.040 |
| 整圈分力 | Kimi | 77 | 300.2 | 0.038 | 0.038 |
| 三维面搜索 | DeepSeek | 42 | 160.2 | 0.093 | 0.093 |
| 三维面搜索 | 豆包 | 15 | 51.8 | 0.903 | — |
| 三维面搜索 | Kimi | 42 | 160.2 | 0.089 | 0.089 |
| 三维面搜索 | Qwen | 16 | 56.1 | 1.058 | — |
| 三维曲面搜索 | DeepSeek | 43 | 160.2 | 0.046 | 0.046 |
| 三维曲面搜索 | 豆包 | 15 | 55.6 | 0.271 | — |
| 三维曲面搜索 | Kimi | 44 | 160.2 | 0.044 | 0.032 |
| 三维曲面搜索 | Qwen | 15 | 55.6 | 0.279 | — |

进一步用[三线性单元内部检查](inclusion.json)核实几何穿透。每帧只检查凸包重叠指标最大的那一对单元。下表给出两件金属同时占有的小立方体边长的可证下界，单位 mm。这个数值与侵入深度的定义不同。未找到立方体的帧也不能据此认定没有相交。

| 方法 | 答卷 | 候选帧 | 确认相交帧 | 其中首次删除前 | 最早确认帧行程 mm | 最大边长下界 mm |
|---|---|---|---|---|---|---|
| 整圈分力 | 豆包 | 35 | 34 | 13 | 16.8 | 0.0771 |
| 整圈分力 | Qwen | 35 | 34 | 13 | 16.8 | 0.0763 |
| 整圈分力 | DeepSeek | 4 | 1 | 0 | 88.7 | 0.0002 |
| 整圈分力 | Kimi | 6 | 1 | 1 | 56.6 | 0.0028 |
| 三维面搜索 | 豆包 | 11 | 10 | 10 | 16.8 | 0.1843 |
| 三维面搜索 | Qwen | 12 | 11 | 11 | 16.8 | 0.1853 |
| 三维面搜索 | DeepSeek | 19 | 16 | 12 | 29.7 | 0.0147 |
| 三维面搜索 | Kimi | 17 | 12 | 6 | 34.0 | 0.0177 |
| 三维曲面搜索 | 豆包 | 5 | 4 | 4 | 42.7 | 0.0437 |
| 三维曲面搜索 | Qwen | 5 | 4 | 4 | 42.7 | 0.0447 |
| 三维曲面搜索 | DeepSeek | 4 | 1 | 0 | 88.7 | 0.0016 |
| 三维曲面搜索 | Kimi | 5 | 1 | 1 | 56.6 | 0.0056 |

最早确认帧只反映离散快照，不代表相交起点。相交违反理想不可穿透条件。结果只能说明相应数值假设下的响应。即使低载对照、功差和末帧分离证据通过，也不能消除中途的接触误差。

## 用公开拉伸试验检验材料假设

第一组用同一来源的试验数值设置曲线，属于回算。起始截面轻微减薄用于确定缩颈位置。首个单元退出时的标距应变与文献断后值含义不同。

| 试样 | 速度 mm/ms | 减薄 % | 来源峰值 MPa | 回算峰值 MPa | 来源断裂应变 % | 首个退出时应变 % |
|---|---|---|---|---|---|---|
| S355 | 1.0 | 0.10 | 565 | 565.4 | 40.0 | 39.9 |
| S690Q | 1.0 | 0.10 | 785 | 785.8 | 14.5 | 14.3 |

[来源、方法、材料差异与限制](../../FRACTURE.md)应连同结果阅读。工装和答案都是虚拟的，任何表格都不能替代零件台架验证。
