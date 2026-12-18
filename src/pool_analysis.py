"""カードプール構成分析（④）。

Scryfall のカード情報から、色×レアリティの枚数、マナカーブ、
カードタイプ、キーワード、除去などの役割タグを集計する。
役割タグは英語オラクルテキストへのヒューリスティクスで付け、
data/tags_manual.csv（name,tag の2列）があればそちらを優先する。
自動タグは「候補」であり、最終確認は人間が行う前提で UI にも明記する。
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
MANUAL_TAGS = BASE_DIR / "data" / "tags_manual.csv"

EVASION_KEYWORDS = ["Flying", "Menace", "Trample", "Deathtouch", "Lifelink", "Reach", "Ward", "Haste", "Vigilance", "First strike", "Double strike", "Flash", "Prowess"]

# (タグ, 正規表現) 英語オラクルテキスト用
_TAG_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("除去", re.compile(r"(destroy|exile) target|deals? \d+ damage to (target|any target)|target creature gets? -\d+/-\d+|fights target", re.I)),
    ("バウンス", re.compile(r"return target .* to (its|their) owner'?s hand", re.I)),
    ("打ち消し", re.compile(r"counter target", re.I)),
    ("カードドロー", re.compile(r"draw (a|two|three|\d+) cards?", re.I)),
    ("トークン生成", re.compile(r"create .* token", re.I)),
    ("マナ加速", re.compile(r"add \{|search your library for .* land .* onto the battlefield", re.I)),
    ("除去耐性/保護", re.compile(r"hexproof|indestructible|protection from|ward \{", re.I)),
    ("コンバットトリック", re.compile(r"target creature gets \+\d+/\+\d+", re.I)),
]


def tag_card(row: pd.Series) -> list[str]:
    text = str(row.get("oracle_text_en") or "")
    type_line = str(row.get("type_line_en") or "")
    tags = [tag for tag, pat in _TAG_PATTERNS if pat.search(text)]
    if "Instant" in type_line and "コンバットトリック" in tags:
        pass  # インスタントの +X/+X はそのままトリック
    keywords = row.get("keywords") or []
    if isinstance(keywords, str):
        keywords = [k.strip() for k in keywords.split(",") if k.strip()]
    for kw in keywords:
        if kw in EVASION_KEYWORDS:
            tags.append(f"KW:{kw}")
    if "Land" in type_line and row.get("produced_mana"):
        tags.append("マナソース")
    return tags


def add_tags(cards: pd.DataFrame) -> pd.DataFrame:
    out = cards.copy()
    out["tags"] = [tag_card(r) for _, r in out.iterrows()]
    if MANUAL_TAGS.exists():
        manual = pd.read_csv(MANUAL_TAGS)
        manual_map: dict[str, list[str]] = {}
        for _, r in manual.iterrows():
            manual_map.setdefault(str(r["name"]), []).append(str(r["tag"]))
        out["tags"] = [
            manual_map.get(name, tags) for name, tags in zip(out["name"], out["tags"])
        ]
    return out


def tag_counts(cards: pd.DataFrame, rarity_in: list[str] | None = None) -> pd.DataFrame:
    """色×タグの枚数表。マルチカラーは各色に数えず 'M' として分ける。"""
    df = cards.copy()
    if rarity_in:
        df = df[df["rarity"].isin(rarity_in)]
    rows = []
    for _, r in df.iterrows():
        color = r["color_group"]  # W/U/B/R/G/M/C
        for tag in r["tags"]:
            if tag.startswith("KW:"):
                continue
            rows.append({"color": color, "tag": tag, "name": r["name"]})
    if not rows:
        return pd.DataFrame(columns=["color", "tag", "count"])
    return (
        pd.DataFrame(rows).groupby(["color", "tag"]).size()
        .rename("count").reset_index()
    )


def curve_table(cards: pd.DataFrame) -> pd.DataFrame:
    """色×マナ総量の枚数（土地を除く、6+ はまとめる）。"""
    df = cards[~cards["type_line_en"].fillna("").str.contains("Land")].copy()
    df["cmc_bucket"] = df["cmc"].fillna(0).clip(upper=6).astype(int)
    return (
        df.groupby(["color_group", "cmc_bucket"]).size()
        .rename("count").reset_index()
    )


def signpost_uncommons(cards: pd.DataFrame) -> pd.DataFrame:
    """2色アンコモンのサインポスト候補（色ペアごとに1枚が典型）。"""
    df = cards[
        (cards["rarity"] == "uncommon")
        & (cards["colors"].fillna("").str.len() == 2)
    ].copy()
    return df.sort_values(["colors", "name"])
