# 01 选题与采集

本阶段确定题目、研究范围和数据来源，并编写采集程序把公开数据抓取到本地。

## 1. 题目

**南宁城市观鸟地图——基于 eBird 清单的城市鸟类出现概率预测**

- 研究区：广西南宁市（GADM `CHN.7.11_1`），经纬度范围约 22.53–23.98°N、107.45–109.23°E。
- 目标物种：红耳鹎（*Pycnonotus jocosus*）、池鹭（*Ardeola bacchus*）、白鹡鸰（*Motacilla alba*）。
- 预测单元：一条观鸟清单（一次观鸟活动）在给定日期、位置、天气条件下是否记录到目标物种。

三个物种的选取理由：

| 物种 | 主要生境 | 在南宁的记录特点 | 建模价值 |
|---|---|---|---|
| 红耳鹎 | 城市绿地、灌丛 | 最常见，记录量大 | 作为“容易预测”的参照 |
| 池鹭 | 水域、湿地、水田 | 记录量中等，季节性强 | 检验水域相关信号 |
| 白鹡鸰 | 开阔地、水边、球场 | 记录量中等，全年可见 | 检验开阔生境信号 |

## 2. 数据源

| 数据源 | 入口 | 用途 | 关键参数 |
|---|---|---|---|
| eBird Observation Dataset（经 GBIF） | GBIF Occurrence API | 主数据：清单、物种、坐标、日期 | `datasetKey=4fa7b334-ce0d-4e88-aaae-2e0c138d049e`，GADM `CHN.7.11_1`，2010–2025，仅保留有坐标记录 |
| iNaturalist | iNaturalist Observations API | 补充与外部验证，不并入训练标签 | `place_id=27917`，仅 research grade |
| Open-Meteo Historical Weather | Open-Meteo Archive API | 天气特征 | 按清单坐标与日期取日值：最高温、最低温、降水、最大风速 |
| GADM 行政区边界 | GADM / OSM | 确定研究范围 | 1 个行政区 |

采集结果（2026-12-14 采集，已写入 `data/interim/`）：

| 项目 | 数量 |
|---|---:|
| eBird occurrence 记录 | 8 327 条 |
| 去重后 occurrence | 8 172 条 |
| 观鸟清单（eventID） | 758 次 |
| 物种数 | 336 种 |
| iNaturalist 研究级记录 | 890 条 |
| 覆盖网格 | 182 个 |
| 城市日天气序列 | 5 844 天（2010-01-01 至 2025-12-31） |

## 3. 代码说明

| 文件 | 作用 |
|---|---|
| `代码/config.py` | 常量与路径：研究区、目标物种、数据源 URL、目录；`ROOT` 通过向上查找 `data/` 与 `01-选题与采集/` 自动定位 |
| `代码/http_client.py` | 带重试与超时的 requests 会话封装 |
| `代码/collect_ebird_gbif.py` | 分页请求 GBIF occurrence，按 `eventID` 与物种去重，JSON 缓存到 `data/raw/` |
| `代码/collect_inaturalist.py` | 采集 iNaturalist 研究级鸟类记录 |
| `代码/collect_weather.py` | 按清单坐标与日期抓取 Open-Meteo 日天气 |
| `代码/collect_weather_city.py` | 抓取南宁市区单点 2010–2025 年日天气序列 |
| `代码/pipeline.py` | 小样本一键跑通采集 → 清单重构 → 基线模型 |

## 4. 运行方式

```bash
# 依赖
pip install -r requirements.txt

# eBird（经 GBIF）：--max-pages 0 表示抓完所有页
python "01-选题与采集/代码/collect_ebird_gbif.py" --max-pages 0

# iNaturalist 研究级记录
python "01-选题与采集/代码/collect_inaturalist.py" --max-pages 0

# 清单点位日天气
python "01-选题与采集/代码/collect_weather.py" --limit 0

# 南宁城市日天气序列（指南二使用）
python "01-选题与采集/代码/collect_weather_city.py"

# 小样本一键验证流程（约 600 条 occurrence，指标波动大，仅用于检查流程）
python "01-选题与采集/代码/pipeline.py" --demo
```

采集过程会把每一页原始响应缓存到 `data/raw/`，重复运行不会重复请求；`--refresh` 可强制重新抓取。

## 5. 本阶段产出

| 路径 | 内容 |
|---|---|
| `data/raw/` | API 原始 JSON 缓存（不提交仓库） |
| `data/interim/ebird_occurrences.csv` | 归一化后的 eBird occurrence 记录（8 327 行） |
| `data/interim/inaturalist_observations.csv` | iNaturalist 研究级记录（890 行） |
| `data/interim/weather_daily.csv` | 清单点位日天气 |
| `data/interim/weather_city_daily.csv` | 南宁城市单点日天气（5 844 天） |
| `docs/开题报告.docx` | 阶段一报告 |

## 6. 数据合规

- eBird 数据遵循 CC BY 4.0，仅用于课程研究；
- iNaturalist 记录逐条检查许可证，只使用研究级记录；
- Open-Meteo 数据在结果中注明来源；
- 原始数据不随仓库分发，仓库只保留采集脚本与聚合结果。
