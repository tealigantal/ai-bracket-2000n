# 四家 AI，给同一辆虚拟 MPV 设计制动踏板总成

**第二轮正在搭建台架，尚未收稿。** 豆包、Qwen、DeepSeek、Kimi 共用安装空间、踩踏位置、输出接口、材料库和单套成本上限。统一用计算脚本复核成本，单价以比赛积分表示。先核对机构、变形和数值可靠性，节省的积分不能抵消任何一项超限。

这一轮从踏面一直测到车身安装处。此前的单片支架试验、视频、成绩及算例已从当前版本移出，保留 Git 历史供查证。旧榜不能用来推断总成表现。正式发题前将公布完整题面、计价公式和对照试验。

## 当前进度

已公开[结构和计价方案](METHOD.md)、[预算分布](results/budget.json)及[参考总成三档网格数据](results/checks/reference)。在中行程锁住输出端，踏面中心施力 2000 N。粗、中、细网格位移依次为 1.318061、1.324335、1.326355 mm。中细差约 0.15%。三档推杆反力幅值均为 8000 N 左右。这里只核验了静力参考件，未评定参赛作品。

在 Python 3.12、NumPy、SciPy 环境运行 `python -m unittest -v` 和 `python budget.py` 可复核基础测试与计价。将环境变量 `CCX` 指向 CalculiX 2.24 可执行程序后，运行 `python bench.py reference --cases reference --levels 1 2 3`，记录写入 `work/replay`。离线复算不会调用任何模型。

## 试验依据及边界

- [GB 21670—2025](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=5CC330073FDA2E395D2554FEFC1256DF) 的[公开条文](https://www.huaxiajianyan.com/ueditor/php/upload/file/20250904/1756946195992205.pdf)中，5.2.2 j）与 7.4.2.2 涉及制动踏板和支架强度及检查。表 3 的 65–500 N 属于整车 O 型制动性能试验，本项目不测制动距离或整车减速度。
- [QC/T 788—2018](https://std.samr.gov.cn/hb/search/stdHBDetailed?id=8B1827F26987BB19E05397BE0A0AB44A) 面向机械铰接式金属踏板装置。依据[公开条文摘录](https://www.gb-gbt.com/PDF/Chinese.aspx/QCT788-2018)，拟模拟中行程约束、正反向位移、踏面预载置零和 5 次加载卸载。4.4、6.4 要求考察永久变形（≤5 mm）并检查裂纹和损坏。1500±20 N 见[第一财经](https://m.yicai.com/news/103386641.html)与[每日经济新闻](https://www.nbd.com.cn/articles/2026-10-10/4600689.html)的转述，尚未核得正式表 2 原表。
- 2000 N、偏踩和更高载荷属于附加挑战。预算、排序和未获原表确认的加载档均单独标明。若没有经过标定的破坏模型和实物检查，断裂情况记为未验证。求解中断不算踩断。

仅用于虚拟教学。没有真实车型图纸或样件，也不涉及供应商报价、实车、制造、采购、认证及安全建议。收稿入口在题面冻结前不启用。
