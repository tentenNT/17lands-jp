"""③ アーキタイプ別 GIH 分析。"""

import altair as alt
import pandas as pd
import streamlit as st

from src.card_mapper import merge_ratings_cards
from src.metrics import COLOR_PAIRS, archetype_premium
from src.ui import RARITY_JA, archetype_label, attribution, card_detail, dataset_picker, pct

st.set_page_config(page_title="アーキタイプ別GIH | 17Lands JP", layout="wide")
st.title("③ アーキタイプ別 GIH 分析")
st.caption(
    "アーキタイプ＝デッキのメインカラー（main_colors）。カードの「プレミアム」は"
    "そのアーキタイプでの縮小 GIH WR と全体 GIH WR の差で、母数が薄いカードは全体評価に寄せています。"
)

data = dataset_picker()
if data is None:
    st.stop()

colors = data["color_ratings"]
pairs = colors[colors["archetype"].isin(COLOR_PAIRS)].sort_values("wr", ascending=False)

st.subheader("アーキタイプ勝率（2色）")
chart = (
    alt.Chart(pairs.assign(wr_pct=pairs["wr"] * 100))
    .mark_bar()
    .encode(
        x=alt.X("wr_pct:Q", title="勝率 (%)", scale=alt.Scale(zero=False)),
        y=alt.Y("archetype:N", sort="-x", title="アーキタイプ"),
        tooltip=["archetype", "games", "wr_pct"],
    )
)
st.altair_chart(chart, width="stretch")
st.caption("試合数が少ないアーキタイプは勝率のブレが大きいので、試合数とセットで読んでください。")
st.dataframe(
    pd.DataFrame({
        "アーキタイプ": pairs["archetype"].map(archetype_label),
        "試合数": pairs["games"],
        "勝率": pairs["wr"] * 100,
    }),
    hide_index=True, width="stretch",
    column_config={"勝率": st.column_config.NumberColumn(format="%.1f%%")},
)

premium = archetype_premium(data["archetype_ratings"], data["card_ratings"])
premium = merge_ratings_cards(premium, data["cards"])
premium = premium[~premium["is_basic_land"].fillna(False)]

st.subheader("アーキタイプ詳細")
arch = st.selectbox("アーキタイプ", COLOR_PAIRS, format_func=archetype_label)
min_n = st.slider("#GIH 下限（アーキタイプ内）", 0, 2000, 300, step=50)
sub = premium[(premium["archetype"] == arch) & (premium["gih_n"] >= min_n)].copy()

col_up, col_down = st.columns(2)
with col_up:
    st.markdown(f"**{arch} で評価が上がるカード**")
    up = sub.sort_values("premium_pp", ascending=False).head(15)
    st.dataframe(pd.DataFrame({
        "カード名": up["name_ja"], "レア": up["rarity"].map(RARITY_JA),
        "全体GIH": up["overall_gih_wr"] * 100, f"{arch} GIH": up["gih_wr"] * 100,
        "プレミアム": up["premium_pp"], "#GIH": up["gih_n"].astype(int),
        "有意目安": up["premium_significant"].map({True: "○", False: "—"}),
    }), hide_index=True, width="stretch",
        column_config={"全体GIH": st.column_config.NumberColumn(format="%.1f%%"),
                       f"{arch} GIH": st.column_config.NumberColumn(format="%.1f%%"),
                       "プレミアム": st.column_config.NumberColumn(format="%+.1fpp")})
with col_down:
    st.markdown(f"**{arch} で評価が下がるカード**")
    down = sub.sort_values("premium_pp").head(15)
    st.dataframe(pd.DataFrame({
        "カード名": down["name_ja"], "レア": down["rarity"].map(RARITY_JA),
        "全体GIH": down["overall_gih_wr"] * 100, f"{arch} GIH": down["gih_wr"] * 100,
        "プレミアム": down["premium_pp"], "#GIH": down["gih_n"].astype(int),
        "有意目安": down["premium_significant"].map({True: "○", False: "—"}),
    }), hide_index=True, width="stretch",
        column_config={"全体GIH": st.column_config.NumberColumn(format="%.1f%%"),
                       f"{arch} GIH": st.column_config.NumberColumn(format="%.1f%%"),
                       "プレミアム": st.column_config.NumberColumn(format="%+.1fpp")})

st.subheader("コモン×アーキタイプ プレミアム・ヒートマップ")
st.caption("全体 #GIH 上位のコモン30枚。赤いセルほどそのアーキタイプで拾い得、青いほど罠寄りです。")
commons = premium[(premium["rarity"] == "common") & (premium["archetype"].isin(COLOR_PAIRS))]
top_commons = (
    commons.groupby("name")["overall_gih_n"].first().sort_values(ascending=False).head(30).index
)
heat = commons[commons["name"].isin(top_commons) & (commons["gih_n"] >= 100)]
heat_chart = (
    alt.Chart(heat)
    .mark_rect()
    .encode(
        x=alt.X("archetype:N", title="アーキタイプ", sort=COLOR_PAIRS),
        y=alt.Y("name_ja:N", title="コモン", sort="-x"),
        color=alt.Color("premium_pp:Q", title="プレミアム (pp)",
                        scale=alt.Scale(scheme="redblue", domainMid=0)),
        tooltip=["name_ja", "archetype", "premium_pp", "gih_n"],
    )
    .properties(height=520)
)
st.altair_chart(heat_chart, width="stretch")

st.subheader("カード詳細")
pick = st.selectbox("カード", sub.sort_values("premium_pp", ascending=False)["name"].tolist(),
                    format_func=lambda n: sub.set_index("name").loc[n, "name_ja"])
if pick:
    row = sub.set_index("name").loc[pick]
    card_detail(row)
    across = premium[premium["name"] == pick].sort_values("premium_pp", ascending=False)
    st.dataframe(pd.DataFrame({
        "アーキタイプ": across["archetype"].map(archetype_label),
        "GIH WR": across["gih_wr"] * 100, "プレミアム": across["premium_pp"],
        "#GIH": across["gih_n"].astype(int),
    }), hide_index=True, width="stretch",
        column_config={"GIH WR": st.column_config.NumberColumn(format="%.1f%%"),
                       "プレミアム": st.column_config.NumberColumn(format="%+.1fpp")})
attribution()
