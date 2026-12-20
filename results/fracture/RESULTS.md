# 踏板在哪里先坏，脚下用了多大的力

[回到项目](../../README.md) · [下载离线曲线](https://github.com/tealigantal/ai-bracket-2000n/raw/refs/heads/main/results/fracture/forces.html) · [逐案数据](comparison.csv) · [求解与判定方法](../../FRACTURE.md)

直接规定脚力的另一套试验见 [逐步加力与保压](ramp/TRIALS.md)。两种加载程序分别统计。

合计 108 条按行程驱动的过载时程，其中 11 条因数值问题中止。在其余 97 条中，16 条未见实体单元退出，0 条检测到踏板臂整体跨度或踏面到两孔的金属路径中断。延长段包含与基础行程相同的前段。不同设置的结果相关，不能用这些数字估计故障率。

**没有得到四家踏板臂断成两截的力。** 下表的脚力峰值指首次局部破坏前跨过的最大阻力。一个销孔撕穿一侧，或推杆销整体从孔中脱开，踏板臂都可能仍然相连。

## 同一脚踩下去，阻力如何变化

中网格正踩，参考材料，压头目标 160 mm。力取 1 mm 后向平均，破坏前力避开跨越事件的采样区间。撕穿前一刻往往已经过了峰值。若无单元退出，峰值只表示本次观测最大值。中止的时程不判破坏，短横线表示没有相应记录。

### 实体间距对照

| 答卷 | 峰值 kN | 峰值行程 mm | 局部破坏前 kN | 局部破坏 mm | 撕穿前 kN | 撕穿 mm | 降至半载 mm | 材料状态 |
|---|---|---|---|---|---|---|---|---|
| [豆包](hull/cases/doubao-centre-main.json) | 14.81 | 70.1 | 14.81 | 70.2 | 10.67 | 79.8 | 83.3 | 单侧撕穿 |
| [Qwen](hull/cases/qwen-centre-main.json) | 14.81 | 70.3 | 14.81 | 70.4 | 11.22 | 80.4 | 83.8 | 单侧撕穿 |
| [DeepSeek](hull/cases/deepseek-centre-main.json) | 15.26 | 85.5 | 15.23 | 88.9 | 8.81 | 93.8 | 98.8 | 单侧撕穿 |
| [Kimi](hull/cases/kimi-centre-main.json) | 14.93 | 54.3 | 14.83 | 61.6 | 4.25 | 67.5 | 71.8 | 单侧撕穿 |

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

### 加密孔壁取样

| 答卷 | 峰值 kN | 峰值行程 mm | 局部破坏前 kN | 局部破坏 mm | 撕穿前 kN | 撕穿 mm | 降至半载 mm | 材料状态 |
|---|---|---|---|---|---|---|---|---|
| [豆包](dense/cases/doubao-centre-main.json) | 14.95 | 64.1 | 14.88 | 68.0 | 10.25 | 77.0 | 80.4 | 单侧撕穿 |
| [Qwen](dense/cases/qwen-centre-main.json) | 14.94 | 60.8 | 14.86 | 67.8 | 9.86 | 76.9 | 80.4 | 单侧撕穿 |
| [DeepSeek](dense/cases/deepseek-centre-main.json) | 15.37 | 82.3 | — | — | — | — | — | 未见局部破坏 |
| [Kimi](dense/cases/kimi-centre-main.json) | 14.98 | 48.8 | 14.81 | 58.6 | 10.66 | 66.5 | 69.9 | 单侧撕穿 |

### 初版轴心

| 答卷 | 峰值 kN | 峰值行程 mm | 局部破坏前 kN | 局部破坏 mm | 撕穿前 kN | 撕穿 mm | 降至半载 mm | 材料状态 |
|---|---|---|---|---|---|---|---|---|
| [豆包](cases/doubao-centre-main.json) | 14.86 | 63.4 | 14.76 | 68.9 | 9.91 | 78.3 | 81.8 | 单侧撕穿 |
| [Qwen](cases/qwen-centre-main.json) | 14.86 | 63.4 | 14.76 | 68.7 | 4.64 | 77.5 | 81.3 | 单侧撕穿 |
| [DeepSeek](cases/deepseek-centre-main.json) | 15.18 | 78.7 | 15.03 | 84.7 | 7.58 | 89.9 | 94.7 | 单侧撕穿 |
| [Kimi](cases/kimi-centre-main.json) | 14.88 | 48.4 | 14.67 | 58.1 | 10.59 | 66.0 | 69.5 | 单侧撕穿 |

降至半载按首次局部破坏后的完整 10 mm 区间平均判断，记录第一次不超过前述峰值一半的窗口终点。压头短暂离开踏面时也可能出现零读数。

## 哪些结果对计算条件敏感

每格为「峰值 kN / 单侧撕穿行程 mm」，点开可查算例。只有局部破坏或未破坏时写明状态。「中止 @」后为最后可用的压头行程，单位 mm。每行只改变所列条件。较早或较晚破坏、低硬化和高硬化对 S 与 Q 同时调整。只改变 Q 抗拉强度的三组仅适用于原答卷中使用 Q 的设计。

### 正踩

| 模型 | 条件 | 豆包 | Qwen | DeepSeek | Kimi |
|---|---|---|---|---|---|
| 实体间距对照 | 粗网格 | [15.02 / 68.2](hull/cases/doubao-centre-coarse.json) | [15.00 / 68.2](hull/cases/qwen-centre-coarse.json) | [14.28 / 推杆销局部破坏](hull/cases/deepseek-centre-coarse.json) | [15.19 / 63.3](hull/cases/kimi-centre-coarse.json) |
| 实体间距对照 | 中网格 | [14.81 / 79.8](hull/cases/doubao-centre-main.json) | [14.81 / 80.4](hull/cases/qwen-centre-main.json) | [15.26 / 93.8](hull/cases/deepseek-centre-main.json) | [14.93 / 67.5](hull/cases/kimi-centre-main.json) |
| 实体间距对照 | 细网格 | [14.76 / 87.9](hull/cases/doubao-centre-fine.json) | [14.78 / 88.2](hull/cases/qwen-centre-fine.json) | [15.01 / 未见局部破坏](hull/cases/deepseek-centre-fine.json) | [14.88 / 72.9](hull/cases/kimi-centre-fine.json) |
| 实体间距对照 | 半速 | [14.78 / 82.3](hull/cases/doubao-centre-half_speed.json) | [14.76 / 83.4](hull/cases/qwen-centre-half_speed.json) | [15.16 / 95.5](hull/cases/deepseek-centre-half_speed.json) | [14.82 / 69.5](hull/cases/kimi-centre-half_speed.json) |
| 实体间距对照 | 缩短时间步 | [14.88 / 78.2](hull/cases/doubao-centre-small_step.json) | [14.86 / 78.2](hull/cases/qwen-centre-small_step.json) | [15.27 / 92.9](hull/cases/deepseek-centre-small_step.json) | [14.95 / 66.4](hull/cases/kimi-centre-small_step.json) |
| 实体间距对照 | 较早破坏假设 | [14.32 / 50.3](hull/cases/doubao-centre-short.json) | [14.34 / 50.3](hull/cases/qwen-centre-short.json) | [14.39 / 59.6](hull/cases/deepseek-centre-short.json) | [14.38 / 40.2](hull/cases/kimi-centre-short.json) |
| 实体间距对照 | 较晚破坏假设 | [15.33 / 109.6](hull/cases/doubao-centre-long.json) | [15.31 / 110.2](hull/cases/qwen-centre-long.json) | [15.49 / 未见局部破坏](hull/cases/deepseek-centre-long.json) | [15.34 / 95.0](hull/cases/kimi-centre-long.json) |
| 实体间距对照 | 低硬化 | [13.21 / 70.7](hull/cases/doubao-centre-soft.json) | [13.23 / 70.7](hull/cases/qwen-centre-soft.json) | [13.30 / 75.9](hull/cases/deepseek-centre-soft.json) | [13.31 / 56.1](hull/cases/kimi-centre-soft.json) |
| 实体间距对照 | 高硬化 | [16.89 / 94.5](hull/cases/doubao-centre-hard.json) | [16.89 / 95.8](hull/cases/qwen-centre-hard.json) | [16.10 / 未见局部破坏](hull/cases/deepseek-centre-hard.json) | [17.05 / 90.9](hull/cases/kimi-centre-hard.json) |
| 整圈分力 | 粗网格 | [14.84 / 64.5](ring/cases/doubao-centre-coarse.json) | [14.83 / 64.4](ring/cases/qwen-centre-coarse.json) | [15.14 / 79.7](ring/cases/deepseek-centre-coarse.json) | [14.91 / 54.2](ring/cases/kimi-centre-coarse.json) |
| 整圈分力 | 中网格 | [14.83 / 77.2](ring/cases/doubao-centre-main.json) | [14.83 / 77.2](ring/cases/qwen-centre-main.json) | [15.18 / 89.9](ring/cases/deepseek-centre-main.json) | [14.88 / 66.0](ring/cases/kimi-centre-main.json) |
| 整圈分力 | 细网格 | [14.84 / 84.8](ring/cases/doubao-centre-fine.json) | [14.83 / 84.6](ring/cases/qwen-centre-fine.json) | [15.01 / 未见局部破坏](ring/cases/deepseek-centre-fine.json) | [14.87 / 72.1](ring/cases/kimi-centre-fine.json) |
| 三维面搜索 | 中网格 | [中止 @ 55.6](surface/cases/doubao-centre-main.json) | [中止 @ 56.0](surface/cases/qwen-centre-main.json) | [15.21 / 84.8](surface/cases/deepseek-centre-main.json) | [14.93 / 67.6](surface/cases/kimi-centre-main.json) |
| 三维曲面搜索 | 中网格 | [中止 @ 58.4](smooth/cases/doubao-centre-main.json) | [中止 @ 58.4](smooth/cases/qwen-centre-main.json) | [15.17 / 89.9](smooth/cases/deepseek-centre-main.json) | [14.88 / 66.1](smooth/cases/kimi-centre-main.json) |
| 加密孔壁取样 | 中网格 | [14.95 / 77.0](dense/cases/doubao-centre-main.json) | [14.94 / 76.9](dense/cases/qwen-centre-main.json) | [15.37 / 未见局部破坏](dense/cases/deepseek-centre-main.json) | [14.98 / 66.5](dense/cases/kimi-centre-main.json) |
| 初版轴心 | 粗网格 | [14.85 / 64.7](cases/doubao-centre-coarse.json) | [14.85 / 64.6](cases/qwen-centre-coarse.json) | [15.14 / 79.7](cases/deepseek-centre-coarse.json) | [14.91 / 54.2](cases/kimi-centre-coarse.json) |
| 初版轴心 | 中网格 | [14.86 / 78.3](cases/doubao-centre-main.json) | [14.86 / 77.5](cases/qwen-centre-main.json) | [15.18 / 89.9](cases/deepseek-centre-main.json) | [14.88 / 66.0](cases/kimi-centre-main.json) |
| 初版轴心 | 细网格 | [中止 @ 59.2](cases/doubao-centre-fine.json) | [中止 @ 59.2](cases/qwen-centre-fine.json) | [15.01 / 未见局部破坏](cases/deepseek-centre-fine.json) | [14.87 / 72.1](cases/kimi-centre-fine.json) |

### 右偏 35 mm

| 模型 | 条件 | 豆包 | Qwen | DeepSeek | Kimi |
|---|---|---|---|---|---|
| 实体间距对照 | 中网格 | [11.56 / 未见局部破坏](hull/cases/doubao-right-main.json) | [11.57 / 未见局部破坏](hull/cases/qwen-right-main.json) | [12.62 / 未见局部破坏](hull/cases/deepseek-right-main.json) | [13.09 / 未见局部破坏](hull/cases/kimi-right-main.json) |
| 初版轴心 | 粗网格 | [11.92 / 未见局部破坏](cases/doubao-right-coarse.json) | [11.87 / 未见局部破坏](cases/qwen-right-coarse.json) | [13.36 / 未见局部破坏](cases/deepseek-right-coarse.json) | [13.55 / 未见局部破坏](cases/kimi-right-coarse.json) |
| 初版轴心 | 中网格 | [中止 @ 128.5](cases/doubao-right-main.json) | [中止 @ 129.4](cases/qwen-right-main.json) | [12.75 / 未见局部破坏](cases/deepseek-right-main.json) | [13.03 / 未见局部破坏](cases/kimi-right-main.json) |
| 初版轴心 | 细网格 | [中止 @ 71.2](cases/doubao-right-fine.json) | [中止 @ 77.9](cases/qwen-right-fine.json) | [中止 @ 145.8](cases/deepseek-right-fine.json) | [12.14 / 推杆销局部破坏](cases/kimi-right-fine.json) |

## 撕穿以后，推杆还受到多少力

对照实体间距和整圈分力两种算法。推杆反力取轴向每 0.1 mm 行程平均值的绝对值，再向后平均 10 mm。参照值为首次单元失效以前的最大 10 mm 均值，无失效就取观测最大值。末段为正踩行程的最后 10 mm。推杆反力和脚力分别在不同位置测量，不能混用。

### 实体间距对照

| 条件 | 答卷 | 参照 kN | 150–160 mm 平均 kN | 占参照 | 290–300 mm 平均 N | 持续低于 1% 的行程 mm |
|---|---|---|---|---|---|---|
| 粗网格 | [豆包](hull/cases/doubao-centre-coarse.json) | 58.57 | 1.16 | 2.0% | 13.9 | 165.8 |
| 粗网格 | [Qwen](hull/cases/qwen-centre-coarse.json) | 58.27 | 0.93 | 1.6% | 39.9 | 163.5 |
| 粗网格 | [DeepSeek](hull/cases/deepseek-centre-coarse.json) | 56.71 | 30.22 | 53.3% | — | — |
| 粗网格 | [Kimi](hull/cases/kimi-centre-coarse.json) | 58.81 | 0.46 | 0.8% | 29.1 | 157.8 |
| 中网格 | [豆包](hull/cases/doubao-centre-main.json) | 58.54 | 6.00 | 10.3% | 3.2 | 183.0 |
| 中网格 | [Qwen](hull/cases/qwen-centre-main.json) | 58.42 | 5.89 | 10.1% | 7.3 | 183.4 |
| 中网格 | [DeepSeek](hull/cases/deepseek-centre-main.json) | 60.00 | 6.47 | 10.8% | 21.6 | 196.3 |
| 中网格 | [Kimi](hull/cases/kimi-centre-main.json) | 59.20 | 4.29 | 7.3% | 6.6 | 175.8 |
| 细网格 | [豆包](hull/cases/doubao-centre-fine.json) | 58.40 | 10.29 | 17.6% | 91.6 | 192.0 |
| 细网格 | [Qwen](hull/cases/qwen-centre-fine.json) | 58.39 | 10.25 | 17.6% | 19.0 | 191.1 |
| 细网格 | [DeepSeek](hull/cases/deepseek-centre-fine.json) | 59.25 | 33.78 | 57.0% | — | — |
| 细网格 | [Kimi](hull/cases/kimi-centre-fine.json) | 58.90 | 7.27 | 12.3% | 5.4 | 183.9 |
| 半速 | [豆包](hull/cases/doubao-centre-half_speed.json) | 58.40 | 6.13 | 10.5% | 0.3 | 183.6 |
| 半速 | [Qwen](hull/cases/qwen-centre-half_speed.json) | 58.08 | 6.15 | 10.6% | 0.3 | 184.4 |
| 半速 | [DeepSeek](hull/cases/deepseek-centre-half_speed.json) | 59.76 | 6.70 | 11.2% | 1.7 | 195.5 |
| 半速 | [Kimi](hull/cases/kimi-centre-half_speed.json) | 58.98 | 4.81 | 8.2% | 0.6 | 174.9 |

### 整圈分力

| 条件 | 答卷 | 参照 kN | 150–160 mm 平均 kN | 占参照 | 290–300 mm 平均 N | 持续低于 1% 的行程 mm |
|---|---|---|---|---|---|---|
| 粗网格 | [豆包](ring/cases/doubao-centre-coarse.json) | 58.84 | 0.70 | 1.2% | — | — |
| 粗网格 | [Qwen](ring/cases/qwen-centre-coarse.json) | 58.82 | 0.63 | 1.1% | — | — |
| 粗网格 | [DeepSeek](ring/cases/deepseek-centre-coarse.json) | 59.87 | 2.01 | 3.4% | — | — |
| 粗网格 | [Kimi](ring/cases/kimi-centre-coarse.json) | 58.91 | 0.03 | 0.1% | — | — |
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

### 实体间距对照

| 条件 | 答卷 | 材料状态 | 停止原因 | 末快照 mm | 末快照间距下界 mm |
|---|---|---|---|---|---|
| 粗网格 | [豆包](hull/extended/cases/doubao-centre-coarse.json) | 单侧撕穿 | 到达行程 | 300.4 | 22.28 |
| 粗网格 | [Qwen](hull/extended/cases/qwen-centre-coarse.json) | 单侧撕穿 | 到达行程 | 300.4 | 23.88 |
| 粗网格 | [DeepSeek](hull/extended/cases/deepseek-centre-coarse.json) | 推杆销局部破坏 | 越过推杆位置 | 238.0 | — |
| 粗网格 | [Kimi](hull/extended/cases/kimi-centre-coarse.json) | 单侧撕穿 | 到达行程 | 300.4 | 23.28 |
| 中网格 | [豆包](hull/extended/cases/doubao-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 21.38 |
| 中网格 | [Qwen](hull/extended/cases/qwen-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 22.20 |
| 中网格 | [DeepSeek](hull/extended/cases/deepseek-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 20.84 |
| 中网格 | [Kimi](hull/extended/cases/kimi-centre-main.json) | 单侧撕穿 | 到达行程 | 300.2 | 26.13 |
| 细网格 | [豆包](hull/extended/cases/doubao-centre-fine.json) | 单侧撕穿 | 到达行程 | 300.4 | 23.37 |
| 细网格 | [Qwen](hull/extended/cases/qwen-centre-fine.json) | 单侧撕穿 | 到达行程 | 300.4 | 26.45 |
| 细网格 | [DeepSeek](hull/extended/cases/deepseek-centre-fine.json) | left局部破坏 | 越过推杆位置 | 238.2 | — |
| 细网格 | [Kimi](hull/extended/cases/kimi-centre-fine.json) | 单侧撕穿 | 到达行程 | 300.4 | 24.16 |
| 半速 | [豆包](hull/extended/cases/doubao-centre-half_speed.json) | 单侧撕穿 | 到达行程 | 300.1 | 20.34 |
| 半速 | [Qwen](hull/extended/cases/qwen-centre-half_speed.json) | 单侧撕穿 | 到达行程 | 300.1 | 21.09 |
| 半速 | [DeepSeek](hull/extended/cases/deepseek-centre-half_speed.json) | 单侧撕穿 | 到达行程 | 300.1 | 19.48 |
| 半速 | [Kimi](hull/extended/cases/kimi-centre-half_speed.json) | 单侧撕穿 | 到达行程 | 300.1 | 24.12 |

中网格正踩的[逐帧推杆销脱开证据](hull/extended/separation.json)分开计算整根销与全部仍承载的踏板金属。只有首次找到分离平面后每张快照都能证明分开，才记为持续到末帧。间隔未采样的运动仍有不确定性。

| 实体间距对照 | 首张确认行程 mm | 已确认快照数 | 持续到末帧 | 末帧间距下界 mm | 末 10 mm 推杆反力 N |
|---|---|---|---|---|---|
| DeepSeek | 247.9 | 14 | 是 | 20.84 | 21.6 |
| 豆包 | 243.1 | 15 | 是 | 21.38 | 3.2 |
| Kimi | 229.2 | 18 | 是 | 26.13 | 6.6 |
| Qwen | 242.2 | 15 | 是 | 22.20 | 7.3 |

## 数值检查

2000 N 与原 CalculiX 单向承压工况按同一测点对照。按模型汇总四家正踩和右偏共八次。低载差值越小，只说明这一段越接近参照计算。

| 接触模型 | 踏面位移差 | 推杆反力差 | 最大合力不平衡 N |
|---|---|---|---|
| [初版轴心](validation.json) | +0.19% 至 +0.57% | -0.17% 至 -0.11% | 4.5 |
| [整圈分力](ring/proof.json) | +0.19% 至 +0.57% | -0.17% 至 -0.11% | 4.5 |
| [三维面搜索](surface/proof.json) | +2.51% 至 +4.17% | +2.42% 至 +2.77% | 4.5 |
| [三维曲面搜索](smooth/proof.json) | +0.18% 至 +0.56% | -0.17% 至 -0.10% | 4.5 |
| [加密孔壁取样](dense/proof.json) | +0.19% 至 +0.58% | -0.17% 至 -0.11% | 4.5 |
| [实体间距对照](hull/proof.json) | +0.19% 至 +0.57% | -0.17% 至 -0.11% | 4.5 |

| 中网格正踩最大值 | 有效条数 | 峰值动能占内力功 | 峰值力不平衡 | 5 mm 后最大功差占比 |
|---|---|---|---|---|
| 实体间距对照 | 4 | 0.256% | 0.960% | 0.014% |
| 整圈分力 | 4 | 0.233% | 1.038% | 0.002% |
| 三维面搜索 | 2 | 0.215% | 2.064% | 0.002% |
| 三维曲面搜索 | 2 | 0.233% | 1.042% | 0.002% |
| 加密孔壁取样 | 4 | 0.229% | 1.475% | 0.002% |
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
| 加密孔壁取样 | DeepSeek | 40 | 160.2 | 0.000 | — |
| 加密孔壁取样 | 豆包 | 44 | 160.2 | 0.000 | 0.000 |
| 加密孔壁取样 | Kimi | 44 | 160.2 | 0.000 | 0.000 |
| 加密孔壁取样 | Qwen | 42 | 160.2 | 0.000 | 0.000 |
| 实体间距对照 | DeepSeek | 77 | 300.2 | 0.000 | 0.000 |
| 实体间距对照 | 豆包 | 78 | 300.2 | 0.000 | 0.000 |
| 实体间距对照 | Kimi | 78 | 300.2 | 0.000 | 0.000 |
| 实体间距对照 | Qwen | 78 | 300.2 | 0.000 | 0.000 |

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

### 两根销轴和踏板实体间的附加约束

沿用整圈分力，另对存活的臂、踏面与两根销轴的实体凸包逐步检查。间距不足 0.04 mm 时增加短程斥力。该附加约束只用来检查接触近似对结果的影响。表内间距来自离散步的投影下界，未在步间进行连续碰撞检测。单对附加力是某一对单元的力，不能当成脚力。

| 算例 | 行程上限 mm | 异常码 | 首个激活步 | 最小间距下界 mm | 单对附加力最大值向上取整 N | 结果 |
|---|---|---|---|---|---|---|
| [deepseek-centre-coarse](hull/cases/deepseek-centre-coarse.json) | 160 | 0 | 145292 | 0.025598 | 9237 | 推杆销局部破坏 |
| [deepseek-centre-fine](hull/cases/deepseek-centre-fine.json) | 160 | 0 | 1059457 | 0.037748 | 425 | 未见局部破坏 |
| [deepseek-centre-half_speed](hull/cases/deepseek-centre-half_speed.json) | 160 | 0 | 516805 | 0.031371 | 3060 | 单侧撕穿 |
| [deepseek-centre-hard](hull/cases/deepseek-centre-hard.json) | 160 | 0 | 315189 | 0.024271 | 2681 | 未见局部破坏 |
| [deepseek-centre-long](hull/cases/deepseek-centre-long.json) | 160 | 0 | 318425 | 0.022963 | 3632 | 未见局部破坏 |
| [deepseek-centre-main](hull/cases/deepseek-centre-main.json) | 160 | 0 | 318425 | 0.031286 | 2923 | 单侧撕穿 |
| [deepseek-centre-short](hull/cases/deepseek-centre-short.json) | 160 | 0 | 318425 | 0.034035 | 2115 | 单侧撕穿 |
| [deepseek-centre-small_step](hull/cases/deepseek-centre-small_step.json) | 160 | 0 | 477636 | 0.031859 | 2731 | 单侧撕穿 |
| [deepseek-centre-soft](hull/cases/deepseek-centre-soft.json) | 160 | 0 | 323800 | 0.031109 | 2657 | 单侧撕穿 |
| [deepseek-right-main](hull/cases/deepseek-right-main.json) | 160 | 0 | 526511 | 0.024517 | 3124 | 未见局部破坏 |
| [doubao-centre-coarse](hull/cases/doubao-centre-coarse.json) | 160 | 0 | 133812 | 0.028815 | 6923 | 单侧撕穿 |
| [doubao-centre-fine](hull/cases/doubao-centre-fine.json) | 160 | 0 | 290800 | 0.030192 | 1199 | 单侧撕穿 |
| [doubao-centre-half_speed](hull/cases/doubao-centre-half_speed.json) | 160 | 0 | 300310 | 0.026156 | 2039 | 单侧撕穿 |
| [doubao-centre-hard](hull/cases/doubao-centre-hard.json) | 160 | 0 | 222575 | 0.024743 | 2466 | 单侧撕穿 |
| [doubao-centre-long](hull/cases/doubao-centre-long.json) | 160 | 0 | 211155 | 0.025861 | 2840 | 单侧撕穿 |
| [doubao-centre-main](hull/cases/doubao-centre-main.json) | 160 | 0 | 211155 | 0.026105 | 2031 | 单侧撕穿 |
| [doubao-centre-short](hull/cases/doubao-centre-short.json) | 160 | 0 | 211155 | 0.027234 | 2324 | 单侧撕穿 |
| [doubao-centre-small_step](hull/cases/doubao-centre-small_step.json) | 160 | 0 | 316733 | 0.026390 | 2080 | 单侧撕穿 |
| [doubao-centre-soft](hull/cases/doubao-centre-soft.json) | 160 | 0 | 199127 | 0.027420 | 2002 | 单侧撕穿 |
| [doubao-right-main](hull/cases/doubao-right-main.json) | 160 | 0 | 241008 | 0.023426 | 2653 | 未见局部破坏 |
| [kimi-centre-coarse](hull/cases/kimi-centre-coarse.json) | 160 | 0 | 143301 | 0.026837 | 12072 | 单侧撕穿 |
| [kimi-centre-fine](hull/cases/kimi-centre-fine.json) | 160 | 0 | 756088 | 0.033521 | 1185 | 单侧撕穿 |
| [kimi-centre-half_speed](hull/cases/kimi-centre-half_speed.json) | 160 | 0 | 504852 | 0.032055 | 2665 | 单侧撕穿 |
| [kimi-centre-hard](hull/cases/kimi-centre-hard.json) | 160 | 0 | 331181 | 0.028024 | 2878 | 单侧撕穿 |
| [kimi-centre-long](hull/cases/kimi-centre-long.json) | 160 | 0 | 313869 | 0.029874 | 3397 | 单侧撕穿 |
| [kimi-centre-main](hull/cases/kimi-centre-main.json) | 160 | 0 | 313869 | 0.031579 | 2789 | 单侧撕穿 |
| [kimi-centre-short](hull/cases/kimi-centre-short.json) | 160 | 0 | 313869 | 0.031933 | 2504 | 单侧撕穿 |
| [kimi-centre-small_step](hull/cases/kimi-centre-small_step.json) | 160 | 0 | 470800 | 0.031806 | 2612 | 单侧撕穿 |
| [kimi-centre-soft](hull/cases/kimi-centre-soft.json) | 160 | 0 | 297557 | 0.031449 | 2622 | 单侧撕穿 |
| [kimi-right-main](hull/cases/kimi-right-main.json) | 160 | 0 | 563972 | 0.029532 | 3231 | 未见局部破坏 |
| [qwen-centre-coarse](hull/cases/qwen-centre-coarse.json) | 160 | 0 | 133817 | 0.028192 | 7038 | 单侧撕穿 |
| [qwen-centre-fine](hull/cases/qwen-centre-fine.json) | 160 | 0 | 290886 | 0.030251 | 1179 | 单侧撕穿 |
| [qwen-centre-half_speed](hull/cases/qwen-centre-half_speed.json) | 160 | 0 | 300405 | 0.026073 | 2055 | 单侧撕穿 |
| [qwen-centre-hard](hull/cases/qwen-centre-hard.json) | 160 | 0 | 222520 | 0.024950 | 2454 | 单侧撕穿 |
| [qwen-centre-long](hull/cases/qwen-centre-long.json) | 160 | 0 | 211201 | 0.025867 | 2899 | 单侧撕穿 |
| [qwen-centre-main](hull/cases/qwen-centre-main.json) | 160 | 0 | 211201 | 0.025910 | 2024 | 单侧撕穿 |
| [qwen-centre-short](hull/cases/qwen-centre-short.json) | 160 | 0 | 211201 | 0.027481 | 2019 | 单侧撕穿 |
| [qwen-centre-small_step](hull/cases/qwen-centre-small_step.json) | 160 | 0 | 316800 | 0.026367 | 2067 | 单侧撕穿 |
| [qwen-centre-soft](hull/cases/qwen-centre-soft.json) | 160 | 0 | 199203 | 0.027279 | 1967 | 单侧撕穿 |
| [qwen-right-main](hull/cases/qwen-right-main.json) | 160 | 0 | 252296 | 0.023367 | 2682 | 未见局部破坏 |
| [deepseek-centre-coarse](hull/extended/cases/deepseek-centre-coarse.json) | 300 | 0 | 145292 | 0.025498 | 9237 | 推杆销局部破坏 |
| [deepseek-centre-fine](hull/extended/cases/deepseek-centre-fine.json) | 300 | 0 | 1059457 | 0.037748 | 425 | left局部破坏 |
| [deepseek-centre-half_speed](hull/extended/cases/deepseek-centre-half_speed.json) | 300 | 0 | 516805 | 0.031371 | 3060 | 单侧撕穿 |
| [deepseek-centre-main](hull/extended/cases/deepseek-centre-main.json) | 300 | 0 | 318425 | 0.031286 | 2923 | 单侧撕穿 |
| [doubao-centre-coarse](hull/extended/cases/doubao-centre-coarse.json) | 300 | 0 | 133812 | 0.028815 | 6923 | 单侧撕穿 |
| [doubao-centre-fine](hull/extended/cases/doubao-centre-fine.json) | 300 | 0 | 290800 | 0.030192 | 1310 | 单侧撕穿 |
| [doubao-centre-half_speed](hull/extended/cases/doubao-centre-half_speed.json) | 300 | 0 | 300310 | 0.026156 | 2039 | 单侧撕穿 |
| [doubao-centre-main](hull/extended/cases/doubao-centre-main.json) | 300 | 0 | 211155 | 0.026105 | 2031 | 单侧撕穿 |
| [kimi-centre-coarse](hull/extended/cases/kimi-centre-coarse.json) | 300 | 0 | 143301 | 0.026837 | 12072 | 单侧撕穿 |
| [kimi-centre-fine](hull/extended/cases/kimi-centre-fine.json) | 300 | 0 | 756088 | 0.033521 | 1185 | 单侧撕穿 |
| [kimi-centre-half_speed](hull/extended/cases/kimi-centre-half_speed.json) | 300 | 0 | 504852 | 0.032055 | 2665 | 单侧撕穿 |
| [kimi-centre-main](hull/extended/cases/kimi-centre-main.json) | 300 | 0 | 313869 | 0.031579 | 2789 | 单侧撕穿 |
| [qwen-centre-coarse](hull/extended/cases/qwen-centre-coarse.json) | 300 | 0 | 133817 | 0.028192 | 7038 | 单侧撕穿 |
| [qwen-centre-fine](hull/extended/cases/qwen-centre-fine.json) | 300 | 0 | 290886 | 0.030251 | 1179 | 单侧撕穿 |
| [qwen-centre-half_speed](hull/extended/cases/qwen-centre-half_speed.json) | 300 | 0 | 300405 | 0.026073 | 2055 | 单侧撕穿 |
| [qwen-centre-main](hull/extended/cases/qwen-centre-main.json) | 300 | 0 | 211201 | 0.025910 | 2024 | 单侧撕穿 |

异常码为零只表示附加间距算法没有触发保护。原有网格和接触检查仍可中止计算。遇到中止时，诊断统计可能包含被拒绝的最后批次，不能作断裂判定。

用 CPU 再检查[两根销轴与臂、踏面的空间间距](hull/spacing.json)。这里只对照中网格正踩的离散快照，包括初始状态和已发布的延长段。表内数值是扣除取整余量后的保守下界。大于零就能将两个集合分开，零表示不能确认。

| 答卷 | 快照数 | 两根销均无金属穿透的快照 | 主轴间距下界最小值 mm | 推杆销间距下界最小值 mm |
|---|---|---|---|---|
| DeepSeek | 77 | 77 | 0.00336 | 0.00301 |
| 豆包 | 78 | 78 | 0.00309 | 0.00302 |
| Kimi | 78 | 78 | 0.00488 | 0.00301 |
| Qwen | 78 | 78 | 0.00322 | 0.00302 |

虚拟衬套仍可在金属表面隔开时传力。此项只检查金属有没有互相穿过。它不能确定推杆是否脱开、踏板是否断裂或实际刹车能否工作。

## 用公开拉伸试验检验材料假设

第一组用同一来源的试验数值设置曲线，属于回算。起始截面轻微减薄用于确定缩颈位置。首个单元退出时的标距应变与文献断后值含义不同。

| 试样 | 速度 mm/ms | 减薄 % | 来源峰值 MPa | 回算峰值 MPa | 来源断裂应变 % | 首个退出时应变 % |
|---|---|---|---|---|---|---|
| S355 | 1.0 | 0.10 | 565 | 565.4 | 40.0 | 39.9 |
| S690Q | 1.0 | 0.10 | 785 | 785.8 | 14.5 | 14.3 |
| S355 | 0.5 | 0.10 | 565 | 565.2 | 40.0 | 39.8 |
| S690Q | 0.5 | 0.10 | 785 | 785.3 | 14.5 | 14.2 |
| S355 | 1.0 | 0.05 | 565 | 565.5 | 40.0 | 39.9 |
| S690Q | 1.0 | 0.05 | 785 | 786.0 | 14.5 | 14.4 |
| S355 | 1.0 | 0.20 | 565 | 565.0 | 40.0 | 39.8 |
| S690Q | 1.0 | 0.20 | 785 | 785.1 | 14.5 | 14.3 |

第二组为独立论文中的 S355MC 带方孔试样，直接沿用踏板 S 参数。下表用净截面名义应力比较，行程是整个试样的延长量。首损和完全分开分别用事件前后两次记录的行程夹住，读数向外取整到 0.001 mm。即使峰值接近，也不能把该误差套用到踏板。

| 圆角 mm | 网格 | 速度 mm/ms | 来源峰值 MPa | 计算峰值 MPa | 相对偏差 | 首损 mm | 分开 mm | 结束 |
|---|---|---|---|---|---|---|---|---|
| [R2](perforated/R2-G1-v0.3.json) | 1 | 0.3 | 464.0 | 474.5 | 2.27% | 8.448–8.457 | 11.478–11.487 | separated |
| [R2](perforated/R2-G1-v0.6.json) | 1 | 0.6 | 464.0 | 474.6 | 2.28% | 8.444–8.461 | 11.490–11.507 | separated |
| [R2](perforated/R2-G2-v0.6.json) | 2 | 0.6 | 464.0 | 475.6 | 2.50% | 11.827–11.837 | 17.048–17.058 | separated |
| [R4](perforated/R4-G1-v0.3.json) | 1 | 0.3 | 462.0 | 476.3 | 3.09% | 8.290–8.299 | 10.554–10.563 | separated |
| [R4](perforated/R4-G1-v0.6.json) | 1 | 0.6 | 462.0 | 476.3 | 3.09% | 8.279–8.295 | 10.550–10.567 | separated |
| [R4](perforated/R4-G2-v0.6.json) | 2 | 0.6 | 462.0 | 477.2 | 3.29% | 11.178–11.187 | 15.856–15.865 | separated |

[来源、方法、材料差异与限制](../../FRACTURE.md)应连同结果阅读。工装和答案都是虚拟的，任何表格都不能替代零件台架验证。
