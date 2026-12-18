"""① カード勝率一覧。"""

import altair as alt
import pandas as pd
import streamlit as st

from src.card_mapper import merge_ratings_cards
from src.metrics import add_shrunk_gih
from src.ui import COLOR_JA, RARITY_JA, attribution, card_detail, dataset_picker, pct

st.set_page_config(page_title="カード勝率一覧 | 17Lands JP", layout="wide")
st.title("① カード勝率一覧")
st.caption("GIH WR を主指標に、母数で縮小した評価と信頼区間を併記します。行を選ぶと詳細が出ます。")

data = dataset_picker()
if data is None:
    st.stop()

df = merge_ratings_cards(data["card_ratings"], data["cards"])
df = df[~df["is_basic_land"].fillna(False)]

with st.sidebar:
    st.subheader("絞り込み")
    min_n = st.slider("#GIH 下限", 0, 5000, 500, step=100)
    colors = st.multiselect("色", ["W", "U", "B", "R", "G", "M", "C"],
                            format_func=lambda c: COLOR_JA[c])
    rarities = st.multiselect("レアリティ", ["common", "uncommon", "rare", "mythic"],
                               format_func=lambda r: RARITY_JA[r])
    query = st.text_input("カード名検索（日本語/英語）")
    prior_n = st.slider("縮小の強さ（事前母数）", 0, 2000, 500, step=100,
                        help="大きいほど母数の少ないカードが全体平均に寄ります")

df = add_shrunk_gih(df, prior_n=float(prior_n), min_n=float(min_n))
view = df[df["gih_n"] >= min_n].copy()
if colors:
    view = view[view["color_group"].isin(colors)]
if rarities:
    view = view[view["rarity"].isin(rarities)]
if query:
    q = query.lower()
    view = view[
        view["name_ja"].fillna("").str.lower().str.contains(q)
        | view["name"].str.lower().str.contains(q)
    ]
view = view.sort_values("gih_wr_shrunk", ascending=False)

st.write(f"**{len(view)}枚**（全体平均 GIH WR {pct(df.attrs.get('prior_wr'))}）")

table = pd.DataFrame({
    "Tier": view["tier"],
    "カード名": view["name_ja"],
    "英名": view["name"],
    "色": view["color_group"].map(COLOR_JA),
    "レア": view["rarity"].map(RARITY_JA),
    "マナ": view["cmc"],
    "GIH WR": view["gih_wr"] * 100,
    "縮小GIH": view["gih_wr_shrunk"] * 100,
    "95%CI": [f"{lo*100:.1f}–{hi*100:.1f}" for lo, hi in zip(view["gih_ci_low"], view["gih_ci_high"])],
    "#GIH": view["gih_n"].astype(int),
    "OH WR": view["oh_wr"] * 100,
    "GD WR": view["gd_wr"] * 100,
    "GP WR": view["gp_wr"] * 100,
    "IIH": view["iih_pp"],
})
event = st.dataframe(
    table, width="stretch", hide_index=True, height=520,
    on_select="rerun", selection_mode="single-row",
    column_config={
        "GIH WR": st.column_config.NumberColumn(format="%.1f%%"),
        "縮小GIH": st.column_config.NumberColumn(format="%.1f%%"),
        "OH WR": st.column_config.NumberColumn(format="%.1f%%"),
        "GD WR": st.column_config.NumberColumn(format="%.1f%%"),
        "GP WR": st.column_config.NumberColumn(format="%.1f%%"),
        "IIH": st.column_config.NumberColumn(format="%+.1fpp"),
    },
)

selected = event.selection.rows if event and event.selection else []
if selected:
    card_detail(view.iloc[selected[0]])

st.subheader("GIH WR × IIH（点の大きさ＝#GIH）")
st.caption("右上ほど「引くと強い」。IIH が高く GIH が並のカードは、引いた時の上振れが大きい勝ち筋カードの候補です。")
chart_df = view.copy()
chart_df["gih_pct"] = chart_df["gih_wr_shrunk"] * 100
chart = (
    alt.Chart(chart_df)
    .mark_circle(opacity=0.65)
    .encode(
        x=alt.X("gih_pct:Q", title="縮小 GIH WR (%)", scale=alt.Scale(zero=False)),
        y=alt.Y("iih_pp:Q", title="IIH (pp)"),
        size=alt.Size("gih_n:Q", title="#GIH"),
        color=alt.Color("rarity:N", title="レアリティ"),
        tooltip=["name_ja", "name", "gih_pct", "iih_pp", "gih_n"],
    )
    .interactive()
)
st.altair_chart(chart, width="stretch")
attribution()
