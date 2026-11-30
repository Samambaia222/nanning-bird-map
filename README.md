# 南宁城市观鸟地图

> 代码仓库：https://github.com/Samambaia222/nanning-bird-map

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
├── docs/开题报告.docx          # 课程开题报告
├── data/
│   ├── raw/                   # API 原始 JSON 缓存（不提交）
│   ├── interim/               # 归一化后的 occurrence / weather（不提交）
│   └── processed/             # checklists.csv（不提交）
├── models/                    # 模型与 metrics.json（不提交）
└── src/
    ├── config.py              # 常量与路径
    ├── http.py                # 带重试的 requests session
    ├── collect_ebird_gbif.py  # eBird via GBIF 采集
    ├── collect_inaturalist.py # iNaturalist 采集
    ├── collect_weather.py     # Open-Meteo 天气采集
    ├── build_dataset.py       # 清单重构 + 标签 + 天气合并
    ├── train.py               # 基线模型与评估
    └── pipeline.py            # 一键跑小样本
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

## 输出文件

| 文件 | 内容 |
|---|---|
| `data/interim/ebird_occurrences.csv` | 归一化后的 eBird occurrence 记录 |
| `data/interim/inaturalist_observations.csv` | iNaturalist 研究级鸟类记录 |
| `data/interim/weather_daily.csv` | 清单日期/坐标对应的日天气 |
| `data/processed/checklists.csv` | 一行一次观鸟清单，含三个目标物种的 0/1 标签 |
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

本项目已在本地初始化为 Git 仓库并完成首次提交。由于 GitHub/Gitee 需要你的账号授权，请在本地创建远程仓库后执行：

### GitHub

```bash
git remote add origin https://github.com/Samambaia222/nanning-bird-map.git
git branch -M main
git push -u origin main
```

### Gitee

```bash
git remote add origin https://gitee.com/<your-name>/nanning-bird-map.git
git branch -M main
git push -u origin main
```

如果远程仓库已经存在：

```bash
git remote set-url origin <你的仓库地址>
git push -u origin main
```

推送完成后，把仓库地址替换到开题报告的“代码仓库”一栏，并同步更新本 README 中的仓库链接。

## 数据合规

- eBird 数据遵循 CC BY 4.0；
- iNaturalist 记录逐条查看许可证；
- OpenStreetMap 遵循 ODbL；
- Open-Meteo 数据注明来源；
- 原始数据仅用于课程研究，不随仓库分发；仓库只保留采集脚本和聚合结果说明。
