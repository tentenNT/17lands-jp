"""カード評価と Scryfall カード情報の結合。"""

from __future__ import annotations

import pandas as pd


def merge_ratings_cards(ratings: pd.DataFrame, cards: pd.DataFrame) -> pd.DataFrame:
    """name（17Lands 名）をキーに評価へカード情報を付ける。

    結合できなかったカードは落とさず、name_ja 等が欠けたまま残す
    （欠落に気づけるようにするため）。
    """
    cols = [
        "name", "name_en", "name_ja", "mana_cost", "cmc", "colors", "color_group",
        "rarity", "type_line_en", "type_line_ja", "oracle_text_en", "oracle_text_ja",
        "keywords", "image_en", "image_ja", "art_crop", "produced_mana",
        "is_basic_land", "in_17lands_pool",
    ]
    cols = [c for c in cols if c in cards.columns]
    merged = ratings.merge(cards[cols], on="name", how="left", suffixes=("", "_card"))
    merged["name_ja"] = merged["name_ja"].fillna(merged["name_en"]).fillna(merged["name"])
    return merged
