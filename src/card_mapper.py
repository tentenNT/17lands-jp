"""カード評価と Scryfall カード情報の結合。"""

from __future__ import annotations

import re
import unicodedata

import pandas as pd


def normalize_card_name(name: str) -> str:
    """17Lands 名と Scryfall 名の表記ゆれを吸収する照合キー。

    例: "All Good Things . . ."（17Lands）と "All Good Things..."（Scryfall）を
    同じキーにする。句読点まわりの空白と三点リーダ表記だけを寄せ、
    単語そのものは変えない（"Firebending" と "Fire Bending" は別物のまま）。
    """
    s = unicodedata.normalize("NFKC", name)
    s = s.replace("’", "'").replace("‘", "'").replace("…", "...")
    s = re.sub(r"\s*([.!?])\s*", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.casefold()


def build_pool_name_index(pool_names) -> tuple[set[str], dict[str, str | None]]:
    """17Lands プール名の完全一致セットと正規化キー索引を作る。

    正規化キーが複数のプール名に当たる場合は曖昧として None にし、
    誤ったカードへ寄せない。
    """
    exact = set(pool_names)
    norm: dict[str, str | None] = {}
    for name in exact:
        key = normalize_card_name(name)
        norm[key] = name if key not in norm else None
    return exact, norm


def match_pool_name(candidates, exact: set[str], norm_index: dict[str, str | None]) -> str | None:
    """Scryfall 名候補（正式名・表面名）を 17Lands プール名へ照合する。

    完全一致を優先し、無ければ正規化キーで寄せる。どちらも無ければ None。
    """
    for cand in candidates:
        if cand in exact:
            return cand
    for cand in candidates:
        hit = norm_index.get(normalize_card_name(cand))
        if hit:
            return hit
    return None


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
