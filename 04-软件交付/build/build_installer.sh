#!/usr/bin/env bash
# 用 NSIS 生成 Windows 安装程序（安装向导）
# 依赖：makensis（Debian/Ubuntu: apt-get install nsis）
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST="$(cd "$HERE/.." && pwd)/dist"
WORK="${WORK:-/tmp/nanning-build}"
STAGE="$WORK/stage"
OUT="$DIST/NanningBirdMap-1.0.0-win64-setup.exe"

if [ ! -d "$STAGE/python" ]; then
  echo "未找到 $STAGE，请先运行 build_windows_app.sh" >&2
  exit 1
fi

mkdir -p "$DIST"
cd "$HERE"
makensis -DSTAGE="$STAGE" -DOUTFILE="$OUT" installer.nsi
ls -lh "$OUT"
python3 - "$OUT" <<'PY'
import sys
from pathlib import Path
size = Path(sys.argv[1]).stat().st_size
print(f"安装包大小：{size/1024/1024:.1f} MB（要求 < 100 MB）")
PY
