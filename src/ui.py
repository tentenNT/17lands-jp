"""ページ共通の UI 部品。"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.data_loader import list_datasets, load_dataset
from src.metrics import ARCHETYPE_NAMES_JA

RARITY_JA = {"common": "コモン", "uncommon": "アンコモン", "rare": "レア", "mythic": "神話レア", "special": "特殊", "bonus": "ボーナス"}
COLOR_JA = {"W": "白", "U": "青", "B": "黒", "R": "赤", "G": "緑", "M": "マルチ", "C": "無色"}


@st.cache_data(show_spinner=False)
def _load(dataset: str) -> dict:
    return load_dataset(dataset)


def dataset_picker() -> dict | None:
    """サイドバーでデータセットを選ばせ、読み込んだ一式を返す。"""
    datasets = list_datasets()
    if not datasets:
        st.error(
            "処理済みデータがありません。まず次を実行してください:\n\n"
            "`python -m scripts.build_dataset --set TLA --format PremierDraft`"
        )
        return None
    chosen = st.sidebar.selectbox("データセット", datasets, key="dataset")
    data = _load(chosen)
    meta = data["meta"]
    st.sidebar.caption(
        f"{meta['set']} / {meta['format']}  \n"
        f"試合数 {meta['total_games']:,}・ドラフト {meta['total_drafts']:,}  \n"
        f"出典: {meta['source']}"
    )
    return data


def display_name(row: pd.Series) -> str:
    ja = row.get("name_ja")
    if pd.notna(ja) and ja:
        return str(ja)
    return str(row.get("name_en") or row.get("name") or row.name or "")


def pct(v: float, digits: int = 1) -> str:
    return "—" if v is None or pd.isna(v) else f"{v * 100:.{digits}f}%"


def archetype_label(code: str) -> str:
    name = ARCHETYPE_NAMES_JA.get(code)
    return f"{code}（{name}）" if name else code


def card_detail(row: pd.Series) -> None:
    """カード詳細（画像・日本語テキスト・主要指標）。"""
    col_img, col_text = st.columns([1, 2])
    with col_img:
        img = row.get("image_ja") or row.get("image_en")
        if pd.notna(img) and img:
            st.image(img, width="stretch")
    with col_text:
        st.subheader(display_name(row))
        en_name = row.get("name_en") or row.get("name") or row.name or ""
        st.caption(f"{en_name} / {row.get('mana_cost') or ''} / {RARITY_JA.get(str(row.get('rarity')), row.get('rarity'))}")
        text_ja = row.get("oracle_text_ja")
        st.write(text_ja if pd.notna(text_ja) and text_ja else (row.get("oracle_text_en") or ""))
        cols = st.columns(4)
        cols[0].metric("GIH WR", pct(row.get("gih_wr")), f"n={int(row['gih_n']):,}" if pd.notna(row.get("gih_n")) else None)
        cols[1].metric("OH WR", pct(row.get("oh_wr")))
        cols[2].metric("GD WR", pct(row.get("gd_wr")))
        cols[3].metric("IIH", f"{row['iih_pp']:+.1f}pp" if pd.notna(row.get("iih_pp")) else "—")


def attribution() -> None:
    st.divider()
    st.caption(
        "Data from [17Lands.com](https://www.17lands.com/public_datasets) (CC BY 4.0) / "
        "Card data & images from [Scryfall](https://scryfall.com). "
        "本サイトは 17Lands および Wizards of the Coast と提携していません。"
    )
