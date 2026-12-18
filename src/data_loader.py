"""データの読み込みと正規化。

2つの入力経路を同じ内部スキーマに揃える。

1. 公開データセット経路（本命）:
   scripts/build_dataset.py が 17Lands Public Datasets（CC BY 4.0）と
   Scryfall から作った Parquet を data/processed/<SET>_<FORMAT>/ に置く。
2. CSV アップロード経路（速報・個人利用）:
   17Lands の Card Data 画面から手動で落とした CSV を正規化する。
   公開データセットが出る前の新セット確認用。公開サイトで使う場合は
   17Lands の利用ガイドライン（出典明記・新セット12日エンバーゴ）を守る。
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"

# 内部スキーマ: 枚数重み付けの wins / n を正とし、勝率は導出する
RATING_COLUMNS = [
    "name", "gp_n", "gp_wins", "gp_wr",
    "oh_n", "oh_wins", "oh_wr",
    "gd_n", "gd_wins", "gd_wr",
    "gih_n", "gih_wins", "gih_wr",
    "gns_n", "gns_wins", "gns_wr",
    "iih_pp",
]


def list_datasets() -> list[str]:
    if not PROCESSED_DIR.exists():
        return []
    return sorted(
        p.name for p in PROCESSED_DIR.iterdir()
        if (p / "meta.json").exists()
    )


def load_dataset(dataset: str) -> dict:
    """処理済みデータセット一式を読み込む。"""
    root = PROCESSED_DIR / dataset
    out: dict = {"meta": json.loads((root / "meta.json").read_text(encoding="utf-8"))}
    for key in ["card_ratings", "archetype_ratings", "color_ratings", "cards", "trophy_decks"]:
        path = root / f"{key}.parquet"
        out[key] = pd.read_parquet(path) if path.exists() else pd.DataFrame()
    return out


def _pct(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype(str).str.replace("%", "", regex=False)
        .str.replace("pp", "", regex=False).str.strip(),
        errors="coerce",
    )


def normalize_17lands_csv(df: pd.DataFrame) -> pd.DataFrame:
    """17Lands Card Data の CSV を内部スキーマへ変換する。

    列が足りない場合は、不足列を名指しした ValueError を出す
    （旧実装の KeyError で落ちる問題への対処）。
    """
    required = ["Name", "GIH WR", "# GIH", "OH WR", "# OH", "ALSA", "# Seen", "IIH"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            "CSV に必要な列がありません: " + ", ".join(missing)
            + "。17Lands の Card Data 画面で表示列を増やしてからエクスポートしてください。"
        )

    out = pd.DataFrame()
    out["name"] = df["Name"].astype(str)
    out["color"] = df["Color"].astype(str) if "Color" in df.columns else ""
    out["rarity"] = (
        df["Rarity"].astype(str).str.lower() if "Rarity" in df.columns else ""
    )

    def _pair(wr_col: str, n_col: str, prefix: str) -> None:
        wr = _pct(df[wr_col]) / 100 if wr_col in df.columns else pd.Series(dtype=float)
        n = pd.to_numeric(df[n_col], errors="coerce") if n_col in df.columns else pd.Series(dtype=float)
        out[f"{prefix}_wr"] = wr
        out[f"{prefix}_n"] = n
        out[f"{prefix}_wins"] = wr * n

    _pair("GP WR", "# GP", "gp")
    _pair("OH WR", "# OH", "oh")
    _pair("GD WR", "# GD", "gd")
    _pair("GIH WR", "# GIH", "gih")
    _pair("GNS WR", "# GNS", "gns")
    out["iih_pp"] = _pct(df["IIH"])
    out["alsa"] = pd.to_numeric(df["ALSA"], errors="coerce")
    out["seen_n"] = pd.to_numeric(df["# Seen"], errors="coerce")
    if "ATA" in df.columns:
        out["ata"] = pd.to_numeric(df["ATA"], errors="coerce")
    return out
