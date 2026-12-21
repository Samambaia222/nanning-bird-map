# 04 软件交付

本阶段把前三个阶段的模型做成一个 Windows 桌面应用，从源码构建可执行程序，再打包成带安装向导的 Windows 安装程序。

## 1. 交付物

| 文件 | 说明 |
|---|---|
| `dist/NanningBirdMap-1.0.0-win64-setup.exe` | Windows 安装程序，41.9 MB（要求 < 100 MB） |
| `代码/app/` | 应用源码（界面、预测逻辑、模型、样例） |
| `build/` | 启动器源码、图标、NSIS 脚本、打包脚本 |
| `screenshots/` | 单条预测、批量导入、模型说明、输入错误四张界面截图 |

## 2. 应用功能与验收对照

| 指南四要求 | 实现情况 |
|---|---|
| Windows 桌面应用 | Dear PyGui 桌面程序，1240×780 单窗口三页签 |
| 至少两种数据输入方式 | ① 手动逐项录入；② 导入本地 CSV 批量预测 |
| 输入缺失/格式错误时明确提示 | 逐字段校验，提示具体字段与正确格式；CSV 缺列、行内错误按行号列出（见图 4） |
| 调用模型并展示预测结果 | 加载指南三的 3 个地图模型，输出三个物种概率、风险等级、首选物种与月份建议 |
| 至少两项数据可视化 | ① 三物种概率柱状图；② 12 个月风险曲线；③ 批量最高概率分布直方图（三项均带图例、单位、坐标含义） |
| 扩展功能 | 批量预测与结果导出、月份曲线与最佳月份、模型说明页、输入校验、样例文件随包分发 |
| 从源码构建可执行程序（非单文件） | `BirdMap.exe` 启动器 + `app/` + 自带 `python/` 目录，见第 6 节 |
| 打包成 .exe 安装程序，< 100 MB | NSIS 安装程序，41.9 MB |
| 安装向导：选择安装位置 | MUI 目录页，默认 `C:\Program Files\NanningBirdMap` |
| 安装向导：是否创建桌面快捷方式 | 组件页可勾选/取消，取消后不创建 |
| README 写清打包工具、命令、步骤 | 第 6、7 节 |

## 3. 界面截图

| 截图 | 内容 |
|---|---|
| `screenshots/single.png` | 单条预测：输入区、三张结果卡片、概率柱状图、月度风险曲线、推荐文本 |
| `screenshots/batch.png` | 批量导入：CSV 路径、结果表格、摘要、最高概率分布直方图 |
| `screenshots/info.png` | 模型说明：测试指标表、13 个特征、适用边界、扩展功能 |
| `screenshots/error.png` | 非法输入（日期 `2025-13-45`、纬度 31.20）时的红色提示 |

## 4. 技术选型

| 组件 | 版本 | 说明 |
|---|---|---|
| Python | 3.14.8 | 采用 NuGet 版 CPython 独立目录，随安装包分发，用户无需预装 Python |
| Dear PyGui | 2.3.1 | 自带 GPU 渲染的 GUI 库，Windows 轮子仅约 5 MB |
| scikit-learn | 1.9.1 | 与建模阶段完全一致的版本，可直接加载 `.joblib` |
| pandas / numpy | 3.0.5 / 2.5.3 | CSV 读写与特征表构造 |
| joblib / threadpoolctl | 1.6.0 / 3.8.0 | 模型加载与线程数控制 |
| narwhals / cloudpickle | 2.31.0 / 3.1.2 | scikit-learn 与 joblib 的必需依赖 |
| python-dateutil / six / tzdata | 2.9.0 / 1.17.0 / 2025.2 | pandas 的日期解析与 Windows 时区数据 |

为什么不用 Tkinter：NuGet 版 CPython 不包含 Tkinter 与 Tcl/Tk 运行库，代码里使用 Tkinter 会在目标机器上直接报错。

为什么不做单文件：指南明确要求“不能打包成单文件”；而且单文件方案每次启动都要把上百 MB 依赖解压到临时目录，冷启动明显更慢。

## 5. 源码结构与开发运行

```text
代码/app/
├── main.py          # 入口：创建上下文、捕获异常、写日志
├── ui.py            # 界面：三个页签、主题、回调和图表
├── core.py          # 预测核心：校验、特征构造、模型加载、批量预测、推荐语
└── assets/
    ├── models/      # 红耳鹎_map.joblib、池鹭_map.joblib、白鹡鸰_map.joblib、model_metadata.json
    ├── fonts/ui.ttf # 中文字体子集，约 189 KB
    └── sample_input.csv  # 6 条 2025 年真实清单样例
```

开发环境直接运行（需要 Python 3.11+ 与 `pip install -r requirements.txt`）：

```bash
cd "04-软件交付/代码/app"
python main.py
python main.py --tab=batch      # 直接打开批量页
python main.py --smoke-test     # 启动 30 帧后自动退出，用于检查环境
```

## 6. 从源码构建 Windows 可执行程序

打包目录结构与安装后完全一致，共三部分：

```text
NanningBirdMap/
├── BirdMap.exe        # 启动器（mingw-w64 编译 launcher.c，约 232 KB）
├── 使用说明.txt
├── app/               # 应用源码与模型、样例
└── python/            # CPython 3.14.8 + 依赖轮子，约 206 MB
```

**打包工具**

| 工具 | 用途 |
|---|---|
| `curl` + `unzip` | 下载并解压 NuGet 版 CPython（`python.nupkg`） |
| `pip download` | 下载 cp314 / win_amd64 的 Windows 轮子 |
| `x86_64-w64-mingw32-gcc`、`windres` | 编译 `BirdMap.exe` 启动器并写入图标 |
| `rsync` | 复制应用源码 |

**命令**

```bash
# 第 1 步：组装 Windows 运行目录（下载 Python、解压轮子、编译启动器）
bash "04-软件交付/build/build_windows_app.sh"

# 第 2 步：用 NSIS 生成安装程序
bash "04-软件交付/build/build_installer.sh"
```

第 1 步内部依次做四件事：

1. 下载 `https://www.nuget.org/api/v2/package/python/3.14.8` 并解压出 `tools/`，作为 `python/`；
2. `pip download --platform win_amd64 --python-version 3.14 --implementation cp` 下载 numpy、scipy、pandas、scikit-learn、joblib、threadpoolctl、dearpygui，并解压到 `python/Lib/site-packages`；
3. 删除 `include/`、`libs/`、`pip`、`tests`、`*.lib` 等运行期不需要的内容，把 site-packages 从 223 MB 降到 180 MB；
4. 复制 `代码/app` 到 `app/`，用 `windres` + `gcc -mwindows` 编译 `launcher.c` 得到 `BirdMap.exe`。

启动器只做一件事：取自身所在目录，拼出 `python\pythonw.exe` 与 `app\main.py` 的绝对路径后调用 `CreateProcessW`；失败时用 `MessageBoxW` 提示重新安装。

## 7. 制作安装程序

安装程序用 **NSIS 3.09**（`installer.nsi`，MUI2 界面，Unicode，`SetCompressor /SOLID lzma`）：

```bash
makensis -DSTAGE=/tmp/nanning-build/stage \
         -DOUTFILE="04-软件交付/dist/NanningBirdMap-1.0.0-win64-setup.exe" \
         "04-软件交付/build/installer.nsi"
```

向导共 5 页：欢迎 → **选择安装位置** → **组件（是否创建桌面快捷方式）** → 安装进度 → 完成（可勾选立即启动、查看使用说明）。

安装程序还会写入卸载信息、开始菜单快捷方式、`EstimatedSize`，并提供卸载程序。

体积控制：`python/` 212 MB 与 `app/` 2.6 MB 经 LZMA 整体压缩后为 **41.9 MB**，远低于 100 MB 限制。

## 8. 安装后的目录与样例文件位置

```text
C:\Program Files\NanningBirdMap\
├── BirdMap.exe
├── 使用说明.txt
├── uninstall.exe
├── app\
│   └── assets\sample_input.csv      <-- 样例输入文件
└── python\
```

样例文件安装后位于 **`安装目录\app\assets\sample_input.csv`**（默认即 `C:\Program Files\NanningBirdMap\app\assets\sample_input.csv`），也可以在“模型说明”页点击“打开样例所在文件夹”直接定位。

`sample_input.csv` 内容（6 条 2025 年真实清单，覆盖 1、3、5、7、10、12 月）：

| date | time | lat | lon | temp_max | temp_min | precip | wind_max | humidity_mean | is_rainy |
|---|---|---|---|---|---|---|---|---|---|
| 2025-01-02 | 09:30 | 22.7858 | 108.3894 | 24.9 | 10.8 | 0.0 | 10.4 | 58.0 | 0 |
| 2025-03-02 | 08:41 | 22.8217 | 108.3983 | 29.8 | 19.3 | 0.0 | 19.6 | 82.0 | 0 |
| 2025-05-04 | 10:58 | 22.7252 | 108.2942 | 32.6 | 24.3 | 1.9 | 20.4 | 81.0 | 1 |
| 2025-07-05 | 09:51 | 22.7858 | 108.3894 | 33.8 | 25.5 | 0.0 | 5.9 | 76.0 | 0 |
| 2025-10-03 | 15:19 | 22.7961 | 108.3734 | 31.1 | 23.9 | 0.9 | 11.3 | 85.0 | 1 |
| 2025-12-04 | 09:14 | 22.8436 | 108.2926 | 19.4 | 13.3 | 0.0 | 7.5 | 71.0 | 0 |

CSV 必填列：`date, time, lat, lon, temp_max, temp_min, precip, wind_max, humidity_mean`；`is_rainy` 可省略，省略时按降水是否大于 0 自动判断。

## 9. 结果解释

- 概率含义：该清单条件下“记录到该物种”的模型估计，不是真实占据概率；
- 风险等级：概率 ≥ 阈值 + 0.20 为“高”，≥ 阈值为“中”，否则为“低”；三个阈值来自验证集（红耳鹎 0.51、池鹭 0.38、白鹡鸰 0.46）；
- 首选物种：三个概率中的最大值；
- 最佳月份：固定当前地点与天气，把月份改为 1–12 月后概率最高的月份；
- 适用边界：只适用于南宁市范围（约 22.1–23.7°N、107.0–109.7°E），不能外推到其他城市。

## 10. 已知限制

- 首次启动约 1–3 秒（要加载 scikit-learn 与模型文件）；
- 安装包未做代码签名，Windows SmartScreen 可能提示“未知发布者”，选择“更多信息 → 仍要运行”即可；
- 模型只用 582 条清单训练，池鹭正例仅 196 条，概率绝对值偏高，适合排序而非定值判断；
- 应用不联网，天气需要使用者按当日预报或记录填写。

## 11. 构建与验证记录

- 安装包在 Linux 上交叉构建，已用 `7z x` 解压核对目录结构：`BirdMap.exe`、`app/`（含 3 个地图模型与样例）、`python/`（含 numpy、scipy、pandas、scikit-learn、dearpygui、joblib、threadpoolctl）齐全；
- 用脚本遍历所有 `*.dist-info/METADATA` 的 `Requires-Dist`，逐条核对是否已随包分发（这一步查出过漏装的 `python-dateutil`、`tzdata`、`narwhals`、`cloudpickle`，已补齐并重建安装包）；
- 逐项检查了依赖完整性：`numpy/__init__.py`、`scipy/__init__.py`、`pandas/__init__.py`、`sklearn/__init__.py`、`dearpygui/_dearpygui.pyd`、`threadpoolctl.py` 均存在，`sklearn/.libs` 与 `numpy.libs` 内的运行库未删除；
- 界面在 1240×780 下逐页截图检查（`screenshots/`），确认中文、图例、坐标与提示文字均正常显示；
- Windows 上 Dear PyGui 用 ANSI 接口写窗口标题，中文会变成乱码，`ui.py` 的 `set_windows_title()` 在首帧用 `SetWindowTextW` 重设标题，同时把 `icon.ico` 放进 `assets/` 作为窗口与任务栏图标；
- 在机房 Windows 上首次运行安装包时，如果程序没有弹出窗口，请查看安装目录下 `app\error.log`（若无写权限则写在系统临时目录的同名文件），日志最后一行即失败原因。

