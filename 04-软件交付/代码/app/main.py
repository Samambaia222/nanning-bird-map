"""Entry point for the Nanning city bird risk desktop application."""

from __future__ import annotations

import ctypes
import sys
import tempfile
import traceback
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
LOG_PATH = APP_DIR / "error.log"


def write_log(detail: str) -> Path:
    """Write the traceback next to the program, or to TEMP if that is read-only."""
    for candidate in (APP_DIR / "error.log", Path(tempfile.gettempdir()) / "nanning_bird_map_error.log"):
        try:
            candidate.write_text(detail, encoding="utf-8")
            return candidate
        except OSError:
            continue
    return LOG_PATH


def show_error(message: str) -> None:
    try:
        if sys.platform.startswith("win"):
            ctypes.windll.user32.MessageBoxW(0, message, "南宁城市观鸟地图", 0x10)
        else:
            print(message, file=sys.stderr)
    except Exception:
        print(message, file=sys.stderr)


def main() -> None:
    smoke_test = "--smoke-test" in sys.argv
    try:
        import dearpygui.dearpygui as dpg

        from ui import BirdMapApp

        dpg.create_context()
        startup_tab = "single"
        for argument in sys.argv:
            if argument.startswith("--tab="):
                startup_tab = argument.split("=", 1)[1]
        app = BirdMapApp(startup_tab=startup_tab)
        app.run(smoke_test=smoke_test)
    except Exception:
        detail = traceback.format_exc()
        log_path = write_log(detail)
        show_error(
            "程序启动失败。\n\n"
            f"错误信息：{detail.splitlines()[-1]}\n\n"
            f"详细日志：{log_path}\n\n"
            "请确认安装目录完整，尤其是 app/assets/models 下的模型文件。"
        )
        raise


if __name__ == "__main__":
    main()
