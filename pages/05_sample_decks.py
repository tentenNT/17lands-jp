"""⑤ アーキタイプ・サンプルデッキ（実トロフィーデッキ＋合成テンプレート）。"""

import json

import altair as alt
import pandas as pd
import streamlit as st

from src.deck_builder import build_sample_deck, to_arena_format
from src.metrics import COLOR_PAIRS, archetype_premium
from src.ui import archetype_label, attribution, dataset_picker

st.set_page_config(page_title="サンプルデッキ | 17Lands JP", layout="wide")
st.title("⑤ アーキタイプ・サンプルデッキ")
st.caption(
    "上段は game data から抽出した実際の7勝デッキ、下段はアーキタイプ別 GIH から合成した"
    "統計テンプレートです。合成テンプレートは実在のデッキではありません。"
)

data = dataset_picker()
if data is None:
    st.stop()

cards = data["cards"].set_index("name")
trophies = data["trophy_decks"]


def deck_frame(deck: dict[str, int]) -> pd.DataFrame:
    rows = []
    for name, count in deck.items():
        c = cards.loc[name] if name in cards.index else None
        rows.append({
            "name": name,
            "name_ja": (c["name_ja"] if c is not None and pd.notna(c["name_ja"]) else name),
            "count": count,
            "cmc": float(c["cmc"]) if c is not None and pd.notna(c["cmc"]) else 0,
            "type": (c["type_line_en"] if c is not None else ""),
            "is_land": bool(c is not None and "Land" in str(c["type_line_en"])),
        })
    return pd.DataFrame(rows).sort_values(["is_land", "cmc", "name"])


def show_deck(deck_df: pd.DataFrame, title: str) -> None:
    st.markdown(f"**{title}**")
    spells = deck_df[~deck_df["is_land"]]
    curve = (
        spells.assign(bucket=spells["cmc"].clip(upper=6).astype(int))
        .groupby("bucket")["count"].sum().rename("枚数").reset_index()
    )
    col_table, col_curve = st.columns([2, 1])
    with col_table:
        st.dataframe(pd.DataFrame({
            "枚数": deck_df["count"], "カード名": deck_df["name_ja"],
            "英名": deck_df["name"], "マナ": deck_df["cmc"],
            "タイプ": deck_df["type"],
        }), hide_index=True, width="stretch", height=420)
    with col_curve:
        chart = (
            alt.Chart(curve).mark_bar()
            .encode(x=alt.X("bucket:O", title="マナ総量"), y=alt.Y("枚数:Q"))
        )
        st.altair_chart(chart, width="stretch")
        creatures = int(spells[spells["type"].fillna("").str.contains("Creature")]["count"].sum())
        st.metric("クリーチャー", f"{creatures}枚")
        st.metric("呪文/土地", f"{int(spells['count'].sum())}/{int(deck_df['count'].sum() - spells['count'].sum())}")
    with st.expander("Arena インポート形式"):
        st.code(to_arena_format(deck_df.rename(columns={})[["name", "count", "cmc"]]), language="text")


st.subheader("実トロフィーデッキ（7勝）")
if trophies.empty:
    st.info("このデータセットにはトロフィーデッキがありません。")
else:
    arch_counts = trophies["archetype"].value_counts()
    arch = st.selectbox(
        "アーキタイプ", [a for a in COLOR_PAIRS if a in arch_counts.index],
        format_func=lambda a: f"{archetype_label(a)}（{arch_counts[a]}デッキ）",
    )
    sub = trophies[trophies["archetype"] == arch].copy()
    sub["label"] = [
        f"{r.wins}-{r.losses} / {r.rank} / スプラッシュ:{r.splash_colors or 'なし'} / {r.draft_id[:8]}"
        for r in sub.itertuples()
    ]
    pick = st.selectbox("デッキ", sub["label"].tolist())
    row = sub[sub["label"] == pick].iloc[0]
    show_deck(deck_frame(json.loads(row["deck_json"])), f"{archetype_label(arch)} {row['wins']}-{row['losses']}")

    st.markdown("**このアーキタイプのトロフィーデッキ頻出カード**")
    freq: dict[str, list[int]] = {}
    for deck_json in sub["deck_json"]:
        for name, count in json.loads(deck_json).items():
            slot = freq.setdefault(name, [0, 0])
            slot[0] += 1
            slot[1] += count
    freq_df = pd.DataFrame([
        {"name": n, "採用デッキ数": v[0], "採用率": v[0] / len(sub), "平均枚数": v[1] / v[0]}
        for n, v in freq.items()
    ]).sort_values("採用率", ascending=False).head(30)
    freq_df["カード名"] = freq_df["name"].map(lambda n: cards.loc[n, "name_ja"] if n in cards.index and pd.notna(cards.loc[n, "name_ja"]) else n)
    st.dataframe(freq_df[["カード名", "name", "採用デッキ数", "採用率", "平均枚数"]],
                 hide_index=True, width="stretch",
                 column_config={"採用率": st.column_config.NumberColumn(format="%.0f%%")})

st.subheader("合成テンプレート（統計から生成）")
premium = archetype_premium(data["archetype_ratings"], data["card_ratings"])
arch2 = st.selectbox("アーキタイプ（合成）", COLOR_PAIRS, format_func=archetype_label, key="synth_arch")
min_n = st.slider("#GIH 下限", 0, 1000, 200, step=50)
if st.button("テンプレートを生成"):
    deck = build_sample_deck(premium, data["cards"], arch2, min_gih_n=float(min_n))
    deck["name_ja"] = deck["name"].map(
        lambda n: cards.loc[n, "name_ja"] if n in cards.index and pd.notna(cards.loc[n, "name_ja"]) else n)
    deck["type"] = deck["name"].map(lambda n: cards.loc[n, "type_line_en"] if n in cards.index else "")
    deck["is_land"] = deck["type"].fillna("").str.contains("Land") | (deck["rarity"] == "basic")
    show_deck(deck, f"{archetype_label(arch2)} 合成テンプレート")
    st.caption("生成条件: 呪文23/土地17、クリーチャー14+、カーブ上限つき、レア+神話3枚まで。実デッキの頻出カードと見比べると、統計テンプレートの限界も見えます。")
attribution()
