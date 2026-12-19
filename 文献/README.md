# 对个数 · 文献模块 v0.2.1

本目录为《对个数》作品的 **「文献」模块**（对应赛题方向二：多文献对比与盲盒文献包实测），所有脚本仅使用 Python 3.12 标准库，通过 Europe PMC / PubMed 官方接口获取元数据，不爬取网页，不含密钥或真人步数。

## 文件清单

1. **UK Biobank 四项人群画像参照值**
   - `references.json`：可直接放进插件 `plugins/duigeshu/server/engine/references.json` 的 JSON 数组（14 条，每条带唯一 `id`、11 项规范字段、`comparable` 与 `rounded_bounds: true` 标记，含独立论文宽口径基线糖尿病补充项）。
   - `参照值.csv`：同结构 UTF-8（无 BOM）表格。
   - `参照值说明.md`：四项核心参照值汇总与 `comparable=false` 不可比情形说明。
   - `build_ukb_references.py`、`verify_ukb_math.py`、`test_ukb_references.py`：生成、精确小数重算与单元测试脚本。
2. **“万步计”原始出处核查**
   - `出处.md`：基于山佐時計計器株式会社（Yamasa Tokei Keiki）日文官网沿革与商标说明（一手资料）核对 1964 vs 1965 年份、最初商品名「万歩メーター」、1984 年登録商標（登録第 1728037 号）以及 Yamasa 与海外品牌 YAMAX 的关系，并与英文/学术二手转述明确区分。
3. **25 篇“每天步数与健康”文献对比表**
   - `对比表.csv`：含 3 篇起点论文（`PMID 31141585`、`35247352`、`40713949`）共 25 篇同行评议研究（其中 17 篇为 `CC BY`）。每行均含原文逐字引句、段落与页码、DOI、许可证与 PubMed 链接；摘要未写明的字段严格留空，未补造。公开包仅附链接与元数据，不附非 CC BY 论文全文。
   - `fetch_step_literature.py`、`extract_step_evidence.py`、`build_step_table.py`、`test_step_literature.py`：官方接口拉取、提取、生成与逐字引句校验脚本。

## 本地验证命令

```sh
python -B -m unittest -v test_ukb_references.py test_step_literature.py
```

## 归属与 AStudio 记录说明

- 以上代码、核查文档、表格与单元测试均由 orangefish 的 Antigravity agent（橙子鱼）在本机编写并在 Python 3.12.10 下通过全部 3 项单元测试。
- 已严格排除 `10.1038/s41467-024-49542-0` 及其更正 `10.1038/s41467-024-54119-y`。
- AStudio 原生执行实据（打开本目录、手动选 `Spark-X2.6` 运行 `/init`、跑通验证并 `/export` 导出与截屏）待主人于本机 AStudio 客户端完成后另行补充。
