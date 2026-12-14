# 南宁城市观鸟地图

> 代码仓库：https://github.com/Samambaia222/nanning-bird-map

开题报告：[docs/开题报告.docx](docs/开题报告.docx) · 数据集报告：[docs/数据集报告.docx](docs/数据集报告.docx) · 建模实验报告：[docs/建模实验报告.docx](docs/建模实验报告.docx)

基于 eBird 观鸟清单的城市鸟类出现概率预测。课程项目，研究区为广西南宁市，目标物种为**红耳鹎、池鹭、白鹡鸰**。

项目重点不是训练复杂模型，而是处理公民科学数据中的三个问题：

1. 观测努力偏差：热门公园记录多，不代表鸟真的更多；
2. 空间自相关：相邻公园不能随机打散到训练集和测试集；
3. 真实负样本：同一次观鸟清单中没有记录到目标鸟，可以作为 0，而不是伪缺席。

## 当前实现范围

- [x] eBird（经 GBIF）occurrence 数据分页采集与本地缓存
- [x] iNaturalist 研究级鸟类记录采集
- [x] Open-Meteo 历史天气采集
- [x] 按 `eventID` 重构“一次观鸟清单一行”的数据表
- [x] 生成红耳鹎、池鹭、白鹡鸰三个 0/1 标签
- [x] Logistic 回归、随机森林、LightGBM 基线训练与指标输出
- [x] Streamlit 观鸟地图演示页
- [x] 数据质量审计、清洗与多源整合
- [x] 6 套候选数据集构建与比较
- [x] 7 个 EDA 问题、图表与数据集报告
- [x] 指南三：5 种模型比较、验证集调参、数据方案比较、案例分析与稳定性检验
- [x] 2025 年最终测试、6 个入选模型保存与建模实验报告
- [ ] OpenStreetMap 生境特征（公园、水域、绿地、到邕江距离）
- [ ] 空间分块交叉验证与概率校准
- [ ] 面向任意“日期 + 公园”的在线预测接口

## 数据源

| 数据源 | 用途 | 入口 |
|---|---|---|
| eBird Observation Dataset（经 GBIF） | 主数据：清单、物种、坐标、日期 | GBIF Occurrence API |
| iNaturalist | 补充与外部验证 | iNaturalist Observations API |
| Open-Meteo Historical Weather | 天气特征 | Open-Meteo Archive API |
| OpenStreetMap | 生境特征（后续） | Overpass API / Nominatim |

eBird 数据通过 GBIF 的公开 API 获取，`datasetKey` 为 `4fa7b334-ce0d-4e88-aaae-2e0c138d049e`，南宁市行政区筛选使用 GADM `CHN.7.11_1`。iNaturalist 使用 `place_id=27917`。

## 目录结构

```text
nanning-bird-map/
├── app.py                     # Streamlit 观鸟地图
├── requirements.txt
├── README.md
├── docs/
│   ├── 开题报告.docx           # 指南一报告
│   ├── 数据集报告.docx         # 指南二报告
│   ├── 建模实验报告.docx       # 指南三报告
│   └── 数据集说明.md           # 最终数据集字段与读取方式
├── reports/
│   ├── figures/                # EDA 图表
│   ├── modeling/               # 指南三表格、图、预测与案例结果
│   ├── candidate_summary.csv   # 候选数据集比较
│   └── field_dictionary.csv    # 字段说明
├── data/
│   ├── raw/                   # API 原始 JSON 缓存（不提交）
│   ├── interim/               # 归一化后的 occurrence / weather（不提交）
│   └── processed/             # 最终数据集与划分已提交；候选数据集按脚本生成
├── models/
│   ├── guide3/                # 指南三入选模型与 model_metadata.json
│   └── *.joblib               # 指南一基线模型（本地生成）
└── src/
    ├── config.py              # 常量与路径
    ├── http.py                # 带重试的 requests session
    ├── collect_ebird_gbif.py  # eBird via GBIF 采集
    ├── collect_inaturalist.py # iNaturalist 采集
    ├── collect_weather.py     # 清单点位天气采集
    ├── collect_weather_city.py# 南宁城市日天气采集
    ├── build_dataset.py       # 指南一：清单重构 + 标签
    ├── build_analysis_dataset.py # 指南二：审计、清洗、整合
    ├── make_candidates.py     # 6 套候选数据集与最终数据集
    ├── eda.py                 # 7 个 EDA 问题与图表
    ├── make_dataset_report.py # 生成数据集报告 DOCX
    ├── modeling.py            # 指南三：模型比较、调参、稳定性与最终测试
    ├── make_modeling_report.py# 生成建模实验报告 DOCX
    └── train.py               # 指南一基线模型与评估
```

## 环境安装

要求 Python 3.10 及以上。

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 快速开始

### 方式一：一键小样本

```bash
python -m src.pipeline --demo
streamlit run app.py
```

`--demo` 只抓少量页面（约 600 条 occurrence、几十个清单），指标波动很大，只用于验证流程，不作为分析结论。正式报告请使用全量页面。

### 方式二：分步运行

```bash
# 1. eBird（经 GBIF）：--max-pages 0 表示抓完所有页
python -m src.collect_ebird_gbif --max-pages 5

# 2. iNaturalist 研究级鸟类记录
python -m src.collect_inaturalist --max-pages 2

# 3. 为清单日期/坐标抓历史天气；--limit 0 表示全部
python -m src.collect_weather --limit 50

# 4. 重构清单表并生成标签
python -m src.build_dataset

# 5. 训练基线模型
python -m src.train

# 6. 启动演示页
streamlit run app.py
```

正式跑全量时，把 `--max-pages` 和 `--limit` 设为 `0`。GBIF 与 Open-Meteo 都是公开接口，但仍建议保留 `data/raw/` 缓存，避免重复请求。

## 指南二：数据集构建与 EDA

在指南一代码基础上，按下面顺序生成质量审计、整合数据、候选数据集、EDA 图表和数据集报告：

```bash
# 1. 全量采集
python -m src.collect_ebird_gbif --max-pages 0
python -m src.collect_inaturalist --max-pages 0
python -m src.collect_weather_city

# 2. 质量审计 + 清单重构 + 天气/iNaturalist 整合
python -m src.build_analysis_dataset

# 3. 生成并比较 6 套候选数据集，选定最终数据集
python -m src.make_candidates --final A_all

# 4. 生成 7 个 EDA 问题与图表
python -m src.eda

# 5. 生成数据集报告 DOCX
python -m src.make_dataset_report
```

主要输出：

| 路径 | 内容 |
|---|---|
| `data/processed/analysis_base.csv` | 清洗、整合后的清单级基础数据 |
| `data/processed/datasets/candidate_*.csv` | 6 套候选数据集 |
| `data/processed/datasets/final_dataset.csv` | 最终建模数据集 |
| `data/processed/datasets/split_assignments.csv` | train / valid / test 划分记录 |
| `reports/audit_metrics.json` | 数据质量审计指标 |
| `reports/candidate_summary.csv` | 候选方案比较表 |
| `reports/field_dictionary.csv` | 字段说明 |
| `reports/figures/` | EDA 图表 |
| `reports/数据集报告.docx` | 指南二数据集报告 |
| `docs/数据集说明.md` | 最终数据集说明与读取方式 |

读取最终数据集：

```python
import pandas as pd

df = pd.read_csv("data/processed/datasets/final_dataset.csv")
split = pd.read_csv("data/processed/datasets/split_assignments.csv")
print(df.shape)
print(split["split"].value_counts())
```

## 指南三：模型训练与对比实验

本阶段把红耳鹎、池鹭、白鹡鸰分别作为二分类任务，使用 2021—2023 年训练集、2024 年验证集和 2025 年最终测试集。所有模型比较、调参、特征方案选择、案例分析和稳定性检验只使用训练集与验证集；2025 年测试集在最终测试前不参与任何选择。

运行：

```bash
# 1. 模型比较、调参、数据方案、改进、稳定性、最终测试并保存模型
python -m src.modeling

# 2. 根据实验结果生成建模实验报告 DOCX
python -m src.make_modeling_report
```

主要验证集与测试集结果：

| 物种 | 验证集 PR-AUC（环境时空） | 2025 测试集 PR-AUC（地图模型） | 2025 测试集 PR-AUC（调查条件模型） |
|---|---:|---:|---:|
| 红耳鹎 | 0.749 | 0.782 | 0.922 |
| 池鹭 | 0.278 | 0.458 | 0.698 |
| 白鹡鸰 | 0.720 | 0.560 | 0.768 |

说明：

- **地图模型**只使用日期、位置和天气等调查前可获得的特征，用于未调查网格的相对风险排序；
- **调查条件模型**额外使用清单记录数、个体数和网格历史清单数，只用于解释已有清单，不能外推到未调查网格；
- 红耳鹎表现相对稳定；池鹭阳性样本少，只适合高召回筛查；白鹡鸰从 2024 到 2025 年出现明显时间漂移，使用时需标注外推风险。

主要输出：

| 路径 | 内容 |
|---|---|
| `reports/modeling/model_comparison.csv` | 2 种非机器学习参照 + 5 种机器学习模型的验证结果 |
| `reports/modeling/tuning_results.csv` | 红耳鹎、池鹭、白鹡鸰的调参网格与选择理由 |
| `reports/modeling/data_scheme_comparison.csv` | 环境时空、加观测努力、再加 iNat 三套方案 |
| `reports/modeling/improvement_comparison.csv` | 阈值调整与软投票的改进前后结果 |
| `reports/modeling/case_studies.csv` | 高置信正确、误报、漏报案例 |
| `reports/modeling/stability_seed.csv` | 10 个随机种子的稳定性结果 |
| `reports/modeling/bootstrap_validation.csv` | 验证集 Bootstrap 95% 区间 |
| `reports/modeling/final_test_metrics.csv` | 2025 年最终测试指标 |
| `reports/modeling/figures/` | 模型比较、调参、数据方案、稳定性、校准等图 |
| `models/guide3/` | 3 个地图模型、3 个调查条件模型与 `model_metadata.json` |
| `docs/建模实验报告.docx` | 指南三报告 |

## 输出文件

| 文件 | 内容 |
|---|---|
| `data/interim/ebird_occurrences.csv` | 归一化后的 eBird occurrence 记录 |
| `data/interim/inaturalist_observations.csv` | iNaturalist 研究级鸟类记录 |
| `data/interim/weather_daily.csv` | 清单日期/坐标对应的日天气 |
| `data/interim/weather_city_daily.csv` | 南宁城市单点日天气序列 |
| `data/processed/checklists.csv` | 指南一：一行一次观鸟清单，含三个目标物种的 0/1 标签 |
| `data/processed/analysis_base.csv` | 指南二：清洗、整合后的清单级基础数据 |
| `data/processed/datasets/final_dataset.csv` | 指南二：最终建模数据集 |
| `reports/modeling/` | 指南三：模型比较、调参、稳定性与最终测试结果 |
| `models/guide3/*.joblib` | 指南三：3 个地图模型 + 3 个调查条件模型 |
| `models/guide3/model_metadata.json` | 模型特征、阈值、测试指标与用途说明 |
| `models/metrics.json` | 指南一：基线模型指标（本地生成） |

## 标签与特征

**标签**：同一 `eventID` 下，如果清单中记录到目标物种，则 `y_物种=1`；如果清单中未记录到，但清单物种数 ≥ 2，则 `y_物种=0`。这样可以利用同一次清单中的其他物种作为“确实有人观察过”的背景。

**特征**：

- 时间：月份、周次、星期、观察小时；
- 空间：经纬度；
- 天气：最高温、最低温、降水、最大风速；
- 观测努力：清单物种数、个体总数（用于偏差分析，正式上线预测时应排除）。

## 模型与评估

指南三比较了 5 种机器学习方法：

- 逻辑回归：线性、可解释参照；
- 随机森林：装袋树，捕捉非线性和交互；
- 极端随机树：更强随机性，降低方差；
- 直方图梯度提升：逐步修正残差；
- K 近邻：局部相似样本。

同时保留 2 种非机器学习参照：训练集阳性率（常数预测）和月份规则（按月份阳性率查表）。评估以 PR-AUC 为主，同时报告 ROC-AUC、Brier、F1、精确率和召回率。最终地图模型为红耳鹎随机森林、池鹭三模型软投票、白鹡鸰极端随机树；调查条件模型为随机森林、逻辑回归、极端随机树。模型文件与测试指标见 `models/guide3/`，完整实验表与图见 `reports/modeling/`。`src/train.py` 保留为指南一的早期基线，不再作为最终模型。

## Git 与远程仓库

仓库地址：`https://github.com/Samambaia222/nanning-bird-map`

后续更新代码或报告时，在本地仓库中执行：

```bash
git add .
git commit -m "Update dataset pipeline and report"
git push
```

如果使用 GitHub Desktop，左侧会显示改动文件，填写 Summary 后点击 `Commit to main`，再点击 `Push origin`。

指南一的报告在 `docs/开题报告.docx`，指南二的数据集报告在 `docs/数据集报告.docx`，指南三的建模实验报告在 `docs/建模实验报告.docx`；三份报告都已写入仓库链接。

## 数据合规

- eBird 数据遵循 CC BY 4.0；
- iNaturalist 记录逐条查看许可证；
- OpenStreetMap 遵循 ODbL；
- Open-Meteo 数据注明来源；
- 原始数据仅用于课程研究，不随仓库分发；仓库只保留采集脚本和聚合结果说明。
