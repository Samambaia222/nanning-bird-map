# 南宁城市观鸟地图

> 代码仓库：https://github.com/Samambaia222/nanning-bird-map

数据集报告：[docs/数据集报告.docx](docs/数据集报告.docx) · 开题报告：[docs/开题报告.docx](docs/开题报告.docx)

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
│   └── 数据集说明.md           # 最终数据集字段与读取方式
├── reports/
│   ├── figures/                # EDA 图表
│   ├── candidate_summary.csv   # 候选数据集比较
│   └── field_dictionary.csv    # 字段说明
├── data/
│   ├── raw/                   # API 原始 JSON 缓存（不提交）
│   ├── interim/               # 归一化后的 occurrence / weather（不提交）
│   └── processed/             # 最终数据集与划分已提交；候选数据集按脚本生成
├── models/                    # 模型与 metrics.json（不提交）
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
    └── train.py               # 基线模型与评估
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
| `models/metrics.json` | 各物种、各特征集、各模型的 AUC / PR-AUC / Brier |
| `models/*.joblib` | 训练好的模型文件 |

## 标签与特征

**标签**：同一 `eventID` 下，如果清单中记录到目标物种，则 `y_物种=1`；如果清单中未记录到，但清单物种数 ≥ 2，则 `y_物种=0`。这样可以利用同一次清单中的其他物种作为“确实有人观察过”的背景。

**特征**：

- 时间：月份、周次、星期、观察小时；
- 空间：经纬度；
- 天气：最高温、最低温、降水、最大风速；
- 观测努力：清单物种数、个体总数（用于偏差分析，正式上线预测时应排除）。

## 模型与评估

当前实现三个基线：

- Logistic 回归：可解释，作为参照；
- 随机森林：非线性、交互；
- LightGBM：表格数据强基线。

评估指标：

- ROC-AUC；
- PR-AUC（类别不平衡时更重要）；
- Brier score（概率校准）；
- 后续加入校准曲线与 Top-5 公园命中率。

## Git 与远程仓库

仓库地址：`https://github.com/Samambaia222/nanning-bird-map`

后续更新代码或报告时，在本地仓库中执行：

```bash
git add .
git commit -m "Update dataset pipeline and report"
git push
```

如果使用 GitHub Desktop，左侧会显示改动文件，填写 Summary 后点击 `Commit to main`，再点击 `Push origin`。

指南一的报告在 `docs/开题报告.docx`，指南二的数据集报告在 `docs/数据集报告.docx`；两份报告都已写入仓库链接。

## 数据合规

- eBird 数据遵循 CC BY 4.0；
- iNaturalist 记录逐条查看许可证；
- OpenStreetMap 遵循 ODbL；
- Open-Meteo 数据注明来源；
- 原始数据仅用于课程研究，不随仓库分发；仓库只保留采集脚本和聚合结果说明。
