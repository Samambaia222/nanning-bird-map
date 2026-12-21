# 南宁城市观鸟地图

> 代码仓库：https://github.com/Samambaia222/nanning-bird-map
>
> 课程：《机器学习项目实战》｜姓名：董沐瑶｜学号：2415070140｜班级：24 计本班

基于 eBird 观鸟清单的城市鸟类出现概率预测，并交付一个可离线使用的 Windows 桌面应用。研究区为广西南宁市，目标物种为**红耳鹎、池鹭、白鹡鸰**。

项目重点不是训练复杂模型，而是处理公民科学数据中的三个问题：

1. 观测努力偏差：热门公园记录多，不代表鸟真的更多；
2. 空间与时间外推：相邻公园、相邻年份不能随机打散，否则指标虚高；
3. 真实负样本：同一次清单中没有记录到目标鸟，可以作为 0，而不是伪缺席。

## 最终交付物

| 交付物 | 位置 |
|---|---|
| 最终项目报告 | `项目报告.docx` |
| Windows 安装程序（41.9 MB） | `04-软件交付/dist/NanningBirdMap-1.0.0-win64-setup.exe` |
| 桌面应用源码 | `04-软件交付/代码/app/` |
| 打包脚本与安装脚本 | `04-软件交付/build/` |
| 界面截图 | `04-软件交付/screenshots/` |
| 各阶段报告 | `docs/开题报告.docx`、`docs/数据集报告.docx`、`docs/建模实验报告.docx` |

## 仓库结构

```text
nanning-bird-map/
├── README.md                 # 项目标题、仓库地址、运行与打包说明
├── 项目报告.docx              # 最终项目报告（概述 / 用户手册 / 总结）
├── requirements.txt
├── 01-选题与采集/
│   ├── README.md
│   └── 代码/                 # config、http_client、4 个采集脚本、pipeline
├── 02-数据集构建/
│   ├── README.md
│   └── 代码/                 # 审计清洗、候选数据集、EDA、数据集报告生成
├── 03-建模实验/
│   ├── README.md
│   └── 代码/                 # 模型比较、调参、稳定性、最终测试、建模报告生成
├── 04-软件交付/
│   ├── README.md             # 完整打包步骤（工具、命令、体积、安装后目录）
│   ├── 代码/app/             # 桌面应用源码 + 模型 + 样例 + 字体
│   ├── build/                # launcher.c、icon.ico、installer.nsi、打包脚本
│   ├── screenshots/          # 4 张界面截图
│   └── dist/                 # Windows 安装程序
├── data/
│   ├── raw/                  # API 原始缓存（不提交）
│   ├── interim/              # occurrence、iNaturalist、天气
│   └── processed/            # 清单级数据、最终数据集、划分
├── models/guide3/            # 6 个入选模型 + model_metadata.json
├── reports/                  # 审计、候选比较、EDA、建模结果与图表
└── docs/                     # 四份 DOCX 报告与数据集说明
```

## 快速开始

### 1. 各阶段代码

```bash
pip install -r requirements.txt

# 采集（--max-pages 0 表示抓完所有页）
python "01-选题与采集/代码/collect_ebird_gbif.py" --max-pages 0
python "01-选题与采集/代码/collect_inaturalist.py" --max-pages 0
python "01-选题与采集/代码/collect_weather.py" --limit 0
python "01-选题与采集/代码/collect_weather_city.py"

# 数据集构建
python "02-数据集构建/代码/build_analysis_dataset.py"
python "02-数据集构建/代码/make_candidates.py" --final A_all
python "02-数据集构建/代码/eda.py"
python "02-数据集构建/代码/make_dataset_report.py"

# 建模实验（约 10–20 分钟）
python "03-建模实验/代码/modeling.py"
python "03-建模实验/代码/make_modeling_report.py"
```

小样本一键验证流程：

```bash
python "01-选题与采集/代码/pipeline.py" --demo
```

### 2. 桌面应用（源码运行）

```bash
cd "04-软件交付/代码/app"
python main.py
```

需要 Python 3.11+、scikit-learn 1.9.1、pandas、numpy、Dear PyGui 2.3.1。

### 3. 重新打包 Windows 安装程序

```bash
bash "04-软件交付/build/build_windows_app.sh"   # 组装 BirdMap.exe + app/ + python/
bash "04-软件交付/build/build_installer.sh"     # NSIS 生成 setup.exe
```

需要 `nsis`、`mingw-w64`、`unzip`、`curl`、`rsync` 与可联网的 `pip`。详细步骤见 [04-软件交付/README.md](04-软件交付/README.md)。

## 各阶段结果摘要

### 01 选题与采集

| 数据源 | 采集结果 |
|---|---|
| eBird（经 GBIF，2010–2025） | 8 327 条 occurrence，758 次清单，336 种鸟 |
| iNaturalist（研究级） | 890 条记录，覆盖 182 个网格 |
| Open-Meteo | 5 844 天城市日天气 + 每条清单的日值 |

### 02 数据集构建

- 清洗后得到 582 条可用清单（剔除 176 次只记录 1 个物种的不完整清单）；
- 阳性率：红耳鹎 68.6%、池鹭 33.7%、白鹡鸰 49.5%；
- 6 套候选数据集比较后选择 `A_all`（582 条，2011–2025 全覆盖）；
- 按时间划分：训练 ≤2023（220）、验证 2024（114）、测试 2025（248）。

### 03 建模实验

2025 年最终测试（地图模型，只用日期、位置、天气 13 个特征）：

| 物种 | 模型 | 阈值 | PR-AUC | ROC-AUC | Brier | F1 |
|---|---|---:|---:|---:|---:|---:|
| 红耳鹎 | 随机森林 | 0.51 | 0.782 | 0.642 | 0.194 | 0.832 |
| 池鹭 | 逻辑回归+随机森林+极端随机树软投票 | 0.38 | 0.458 | 0.559 | 0.236 | 0.507 |
| 白鹡鸰 | 极端随机树 | 0.46 | 0.560 | 0.591 | 0.249 | 0.640 |

调查条件模型（额外使用清单记录数、个体数、网格历史清单数）的 PR-AUC 分别为 0.922、0.698、0.768，只用于解释已有清单，不作为应用输出。

### 04 软件交付

- Windows 桌面应用，三页签：单条预测、批量导入、模型说明；
- 两种输入方式：手动录入、CSV 批量导入；输入错误逐字段提示；
- 三项可视化：概率柱状图、12 个月风险曲线、批量概率分布直方图，均标注图例与坐标含义；
- 扩展功能：批量导出、最佳观察月份、模型指标页、样例文件随包分发；
- 安装程序 41.9 MB，安装向导支持选择安装位置与是否创建桌面快捷方式。

## 可视化与图表说明

| 图 | 横轴 | 纵轴 | 图例 |
|---|---|---|---|
| 单条预测-概率柱状图 | 目标物种（红耳鹎/池鹭/白鹡鸰） | 预测出现概率（0–1） | 预测出现概率 |
| 单条预测-月度曲线 | 月份（1–12 月） | 预测出现概率（0–1） | 当前物种、判定阈值 |
| 批量导入-直方图 | 最高概率区间（0–1） | 清单数（条） | 清单数 |

## 数据与合规

- eBird 数据遵循 CC BY 4.0，仅用于课程研究；
- iNaturalist 记录逐条检查许可证，只使用研究级记录；
- Open-Meteo 数据在结果中注明来源；
- 原始数据不随仓库分发，仓库只保留采集脚本、聚合结果和最终模型。

## 远程仓库

```bash
git add .
git commit -m "Add Guide 4 desktop application and installer"
git push
```
