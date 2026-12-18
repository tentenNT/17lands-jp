"""④ カードプール構成分析。"""

import altair as alt
import pandas as pd
import streamlit as st

from src.card_mapper import merge_ratings_cards
from src.metrics import add_shrunk_gih
from src.pool_analysis import add_tags, curve_table, signpost_uncommons, tag_counts
from src.ui import COLOR_JA, RARITY_JA, attribution, card_detail, dataset_picker, pct

st.set_page_config(page_title="カードプール構成 | 17Lands JP", layout="wide")
st.title("④ カードプール構成分析")
st.caption(
    "ドラフトで実際に流れるプール（17Lands game data に現れたカード）の構成を見ます。"
    "役割タグはオラクルテキストからの自動判定で、候補として読んでください（data/tags_manual.csv で上書き可能）。"
)

data = dataset_picker()
if data is None:
    st.stop()

cards = data["cards"][data["cards"]["in_17lands_pool"]].copy()
cards = cards[~cards["is_basic_land"]]
cards = add_tags(cards)
rated = merge_ratings_cards(data["card_ratings"], data["cards"])
rated = add_shrunk_gih(rated[~rated["is_basic_land"].fillna(False)], min_n=500)

cols = st.columns(4)
cols[0].metric("プール総数", f"{len(cards)}枚")
cols[1].metric("コモン", f"{(cards['rarity'] == 'common').sum()}枚")
cols[2].metric("アンコモン", f"{(cards['rarity'] == 'uncommon').sum()}枚")
cols[3].metric("レア+神話", f"{cards['rarity'].isin(['rare', 'mythic']).sum()}枚")

st.subheader("色×レアリティ")
pivot = (
    cards.groupby(["color_group", "rarity"]).size().unstack(fill_value=0)
    .reindex(index=["W", "U", "B", "R", "G", "M", "C"])
)
pivot.index = [COLOR_JA[c] for c in pivot.index]
pivot.columns = [RARITY_JA.get(c, c) for c in pivot.columns]
st.dataframe(pivot, width="stretch")

st.subheader("マナカーブ（色別・土地除く）")
curve = curve_table(cards)
curve["色"] = curve["color_group"].map(COLOR_JA)
chart = (
    alt.Chart(curve)
    .mark_bar()
    .encode(
        x=alt.X("cmc_bucket:O", title="マナ総量（6は6以上）"),
        y=alt.Y("count:Q", title="枚数"),
        color=alt.Color("色:N"),
        column=alt.Column("色:N", title=None),
        tooltip=["色", "cmc_bucket", "count"],
    )
)
st.altair_chart(chart, width="stretch")

st.subheader("役割タグ（コモン+アンコモン）")
st.caption("除去の枚数は「同程度の GIH なら除去を優先」の前提がそのセットでどれだけ成り立つかを見る材料です。")
tc = tag_counts(cards, rarity_in=["common", "uncommon"])
if not tc.empty:
    tc["色"] = tc["color"].map(COLOR_JA)
    chart = (
        alt.Chart(tc)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="枚数"),
            y=alt.Y("tag:N", title="タグ", sort="-x"),
            color=alt.Color("色:N"),
            tooltip=["色", "tag", "count"],
        )
    )
    st.altair_chart(chart, width="stretch")

removal = cards[cards["tags"].apply(lambda t: "除去" in t)]
st.markdown(f"**除去タグのカード（{len(removal)}枚）**")
removal_rated = rated[rated["name"].isin(removal["name"])].sort_values("gih_wr_shrunk", ascending=False)
st.dataframe(pd.DataFrame({
    "カード名": removal_rated["name_ja"], "色": removal_rated["color_group"].map(COLOR_JA),
    "レア": removal_rated["rarity"].map(RARITY_JA), "マナ": removal_rated["cmc"],
    "Tier": removal_rated["tier"], "GIH WR": removal_rated["gih_wr"] * 100,
    "#GIH": removal_rated["gih_n"].astype(int),
}), hide_index=True, width="stretch",
    column_config={"GIH WR": st.column_config.NumberColumn(format="%.1f%%")})

st.subheader("サインポスト・アンコモン（2色）")
signposts = signpost_uncommons(cards)
sp_rated = rated[rated["name"].isin(signposts["name"])].sort_values("colors")
st.dataframe(pd.DataFrame({
    "色ペア": sp_rated["colors"], "カード名": sp_rated["name_ja"],
    "マナ": sp_rated["cmc"], "Tier": sp_rated["tier"],
    "GIH WR": sp_rated["gih_wr"] * 100, "#GIH": sp_rated["gih_n"].astype(int),
}), hide_index=True, width="stretch",
    column_config={"GIH WR": st.column_config.NumberColumn(format="%.1f%%")})
st.caption("サインポストの GIH が低い色ペアは、アーキタイプ自体の弱さか、サインポストが罠か、③のプレミアムと合わせて判断してください。")

st.subheader("キーワード頻度")
kw_rows = []
for _, r in cards.iterrows():
    for kw in str(r["keywords"]).split(","):
        kw = kw.strip()
        if kw:
            kw_rows.append({"keyword": kw, "color": r["color_group"]})
if kw_rows:
    kw_df = pd.DataFrame(kw_rows).groupby(["keyword", "color"]).size().rename("count").reset_index()
    kw_df["色"] = kw_df["color"].map(COLOR_JA)
    chart = (
        alt.Chart(kw_df)
        .mark_bar()
        .encode(x=alt.X("count:Q", title="枚数"), y=alt.Y("keyword:N", sort="-x", title="キーワード"),
                color=alt.Color("色:N"), tooltip=["色", "keyword", "count"])
    )
    st.altair_chart(chart, width="stretch")

st.subheader("カード詳細")
pick = st.selectbox("カード", rated.sort_values("gih_wr_shrunk", ascending=False)["name"].tolist(),
                    format_func=lambda n: rated.set_index("name").loc[n, "name_ja"])
if pick:
    card_detail(rated.set_index("name").loc[pick])
attribution()
