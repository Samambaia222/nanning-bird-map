"""Minimal Streamlit dashboard for the Nanning bird checklist data."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import MODELS_DIR, PROCESSED_DIR, TARGET_COLUMNS

st.set_page_config(page_title="南宁城市观鸟地图", layout="wide")

DATA_PATH = PROCESSED_DIR / "checklists.csv"
METRICS_PATH = MODELS_DIR / "metrics.json"


@st.cache_data
def load_data(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


st.title("南宁城市观鸟地图")
st.caption("基于 eBird 观鸟清单的城市鸟类出现概率预测 · 课程项目演示")

if not DATA_PATH.exists():
    st.error("还没有生成清单数据。")
    st.code(
        "python -m src.collect_ebird_gbif --max-pages 2\n"
        "python -m src.build_dataset\n"
        "streamlit run app.py",
        language="bash",
    )
    st.stop()

df = load_data(DATA_PATH)
if df.empty:
    st.warning("清单表是空的，请先运行采集脚本。")
    st.stop()

available_targets = [cn for cn in TARGET_COLUMNS if TARGET_COLUMNS[cn] in df.columns]
if not available_targets:
    st.error("找不到目标物种列，请检查 src/build_dataset.py 的输出。")
    st.stop()

with st.sidebar:
    st.header("筛选")
    species_cn = st.selectbox("目标物种", available_targets)
    years = sorted(pd.to_numeric(df["year"], errors="coerce").dropna().astype(int).unique())
    if years:
        year_range = st.slider(
            "年份",
            min_value=int(min(years)),
            max_value=int(max(years)),
            value=(int(min(years)), int(max(years))),
        )
    else:
        year_range = None
    st.markdown("---")
    st.markdown("**数据说明**")
    st.write("地图上的点是一次 eBird 观鸟清单，不是鸟类个体位置。")

target = TARGET_COLUMNS[species_cn]
view = df.copy()
if year_range:
    years_numeric = pd.to_numeric(view["year"], errors="coerce")
    view = view[(years_numeric >= year_range[0]) & (years_numeric <= year_range[1])]

if view.empty:
    st.warning("当前筛选条件下没有数据。")
    st.stop()

positive = view[view[target] == 1]

col1, col2, col3 = st.columns(3)
col1.metric("观鸟清单数", f"{len(view):,}")
col2.metric(f"记录到{species_cn}的清单", f"{len(positive):,}")
col3.metric("出现率", f"{view[target].mean():.1%}")

st.subheader("出现点位")
map_data = positive.dropna(subset=["lat", "lon"])[["lat", "lon"]]
if map_data.empty:
    st.info("当前筛选下没有可绘制的点位。")
else:
    st.map(map_data, zoom=10)

st.subheader("高频观鸟点")
if "locality" in view.columns:
    top = (
        view.groupby("locality", dropna=True)
        .agg(checklists=("event_id", "count"), positive=(target, "sum"))
        .query("checklists >= 3")
        .assign(rate=lambda x: x["positive"] / x["checklists"])
        .sort_values(["rate", "checklists"], ascending=False)
        .head(15)
        .reset_index()
    )
    if top.empty:
        st.info("没有足够重复的观鸟点。")
    else:
        st.dataframe(top, use_container_width=True)
else:
    st.info("数据中没有 locality 字段。")

if METRICS_PATH.exists():
    with st.expander("查看模型指标"):
        st.json(json.loads(METRICS_PATH.read_text(encoding="utf-8")))

st.caption(
    "数据来源：eBird Observation Dataset（经 GBIF）、iNaturalist、"
    "Open-Meteo、OpenStreetMap。仅用于课程研究。"
)
