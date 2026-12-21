"""Dear PyGui interface for the Nanning bird risk desktop application."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import dearpygui.dearpygui as dpg
import numpy as np
import pandas as pd

from core import (
    ASSET_DIR,
    DEFAULTS,
    FEATURES,
    InputError,
    MODEL_DIR,
    Predictor,
    SAMPLE_PATH,
    SPECIES,
    model_summary_rows,
    read_table,
    risk_color,
    write_results,
)

FONT_CANDIDATES = [
    ASSET_DIR / "fonts" / "ui.ttf",
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-DemiLight.ttc"),
]

TABLE_COLUMNS = ["日期", "时间", "纬度", "经度", "红耳鹎", "池鹭", "白鹡鸰", "首选"]


def set_windows_title(title: str) -> None:
    """把窗口标题改成中文。

    Dear PyGui 在 Windows 上用 ANSI 接口设置窗口标题，中文会按系统代码页解码成乱码；
    这里枚举本进程的顶层窗口，改用宽字符接口 SetWindowTextW 重新设置。
    """
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        process_id = ctypes.windll.kernel32.GetCurrentProcessId()

        def _apply(hwnd, _lparam):
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == process_id and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
                user32.SetWindowTextW(hwnd, title)
            return True

        callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(_apply)
        user32.EnumWindows(callback, 0)
    except Exception:
        pass


class BirdMapApp:
    def __init__(self, startup_tab: str = "single"):
        self.startup_tab = startup_tab
        self.window_title = "南宁城市观鸟地图"
        self.predictor = Predictor()
        self.batch_results: pd.DataFrame | None = None
        self.single_result = None
        self._build_theme()
        self._build_ui()
        self.load_defaults()
        self.predict_single()
        if startup_tab == "batch":
            self.load_sample_batch()
        elif startup_tab == "info":
            dpg.set_value("main_tabs", "info_tab")

    def run(self, smoke_test: bool = False) -> None:
        dpg.create_viewport(
            title="Nanning Bird Map",
            width=1240,
            height=780,
            x_pos=0,
            y_pos=0,
            resizable=True,
            small_icon=str(ASSET_DIR / "icon.ico") if (ASSET_DIR / "icon.ico").exists() else "",
            large_icon=str(ASSET_DIR / "icon.ico") if (ASSET_DIR / "icon.ico").exists() else "",
        )
        dpg.setup_dearpygui()
        dpg.show_viewport()
        dpg.set_primary_window("primary", True)
        dpg.set_frame_callback(3, lambda: set_windows_title(self.window_title))
        if self.startup_tab in {"batch", "info"}:
            dpg.set_value("main_tabs", f"{self.startup_tab}_tab")
        if smoke_test:
            dpg.set_frame_callback(30, lambda: dpg.stop_dearpygui())
        dpg.start_dearpygui()
        dpg.destroy_context()

    # ------------------------------------------------------------------ theme
    def _build_theme(self) -> None:
        with dpg.theme() as self.theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (246, 248, 251))
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_PopupBg, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Border, (218, 224, 230))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (247, 249, 251))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, (237, 242, 247))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, (229, 236, 244))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, (235, 240, 245))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, (225, 234, 243))
                dpg.add_theme_color(dpg.mvThemeCol_MenuBarBg, (246, 248, 251))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarBg, (246, 248, 251))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrab, (190, 201, 212))
                dpg.add_theme_color(dpg.mvThemeCol_CheckMark, (45, 110, 150))
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrab, (45, 110, 150))
                dpg.add_theme_color(dpg.mvThemeCol_Button, (236, 241, 247))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Header, (226, 236, 245))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, (214, 228, 240))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, (201, 219, 235))
                dpg.add_theme_color(dpg.mvThemeCol_Separator, (218, 224, 230))
                dpg.add_theme_color(dpg.mvThemeCol_Tab, (232, 238, 244))
                dpg.add_theme_color(dpg.mvThemeCol_TabHovered, (214, 228, 240))
                dpg.add_theme_color(dpg.mvThemeCol_TabActive, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_TabUnfocused, (238, 242, 246))
                dpg.add_theme_color(dpg.mvThemeCol_TabUnfocusedActive, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (35, 42, 49))
                dpg.add_theme_color(dpg.mvThemeCol_TextDisabled, (135, 143, 151))
                dpg.add_theme_color(dpg.mvThemeCol_TableHeaderBg, (226, 236, 245))
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBg, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBgAlt, (248, 250, 252))
                dpg.add_theme_color(dpg.mvThemeCol_TableBorderLight, (225, 231, 237))
                dpg.add_theme_color(dpg.mvThemeCol_TableBorderStrong, (210, 218, 226))
                dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 14, 12)
                dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 8, 6)
                dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 8, 7)
                dpg.add_theme_style(dpg.mvStyleVar_WindowRounding, 8)
                dpg.add_theme_style(dpg.mvStyleVar_ChildRounding, 8)
                dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 6)
                dpg.add_theme_style(dpg.mvStyleVar_PopupRounding, 6)
                dpg.add_theme_style(dpg.mvStyleVar_TabRounding, 6)
                dpg.add_theme_style(dpg.mvStyleVar_ChildBorderSize, 1)
                dpg.add_theme_style(dpg.mvStyleVar_FrameBorderSize, 0)
            with dpg.theme_component(dpg.mvPlot):
                dpg.add_theme_color(dpg.mvPlotCol_PlotBg, (255, 255, 255, 255))
                dpg.add_theme_color(dpg.mvPlotCol_FrameBg, (255, 255, 255, 255))
                dpg.add_theme_color(dpg.mvPlotCol_AxisGrid, (225, 231, 237, 255))
                dpg.add_theme_color(dpg.mvPlotCol_AxisText, (80, 90, 100, 255))
                dpg.add_theme_color(dpg.mvPlotCol_LegendBg, (255, 255, 255, 235))
                dpg.add_theme_color(dpg.mvPlotCol_AxisBg, (255, 255, 255, 255))
                dpg.add_theme_color(dpg.mvPlotCol_AxisBgHovered, (255, 255, 255, 255))
                dpg.add_theme_color(dpg.mvPlotCol_AxisBgActive, (255, 255, 255, 255))
                dpg.add_theme_style(dpg.mvPlotStyleVar_PlotPadding, 8, 8)
        dpg.bind_theme(self.theme)

        with dpg.theme() as self.button_theme:
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, (45, 110, 150))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (58, 128, 170))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (35, 92, 128))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255))

        for candidate in FONT_CANDIDATES:
            if candidate.exists():
                try:
                    with dpg.font_registry():
                        with dpg.font(str(candidate), 17) as font:
                            pass
                        with dpg.font(str(candidate), 25) as title_font:
                            pass
                        with dpg.font(str(candidate), 14) as small_font:
                            pass
                        with dpg.font(str(candidate), 28) as value_font:
                            pass
                    dpg.bind_font(font)
                    self.title_font = title_font
                    self.small_font = small_font
                    self.value_font = value_font
                    break
                except Exception:
                    continue

    # --------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        with dpg.window(tag="primary", no_title_bar=True):
            with dpg.group(horizontal=True):
                dpg.add_text("南宁城市观鸟地图", tag="app_title")
                dpg.add_spacer(width=16)
                dpg.add_text("城市鸟类出现风险预测与观鸟建议", tag="app_subtitle")
            dpg.add_text(
                "模型训练：2021—2023 年 220 条清单｜验证：2024 年 114 条｜最终测试：2025 年 248 条",
                tag="app_note",
            )
            dpg.add_separator()
            with dpg.tab_bar(tag="main_tabs"):
                self._build_single_tab()
                self._build_batch_tab()
                self._build_info_tab()
        if getattr(self, "title_font", None):
            dpg.bind_item_font("app_title", self.title_font)
        dpg.bind_item_theme("primary", self.button_theme)
        if getattr(self, "value_font", None):
            for index in range(3):
                dpg.bind_item_font(f"card_species_{index}", self.small_font)
                dpg.bind_item_font(f"card_prob_{index}", self.value_font)
                dpg.bind_item_font(f"card_threshold_{index}", self.small_font)

        with dpg.file_dialog(
            tag="batch_file_dialog",
            directory_selector=False,
            show=False,
            callback=self._on_batch_file,
            width=760,
            height=500,
            default_path=str(SAMPLE_PATH.parent),
        ):
            dpg.add_file_extension(".csv", color=(45, 110, 150, 255))
            dpg.add_file_extension(".*")

        with dpg.file_dialog(
            tag="save_file_dialog",
            directory_selector=False,
            show=False,
            callback=self._on_save_file,
            width=760,
            height=500,
            default_filename="观鸟风险预测结果.csv",
            default_path=str(SAMPLE_PATH.parent),
        ):
            dpg.add_file_extension(".csv", color=(45, 110, 150, 255))

    def _build_single_tab(self) -> None:
        with dpg.tab(label="单条预测", tag="single_tab"):
            with dpg.group(horizontal=True):
                with dpg.child_window(width=430, height=622, border=True):
                    dpg.add_text("① 输入观测条件")
                    dpg.add_text(
                        "手动填写一次观鸟清单的日期、位置和天气；也可以到“批量导入”页读取 CSV。",
                        wrap=390,
                        color=(95, 103, 111),
                    )
                    dpg.add_spacer(height=6)
                    with dpg.table(
                        header_row=False,
                        policy=dpg.mvTable_SizingStretchProp,
                        width=390,
                    ):
                        dpg.add_table_column(init_width_or_weight=0.34)
                        dpg.add_table_column(init_width_or_weight=0.66)
                        self._input_row("日期（YYYY-MM-DD）", "in_date", DEFAULTS["date"])
                        self._input_row("时间（HH:MM）", "in_time", DEFAULTS["time"])
                        self._input_row("纬度（度）", "in_lat", DEFAULTS["lat"])
                        self._input_row("经度（度）", "in_lon", DEFAULTS["lon"])
                        self._input_row("最高温（℃）", "in_temp_max", DEFAULTS["temp_max"])
                        self._input_row("最低温（℃）", "in_temp_min", DEFAULTS["temp_min"])
                        self._input_row("降水（mm）", "in_precip", DEFAULTS["precip"])
                        self._input_row("最大风速（km/h）", "in_wind_max", DEFAULTS["wind_max"])
                        self._input_row("平均湿度（%）", "in_humidity", DEFAULTS["humidity_mean"])
                        with dpg.table_row():
                            dpg.add_text("是否降雨")
                            dpg.add_combo(
                                ["0 不下雨", "1 下雨"],
                                default_value="0 不下雨",
                                tag="in_rain",
                                width=200,
                            )
                    dpg.add_spacer(height=8)
                    with dpg.group(horizontal=True):
                        dpg.add_button(label="预测风险", tag="btn_predict", callback=self.predict_single, width=120)
                        dpg.add_button(label="恢复示例", callback=self.load_defaults, width=100)
                        dpg.add_button(label="清空", callback=self.clear_single, width=80)
                    dpg.add_spacer(height=8)
                    dpg.add_text("", tag="single_status", wrap=390, color=(95, 103, 111))
                    dpg.add_spacer(height=6)
                    dpg.add_text(
                        "说明：概率表示“本次清单记录到该物种”的模型估计，"
                        "受观察时长、调查者经验和漏记影响，不等同于真实占据概率。",
                        wrap=390,
                        color=(110, 118, 126),
                    )

                with dpg.child_window(width=760, height=622, border=False, no_scrollbar=True):
                    dpg.add_text("② 预测结果")
                    with dpg.group(horizontal=True):
                        for index, species in enumerate(SPECIES):
                            with dpg.child_window(
                                width=238,
                                height=158,
                                border=True,
                                no_scrollbar=True,
                                tag=f"card_{index}",
                            ):
                                dpg.add_text(species, tag=f"card_species_{index}", color=(80, 90, 100))
                                dpg.add_text("—", tag=f"card_prob_{index}", color=(35, 42, 49))
                                dpg.add_text("—", tag=f"card_level_{index}", color=(95, 103, 111))
                                dpg.add_text("阈值 —", tag=f"card_threshold_{index}", color=(135, 143, 151))
                    dpg.add_spacer(height=4)
                    with dpg.plot(
                        tag="prob_plot",
                        height=158,
                        width=-1,
                        anti_aliased=True,
                        no_title=True,
                        no_mouse_pos=True,
                    ):
                        dpg.add_plot_legend()
                        dpg.add_plot_axis(dpg.mvXAxis, label="目标物种", tag="prob_x")
                        with dpg.plot_axis(
                            dpg.mvYAxis,
                            label="预测出现概率（0–1）",
                            tag="prob_y",
                        ):
                            dpg.set_axis_limits("prob_y", 0.0, 1.0)
                    dpg.add_spacer(height=4)
                    with dpg.group(horizontal=True):
                        dpg.add_text("月度风险曲线：")
                        dpg.add_combo(
                            SPECIES,
                            default_value=SPECIES[0],
                            tag="curve_species",
                            width=120,
                            callback=self.update_monthly_curve,
                        )
                        dpg.add_text("固定当前地点与天气，只改变月份", color=(135, 143, 151))
                    with dpg.plot(
                        tag="month_plot",
                        height=150,
                        width=-1,
                        anti_aliased=True,
                        no_title=True,
                        no_mouse_pos=True,
                    ):
                        dpg.add_plot_legend()
                        dpg.add_plot_axis(dpg.mvXAxis, label="月份（1–12 月）", tag="month_x")
                        with dpg.plot_axis(
                            dpg.mvYAxis,
                            label="预测出现概率（0–1）",
                            tag="month_y",
                        ):
                            dpg.set_axis_limits("month_y", 0.0, 1.0)
                    dpg.add_text("", tag="recommendation", wrap=740, color=(45, 100, 130))

    def _input_row(self, label: str, tag: str, value: str) -> None:
        with dpg.table_row():
            dpg.add_text(label)
            dpg.add_input_text(
                tag=tag,
                default_value=value,
                width=200,
                tab_input=True,
            )

    def _build_batch_tab(self) -> None:
        with dpg.tab(label="批量导入", tag="batch_tab"):
            dpg.add_text("① 导入 CSV 并批量预测")
            dpg.add_text(
                "文件必须包含 date、time、lat、lon、temp_max、temp_min、precip、wind_max、"
                "humidity_mean 九列；is_rainy 可省略，省略时按降水是否大于 0 自动判断。",
                wrap=1160,
                color=(95, 103, 111),
            )
            with dpg.group(horizontal=True):
                dpg.add_input_text(
                    tag="batch_path",
                    default_value=str(SAMPLE_PATH),
                    width=720,
                )
                dpg.add_button(label="浏览 CSV", callback=lambda: dpg.show_item("batch_file_dialog"))
                dpg.add_button(label="加载示例", callback=self.load_sample_batch)
                dpg.add_button(label="开始预测", callback=self.run_batch)
            dpg.add_text("", tag="batch_status", wrap=1160, color=(95, 103, 111))
            dpg.add_spacer(height=6)
            with dpg.group(horizontal=True):
                with dpg.child_window(width=850, height=390, border=True):
                    dpg.add_text("批量结果（最多显示前 200 行）", color=(80, 90, 100))
                    with dpg.child_window(tag="batch_table_host", height=340, border=False):
                        pass
                with dpg.child_window(width=330, height=390, border=True):
                    dpg.add_text("结果摘要", color=(80, 90, 100))
                    dpg.add_text("", tag="batch_summary", wrap=300, color=(55, 65, 75))
                    with dpg.plot(
                        tag="batch_hist",
                        height=200,
                        width=-1,
                        anti_aliased=True,
                        no_title=True,
                        no_mouse_pos=True,
                    ):
                        dpg.add_plot_legend()
                        dpg.add_plot_axis(dpg.mvXAxis, label="最高概率区间", tag="batch_x")
                        with dpg.plot_axis(
                            dpg.mvYAxis,
                            label="清单数（条）",
                            tag="batch_y",
                        ):
                            pass
            with dpg.group(horizontal=True):
                dpg.add_button(
                    label="导出预测结果 CSV",
                    tag="batch_export",
                    callback=lambda: dpg.show_item("save_file_dialog"),
                    enabled=False,
                    width=170,
                )
                dpg.add_text(
                    "导出文件包含三个物种的概率、风险等级、首选物种和最高概率。",
                    color=(135, 143, 151),
                )

    def _build_info_tab(self) -> None:
        with dpg.tab(label="模型说明", tag="info_tab"):
            dpg.add_text("① 模型与指标")
            dpg.add_text(
                "应用调用指南三保存的三个地图模型。地图模型只使用日期、位置和天气，"
                "不使用清单记录数、个体数或 iNat 特征，便于对未调查网格做相对风险排序。",
                wrap=1160,
                color=(95, 103, 111),
            )
            with dpg.table(
                header_row=True,
                policy=dpg.mvTable_SizingStretchProp,
                width=1120,
                borders_innerV=True,
                borders_outerV=True,
                borders_innerH=True,
                borders_outerH=True,
            ):
                for label in ["物种", "模型", "判定阈值", "测试 PR-AUC", "测试 ROC-AUC", "测试 F1"]:
                    dpg.add_table_column(label=label)
                for row in model_summary_rows():
                    with dpg.table_row():
                        for value in row:
                            dpg.add_text(value)
            dpg.add_spacer(height=10)
            dpg.add_text("② 输入特征（13 个）")
            dpg.add_text("、".join(FEATURES), wrap=1160, color=(55, 65, 75))
            dpg.add_spacer(height=10)
            dpg.add_text("③ 结果解释与适用边界")
            dpg.add_text(
                "• 概率是“本次清单记录到该物种”的模型估计，不是真实占据概率。\n"
                "• 风险等级按验证集选定阈值划分：高于阈值 0.20 为“高”，达到阈值为“中”，低于阈值为“低”。\n"
                "• 红耳鹎模型相对稳定；池鹭阳性样本少，适合高召回筛查；白鹡鸰在 2025 年测试集上出现明显时间漂移。\n"
                "• 地图模型不能外推到南宁市以外的地点；输入经纬度超出南宁范围时应重新确认。\n"
                "• 结果适合做观鸟地点和月份的相对排序，不应作为单点“一定有/一定没有”的结论。",
                wrap=1160,
                color=(55, 65, 75),
            )
            dpg.add_spacer(height=10)
            dpg.add_text("④ 扩展功能")
            dpg.add_text(
                "• 批量 CSV 预测与结果导出，便于一次评估多条清单或多次出行计划。\n"
                "• 固定地点和天气的 12 个月风险曲线，自动给出首选物种和最佳观察月份。\n"
                "• 输入校验与错误提示：日期、时间、经纬度、温度、降水、湿度和 CSV 列缺失都会给出具体位置。\n"
                "• 样例文件随安装包提供，安装后位于“安装目录\\app\\assets\\sample_input.csv”。",
                wrap=1160,
                color=(55, 65, 75),
            )
            dpg.add_spacer(height=10)
            with dpg.group(horizontal=True):
                dpg.add_button(label="打开样例所在文件夹", callback=self.open_sample_folder, width=180)
                dpg.add_text(str(SAMPLE_PATH), color=(110, 118, 126))

    # --------------------------------------------------------------- callbacks
    def load_defaults(self, sender=None, app_data=None, user_data=None) -> None:
        for key, value in DEFAULTS.items():
            tag = {
                "date": "in_date",
                "time": "in_time",
                "lat": "in_lat",
                "lon": "in_lon",
                "temp_max": "in_temp_max",
                "temp_min": "in_temp_min",
                "precip": "in_precip",
                "wind_max": "in_wind_max",
                "humidity_mean": "in_humidity",
                "is_rainy": "in_rain",
            }[key]
            if tag == "in_rain":
                dpg.set_value(tag, "1 下雨" if value == "1" else "0 不下雨")
            else:
                dpg.set_value(tag, value)
        dpg.set_value("single_status", "已载入示例输入，可直接点击“预测风险”或修改后重试。")

    def clear_single(self, sender=None, app_data=None, user_data=None) -> None:
        for tag in (
            "in_date",
            "in_time",
            "in_lat",
            "in_lon",
            "in_temp_max",
            "in_temp_min",
            "in_precip",
            "in_wind_max",
            "in_humidity",
        ):
            dpg.set_value(tag, "")
        dpg.set_value("in_rain", "0 不下雨")
        dpg.set_value("single_status", "已清空。请填写日期、时间、经纬度和天气后预测。")
        dpg.delete_item("prob_y", children_only=True)
        dpg.delete_item("month_y", children_only=True)
        for index in range(3):
            dpg.set_value(f"card_prob_{index}", "—")
            dpg.set_value(f"card_level_{index}", "—")
            dpg.set_value(f"card_threshold_{index}", "阈值 —")
        dpg.set_value("recommendation", "")

    def _read_single_values(self) -> dict:
        rain_text = str(dpg.get_value("in_rain"))
        return {
            "date": dpg.get_value("in_date"),
            "time": dpg.get_value("in_time"),
            "lat": dpg.get_value("in_lat"),
            "lon": dpg.get_value("in_lon"),
            "temp_max": dpg.get_value("in_temp_max"),
            "temp_min": dpg.get_value("in_temp_min"),
            "precip": dpg.get_value("in_precip"),
            "wind_max": dpg.get_value("in_wind_max"),
            "humidity_mean": dpg.get_value("in_humidity"),
            "is_rainy": "1" if rain_text.startswith("1") else "0",
        }

    def predict_single(self, sender=None, app_data=None, user_data=None) -> None:
        try:
            result = self.predictor.predict_one(self._read_single_values())
        except InputError as exc:
            dpg.set_value("single_status", f"输入有误：{exc}")
            dpg.configure_item("single_status", color=(190, 60, 55))
            return
        except Exception as exc:
            dpg.set_value("single_status", f"预测失败：{exc}")
            dpg.configure_item("single_status", color=(190, 60, 55))
            return
        self.single_result = result
        for index, species in enumerate(SPECIES):
            probability = result.probabilities[species]
            level = result.levels[species]
            dpg.set_value(f"card_prob_{index}", f"{probability:.1%}")
            dpg.set_value(f"card_level_{index}", f"风险等级：{level}")
            dpg.set_value(
                f"card_threshold_{index}",
                f"判定阈值 {self.predictor.thresholds[species]:.2f}",
            )
            dpg.configure_item(f"card_level_{index}", color=risk_color(level))
            dpg.configure_item(f"card_prob_{index}", color=risk_color(level))
        dpg.set_value("single_status", "预测完成。柱状图显示三个物种的概率，下方曲线显示月份变化。")
        dpg.configure_item("single_status", color=(45, 110, 85))
        self._draw_probability_plot(result.probabilities)
        self.update_monthly_curve()
        dpg.set_value("recommendation", result.recommendation)

    def _draw_probability_plot(self, probabilities: dict[str, float]) -> None:
        dpg.delete_item("prob_y", children_only=True)
        values = [probabilities[species] for species in SPECIES]
        dpg.add_bar_series(
            [0.0, 1.0, 2.0],
            values,
            parent="prob_y",
            label="预测出现概率",
            weight=0.55,
        )
        dpg.set_axis_ticks(
            "prob_x",
            tuple((species, float(index)) for index, species in enumerate(SPECIES)),
        )
        dpg.set_axis_limits("prob_x", -0.6, 2.6)
        dpg.set_axis_limits("prob_y", 0.0, 1.0)

    def update_monthly_curve(self, sender=None, app_data=None, user_data=None) -> None:
        try:
            species = str(dpg.get_value("curve_species")) or SPECIES[0]
            values = self._read_single_values()
            features = self.predictor._matrix(
                [
                    self._build_features_from_values(values)
                ]
            ).iloc[0].to_dict()
            curve = self.predictor.monthly_curve(features, species)
        except InputError:
            return
        except Exception:
            return
        dpg.delete_item("month_y", children_only=True)
        months = list(range(1, 13))
        dpg.add_line_series(
            [float(month) for month in months],
            [curve[month] for month in months],
            parent="month_y",
            label=species,
        )
        threshold = self.predictor.thresholds[species]
        try:
            dpg.add_inf_line_series(
                [threshold],
                parent="month_y",
                label=f"判定阈值 {threshold:.2f}",
                horizontal=True,
            )
        except Exception:
            pass
        dpg.set_axis_ticks(
            "month_x",
            tuple((str(month), float(month)) for month in months),
        )
        dpg.set_axis_limits("month_x", 0.5, 12.5)
        dpg.set_axis_limits("month_y", 0.0, 1.0)

    def _build_features_from_values(self, values: dict) -> dict:
        from core import build_feature_dict

        return build_feature_dict(
            values["date"],
            values["time"],
            values["lat"],
            values["lon"],
            values["temp_max"],
            values["temp_min"],
            values["precip"],
            values["wind_max"],
            values["humidity_mean"],
            values["is_rainy"],
        )

    def _on_batch_file(self, sender, app_data) -> None:
        path = app_data.get("file_path_name", "")
        if path:
            dpg.set_value("batch_path", path)
            self.run_batch()

    def load_sample_batch(self, sender=None, app_data=None, user_data=None) -> None:
        dpg.set_value("batch_path", str(SAMPLE_PATH))
        self.run_batch()

    def run_batch(self, sender=None, app_data=None, user_data=None) -> None:
        path = str(dpg.get_value("batch_path")).strip()
        try:
            frame = read_table(path)
            results = self.predictor.predict_batch(frame)
        except InputError as exc:
            self.batch_results = None
            dpg.configure_item("batch_export", enabled=False)
            dpg.set_value("batch_status", f"导入失败：{exc}")
            dpg.configure_item("batch_status", color=(190, 60, 55))
            return
        except Exception as exc:
            self.batch_results = None
            dpg.configure_item("batch_export", enabled=False)
            dpg.set_value("batch_status", f"预测失败：{exc}")
            dpg.configure_item("batch_status", color=(190, 60, 55))
            return
        self.batch_results = results
        dpg.configure_item("batch_export", enabled=True)
        dpg.set_value(
            "batch_status",
            f"读取成功：{len(results)} 条清单，已生成三个物种的概率和风险等级。",
        )
        dpg.configure_item("batch_status", color=(45, 110, 85))
        self._draw_batch_table(results)
        self._draw_batch_summary(results)
        self._draw_batch_histogram(results)

    def _draw_batch_table(self, results: pd.DataFrame) -> None:
        dpg.delete_item("batch_table_host", children_only=True)
        with dpg.table(
            parent="batch_table_host",
            header_row=True,
            policy=dpg.mvTable_SizingStretchProp,
            borders_innerV=True,
            borders_outerV=True,
            borders_innerH=True,
            borders_outerH=True,
            scrollY=True,
            height=320,
        ):
            for label in TABLE_COLUMNS:
                dpg.add_table_column(label=label)
            for _, row in results.head(200).iterrows():
                with dpg.table_row():
                    dpg.add_text(str(row.get("date", "")))
                    dpg.add_text(str(row.get("time", "")))
                    dpg.add_text(f"{float(row.get('lat', 0)):.4f}")
                    dpg.add_text(f"{float(row.get('lon', 0)):.4f}")
                    for species in SPECIES:
                        probability = float(row[f"{species}_概率"])
                        level = row[f"{species}_等级"]
                        dpg.add_text(f"{probability:.1%} {level}")
                    dpg.add_text(str(row.get("首选物种", "")))
        if len(results) > 200:
            dpg.add_text(
                f"仅显示前 200 行，共 {len(results)} 行；导出文件包含全部结果。",
                parent="batch_table_host",
                color=(135, 143, 151),
            )

    def _draw_batch_summary(self, results: pd.DataFrame) -> None:
        lines = [f"清单数：{len(results)} 条"]
        for species in SPECIES:
            high = int((results[f"{species}_等级"] == "高").sum())
            mean = float(results[f"{species}_概率"].mean())
            lines.append(f"{species}：平均 {mean:.1%}，高风险 {high} 条")
        top = results["首选物种"].value_counts()
        if len(top):
            lines.append(f"首选次数最多：{top.index[0]}（{int(top.iloc[0])} 条）")
        lines.append("提示：批量结果是相对风险，不是真实占据率。")
        dpg.set_value("batch_summary", "\n".join(lines))

    def _draw_batch_histogram(self, results: pd.DataFrame) -> None:
        values = results["最高概率"].to_numpy(dtype=float)
        counts, edges = np.histogram(values, bins=np.linspace(0, 1, 11))
        dpg.delete_item("batch_y", children_only=True)
        centers = (edges[:-1] + edges[1:]) / 2
        dpg.add_bar_series(
            centers.tolist(),
            counts.astype(float).tolist(),
            parent="batch_y",
            label="清单数",
            weight=0.8,
        )
        dpg.set_axis_ticks(
            "batch_x",
            tuple((f"{value:.1f}", float(value)) for value in np.linspace(0.0, 1.0, 6)),
        )
        dpg.set_axis_limits("batch_x", 0.0, 1.0)
        dpg.set_axis_limits("batch_y", 0.0, max(1.0, float(counts.max()) * 1.15))

    def _on_save_file(self, sender, app_data) -> None:
        path = app_data.get("file_path_name", "")
        if not path or self.batch_results is None:
            return
        try:
            write_results(self.batch_results, path)
        except InputError as exc:
            dpg.set_value("batch_status", f"导出失败：{exc}")
            dpg.configure_item("batch_status", color=(190, 60, 55))
            return
        dpg.set_value("batch_status", f"已导出：{path}")
        dpg.configure_item("batch_status", color=(45, 110, 85))

    def open_sample_folder(self, sender=None, app_data=None, user_data=None) -> None:
        folder = SAMPLE_PATH.parent
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)  # type: ignore[attr-defined]
            else:
                os.system(f'xdg-open "{folder}" >/dev/null 2>&1 &')
        except Exception:
            pass
