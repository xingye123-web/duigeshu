# 对个数 · 查数 0.2.3

在本目录用 Python 3.12 运行。无第三方依赖，无网络访问。UTF-8 输入可为一条记录或数组，输出与输入一一对应。接入时将本目录加入模块路径，调用 `from check import check` 和 `check(record)`。

```sh
python -B -m unittest -q
python -B check.py examples.json
```

也可从标准输入读取 JSON。每条记录都要有 `kind`、`source`（出处及页表位置）和 `reported`（原样字符串，保留末尾零，profile 用分子分母代替，onesample 用 reported_t 和 reported_d 代替）。输出固定六字段，见示例。支持 22,309 等标准千分位和全角数字、负号、小数点、百分号。分组含糊时返回“无法核验”。

| kind | 输入及判定 |
|---|---|
| onesample | mean、sd（样本标准差，须大于零）、n（整数，至少 2）、reference（固定检验值）、reported_t、reported_d。按有符号的单样本 Cohen’s d = (mean − reference) / sd，t = d × √n 同时核对两项。 |
| change | before、after、reported。变化率 = (after − before) / before。报告值 "0.25" 和 "25%" 等价，下降用负号。基期为零时无法核验。 |
| reconcile | total、excluded 数组、reported。总人数减去互斥的剔除项。若剔除项可能重叠，传 disjoint=false。 |
| percentage | part、total。reported 用百分数，如 "23.6%"。按末位四舍五入，裸数若只匹配小数写法（40/100 报 0.40），返回“无法核验”。 |
| pvalue | test 取 t、F、chi2 或 r。stat 为统计量，df 为自由度，F 用 [分子自由度,分母自由度]。Pearson r 使用 n−2。t 和 r 默认 two-sided，可传 tail 为 greater 或 less。F 和卡方只取右尾。支持 "p<0.001"。 |
| grim | n、integer_data=true。检查等权整数观测能否得到所报均值。加权数据传 weighted=true。 |
| errorbar | values 为原始重复值，reported 为误差半长。比较样本标准差、标准误、以均值为中心的平均绝对偏差及双侧 95% t 置信区间半宽（独立重复，df=n−1，临界值乘 SE）。重合时返回“无法核验”，并注明“分不出来”。 |
| profile | metric 取 prevalence、male、mortality 或 subsample。part、total 计算百分比。算式按四舍五入显示两位小数，区间比较始终使用未舍入值。reference 需含独立 source、同名 metric、low_pct、high_pct、database、population、denominator、time_window、definition、basis 和 comparable=true（见示例 6）。兼容顶层 comparable，任一处不为真或显式口径冲突时暂缓判断。缺失字段逐项提示，不自动设阈值。若上下界为舍入后的展示值，传 reference.rounded_bounds=true，并用字符串保留末尾零。仅因端点舍入越界时暂缓判断。默认按精确范围核验。 |

**单样本与变化率**　两类都需给全字段。保留原文小数位，尤其是末尾零。均值、SD、前后值及报告值按末位正负半个单位取闭区间，n 与固定参照值视为精确。按原数计算后四舍五入相符为“吻合”。仅在舍入范围内相容时返回“无法核验”。t 和 d 必须可由同一组输入得到，若仅符号方向有异也先复核。单样本检验须确认检验设计及固定参照值，不能默认中点为零。变化率须使用同一指标、同一单位的前后数值，包装尺寸不能直接替代每托盘装载量。裸数按小数比率处理，仅百分数解释可行时提示核对单位。

**判定边界**　圈图识别由上游负责。传入 read_flags 标记疑似丢指数、负号或错列，或用 original 字典提供独立核对的原文字段。任一异常都阻止报警。只有复核完毕才传 verified=true，否则计算有差异时先返回“无法核验”。p 值另查统计量末位舍入、同方向单侧与双侧、常见自由度写法。只有等式才尝试 p 翻倍或减半。明确指定的尾型优先。stat_rounded=false 表示统计量精确。替代解释只提示复查。极端尾部、超出精度和不支持的检验不宜直接据此判断。

**例题与归属**　examples.json 前五项来自团队提供的开发题，DOI 为团队标注，未独立复核原文。其余为合成测试。核验算术不等于核实原始数据。代码与测试由 Zile Codex 编写。外部交叉测试使用 SciPy，运行本模块无需安装。AStudio 原生执行记录另行留存。

## 公开自测

运行 python -B -m unittest -v test_public。九组包括加减、比例、t、F、卡方、Pearson r、GRIM、误差棒和人群对照。每组前五道为与给定条件不一致的合成记录，后五道为可解释或证据不足的合成记录。题目与预期结论都在 test_public.py 内，不计入正式盲测。首次整理时已补上人群题缺失的 metric，并排除了能由 F 自由度互换解释的歧义反例。
