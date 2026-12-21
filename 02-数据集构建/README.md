# 02 数据集构建

本阶段把采集到的 occurrence 记录重构为“一次观鸟清单一行”的建模表，做质量审计、清洗、候选数据集比较和探索性分析（EDA）。

## 1. 任务

- 输入：`data/interim/` 下的 occurrence、iNaturalist 记录和天气表。
- 输出：清单级基础表 `data/processed/analysis_base.csv`（582 行、34 列）、6 套候选数据集、最终数据集 `data/processed/datasets/final_dataset.csv`、EDA 图表与数据集报告。

## 2. 标签定义

同一次清单（同一 `eventID`）中记录到目标物种记为 1；未记录到、但该清单物种数 ≥ 2 记为 0。

这样得到的 0 是“在同一次包含多种鸟的有效观察中没有发现”，属于真实负样本，而不是伪缺席。只记录到 1 个物种的 176 次清单被视为不完整观察，整体剔除（758 → 582）。

## 3. 数据质量审计

| 指标 | 数值 |
|---|---:|
| 原始 occurrence | 8 327 |
| 清洗后 occurrence | 8 172 |
| 剔除（缺少物种名） | 155 |
| 重复 `gbif_id` | 0 |
| 重复「清单 × 物种」 | 32 |
| 无效日期 / 坐标 | 0 / 0 |
| 原始清单数 | 760 |
| 清洗后清单数 | 758 |
| 物种数 | 336 |
| 只记录 1 个物种的清单 | 176 |
| 建模用清单 | 582 |
| 天气匹配率 | 100%（582/582） |
| iNaturalist 覆盖清单比例 | 75.6%（440/582） |

标签阳性数（582 条清单中）：红耳鹎 399（68.6%）、池鹭 196（33.7%）、白鹡鸰 288（49.5%）。池鹭正例偏少，后续评估以 PR-AUC 为主。

## 4. 6 套候选数据集

| 数据集 | 设计依据 | 行数 | 网格数 | 说明 |
|---|---|---:|---:|---|
| A_all | 全量参照 | 582 | 128 | 保留全部年份与网格 |
| B_recent | 2023 年后记录占绝大多数 | 410 | 85 | 降低早期采样制度变化影响 |
| C_recent_core | 低努力清单出现率偏低 | 313 | 64 | 只保留物种数 ≥ 5、个体数 ≥ 5 的清单 |
| D_inat_supported | 用第二数据源检验覆盖偏差 | 263 | 37 | 只保留 iNaturalist 有记录的网格 |
| E_deploy | 模拟真实部署条件 | 582 | 128 | 移除观测努力字段 |
| F_spatial_core | 样本集中在少数网格 | 269 | 26 | 只保留同网格至少 3 次清单 |

最终选择 **A_all**：582 条清单、2011–2025 年完整时间覆盖、训练样本最多；它同时保留观测努力字段，可以在建模阶段做“加/不加观测努力”的对照。C_recent_core、E_deploy 作为敏感性数据集保留。

## 5. 数据划分

按时间切分，避免“随机切分看起来很好、换一年就失效”：

| 划分 | 年份 | 清单数 | 红耳鹎阳性率 | 池鹭阳性率 | 白鹡鸰阳性率 |
|---|---|---:|---:|---:|---:|
| 训练 | ≤ 2023 | 220 | 70.0% | 36.4% | 50.9% |
| 验证 | 2024 | 114 | 61.4% | 22.8% | 46.5% |
| 测试 | 2025 | 248 | 70.6% | 36.3% | 49.6% |

划分结果写入 `data/processed/datasets/split_assignments.csv`，训练、调参、模型选择只使用训练集与验证集，2025 年测试集只在最终测试时使用一次。

## 6. EDA 的 7 个问题

1. 各年样本量是否均衡？目标物种出现率是否随时间变化？
2. 观鸟活动与目标物种出现率是否有明显季节差异？
3. 观测努力较低的清单，目标物种出现率是否被系统性低估？
4. 样本在空间上是否均匀覆盖南宁市？
5. 天气是否与目标物种出现率相关？
6. 第二数据源 iNaturalist 能覆盖多少 eBird 清单网格？
7. 三个目标物种的标签分布是否均衡？

结论摘要：记录集中在少数热门公园（前 23% 网格占 23% 以上的清单），10 月至次年 1 月记录偏多；低努力清单的目标出现率明显偏低，说明必须区分“鸟少”和“看得少”；天气变量与出现率相关但解释力有限。

## 7. 代码说明

| 文件 | 作用 |
|---|---|
| `代码/build_dataset.py` | 指南一：occurrence → 清单表，生成 3 个 0/1 标签 |
| `代码/build_analysis_dataset.py` | 质量审计、清洗、天气与 iNaturalist 整合 |
| `代码/make_candidates.py` | 生成 6 套候选数据集并写出最终数据集与划分 |
| `代码/eda.py` | 7 个 EDA 问题、图表与结论 |
| `代码/make_dataset_report.py` | 生成 `docs/数据集报告.docx` |
| `代码/dashboard_streamlit.py` | 阶段一的简易数据浏览页面（可选，需 `pip install streamlit`） |

## 8. 运行方式

```bash
# 1. 质量审计 + 清单重构 + 天气/iNaturalist 整合
python "02-数据集构建/代码/build_analysis_dataset.py"

# 2. 生成并比较 6 套候选数据集，选定最终数据集
python "02-数据集构建/代码/make_candidates.py" --final A_all

# 3. 7 个 EDA 问题与图表
python "02-数据集构建/代码/eda.py"

# 4. 生成数据集报告 DOCX
python "02-数据集构建/代码/make_dataset_report.py"
```

## 9. 本阶段产出

| 路径 | 内容 |
|---|---|
| `data/processed/analysis_base.csv` | 清洗、整合后的清单级基础数据（582×34） |
| `data/processed/datasets/candidate_*.csv` | 6 套候选数据集 |
| `data/processed/datasets/final_dataset.csv` | 最终建模数据集 |
| `data/processed/datasets/split_assignments.csv` | 训练/验证/测试划分 |
| `reports/audit_metrics.json` | 数据质量审计指标 |
| `reports/candidate_summary.csv` | 候选数据集比较表 |
| `reports/field_dictionary.csv` | 字段说明 |
| `reports/eda_findings.json` | 7 个 EDA 问题的结论 |
| `reports/figures/` | EDA 图表 |
| `docs/数据集报告.docx` | 阶段二报告 |
| `docs/数据集说明.md` | 最终数据集字段与读取方式 |
