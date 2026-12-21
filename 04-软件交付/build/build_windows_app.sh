#!/usr/bin/env bash
# 构建 Windows 免安装目录（build 目录 → ../dist/stage）
#
# 思路：不在 Windows 上安装 Python，而是把官方 NuGet 版 CPython 3.14 的
# 解释器目录和 cp314 的 Windows 轮子解压到同一个目录，再用 mingw 编译一个
# 两百多 KB 的启动器 BirdMap.exe。这样得到的目录结构与安装后的程序完全一致，
# 也不需要单文件打包工具。
#
# 依赖：unzip、pip（可联网）、x86_64-w64-mingw32-gcc、x86_64-w64-mingw32-windres
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST="$(cd "$HERE/.." && pwd)/dist"
WORK="${WORK:-/tmp/nanning-build}"
STAGE="$WORK/stage"
PY_VER="3.14.8"
WHEELS=(
  "numpy==2.5.3"
  "scipy==1.18.0"
  "pandas==3.0.5"
  "scikit-learn==1.9.1"
  "joblib==1.6.0"
  "threadpoolctl==3.8.0"
  "dearpygui==2.3.1"
  # 以上 7 个包的间接依赖，缺任何一个都会在启动时报 ImportError
  "narwhals==2.31.0"
  "cloudpickle==3.1.2"
  "python-dateutil==2.9.0.post0"
  "six==1.17.0"
  "tzdata==2025.2"
)

mkdir -p "$WORK/pkg" "$WORK/wheels" "$STAGE"

echo "== 1/5 下载 NuGet 版 Python ${PY_VER}"
if [ ! -f "$WORK/python.nupkg" ]; then
  curl -L -o "$WORK/python.nupkg" \
    "https://www.nuget.org/api/v2/package/python/${PY_VER}"
fi
unzip -q -o "$WORK/python.nupkg" -d "$WORK/pkg"

echo "== 2/5 下载 Windows 轮子（cp314 / win_amd64）"
pip download --no-deps --only-binary=:all: \
  --platform win_amd64 --python-version 3.14 --implementation cp \
  -d "$WORK/wheels" "${WHEELS[@]}"

echo "== 3/5 组装 python 运行环境"
rm -rf "$STAGE/python"
cp -r "$WORK/pkg/tools" "$STAGE/python"
cd "$STAGE/python"
rm -rf include libs Lib/test Lib/idlelib Lib/turtledemo Lib/lib2to3 Lib/ensurepip
rm -rf Lib/site-packages/pip Lib/site-packages/pip-*.dist-info
for wheel in "$WORK"/wheels/*.whl; do
  unzip -q -o "$wheel" -d Lib/site-packages
done
# 只保留运行期需要的文件
find . -name "*.lib" -delete
find . -type d -name "tests" -prune -exec rm -rf {} + 2>/dev/null || true
find . -type d -name "__pycache__" -prune -exec rm -rf {} + 2>/dev/null || true

echo "== 4/5 复制应用代码与模型"
rm -rf "$STAGE/app"
mkdir -p "$STAGE/app"
rsync -a --exclude "__pycache__" --exclude "*.pyc" --exclude "error.log" \
  "$HERE/../代码/app/" "$STAGE/app/"

echo "== 5/5 编译启动器 BirdMap.exe"
cd "$HERE"
x86_64-w64-mingw32-windres app.rc -O coff -o "$WORK/app.res"
x86_64-w64-mingw32-gcc -O2 -mwindows launcher.c "$WORK/app.res" \
  -o "$STAGE/BirdMap.exe" -luser32 -lkernel32
cp "$HERE/使用说明.txt" "$STAGE/使用说明.txt"

echo "完成：$STAGE"
du -sh "$STAGE"/*
