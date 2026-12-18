"""勝率指標の統計処理。

17Lands の定義（https://www.17lands.com/metrics_definitions）に合わせ、
GIH / OH / GD / GP は「枚数で重み付けした」勝率として扱う。
生の勝率だけでなく、母数による縮小（shrinkage）と信頼区間を併記し、
フォーマット初期やアーキタイプ分割で母数が小さいカードを
過大評価しないための道具をここに集める。
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

TIER_ORDER = [
    "A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F",
]

# z スコアの下限（既存ギャラリーの刻みを踏襲）
_TIER_CUTS = [
    (2.00, "A+"), (1.67, "A"), (1.33, "A-"), (1.00, "B+"), (0.67, "B"),
    (0.33, "B-"), (0.00, "C+"), (-0.33, "C"), (-0.67, "C-"), (-1.00, "D+"),
    (-1.33, "D"), (-1.67, "D-"),
]


def wilson_ci(wins: float, n: float, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval。n=0 では (nan, nan)。"""
    if n is None or pd.isna(n) or n <= 0:
        return (float("nan"), float("nan"))
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def add_ci(df: pd.DataFrame, wins_col: str, n_col: str, prefix: str) -> pd.DataFrame:
    cis = [wilson_ci(w, n) for w, n in zip(df[wins_col], df[n_col])]
    df[f"{prefix}_ci_low"] = [c[0] for c in cis]
    df[f"{prefix}_ci_high"] = [c[1] for c in cis]
    return df


def shrink_wr(
    wins: pd.Series, n: pd.Series, prior_wr: float, prior_n: float = 500.0
) -> pd.Series:
    """ベータ事前分布による縮小勝率。(wins + prior_wr*prior_n) / (n + prior_n)。"""
    return (wins + prior_wr * prior_n) / (n + prior_n)


def add_shrunk_gih(
    df: pd.DataFrame, prior_n: float = 500.0, min_n: float = 0.0
) -> pd.DataFrame:
    """GIH の縮小勝率・Tier・信頼区間を付ける。

    prior は全体の GIH 勝率（枚数重み付け平均）。Tier は縮小後の
    z スコアで決め、min_n 未満のカードは Tier を付けず母数不足として扱う。
    """
    df = df.copy()
    total_n = df["gih_n"].sum()
    prior_wr = float(df["gih_wins"].sum() / total_n) if total_n else 0.5
    df["gih_wr_shrunk"] = shrink_wr(df["gih_wins"], df["gih_n"], prior_wr, prior_n)
    df = add_ci(df, "gih_wins", "gih_n", "gih")
    df["tier"] = tier_from_values(df["gih_wr_shrunk"])
    df.loc[df["gih_n"] < min_n, "tier"] = "—"
    df.attrs["prior_wr"] = prior_wr
    return df


def tier_from_values(values: pd.Series) -> pd.Series:
    values = pd.to_numeric(values, errors="coerce")
    std = values.std(ddof=0)
    if pd.isna(std) or std == 0:
        return pd.Series("N/A", index=values.index)
    z = (values - values.mean()) / std

    def _tier(v: float) -> str:
        if pd.isna(v):
            return "N/A"
        for cut, label in _TIER_CUTS:
            if v >= cut:
                return label
        return "F"

    return z.apply(_tier)


def archetype_premium(
    archetype_df: pd.DataFrame, overall_df: pd.DataFrame, prior_n: float = 300.0
) -> pd.DataFrame:
    """アーキタイプ別 GIH と全体 GIH の差（プレミアム）を計算する。

    アーキタイプ側は母数が小さいため、事前分布は「そのカードの全体勝率」
    に置く。つまり証拠が薄いカードは全体評価に寄り、十分な母数が
    あるカードだけがアーキタイプ固有の評価として浮かぶ。
    """
    base = overall_df.set_index("name")
    out = archetype_df.copy()
    out["overall_gih_wr"] = out["name"].map(base["gih_wr"])
    out["overall_gih_n"] = out["name"].map(base["gih_n"])
    prior = out["overall_gih_wr"].fillna(0.5)
    out["gih_wr_shrunk"] = (out["gih_wins"] + prior * prior_n) / (out["gih_n"] + prior_n)
    out["premium_pp"] = (out["gih_wr_shrunk"] - prior) * 100
    out = add_ci(out, "gih_wins", "gih_n", "gih")
    # 全体勝率がアーキタイプ側の CI の外にあるか（ざっくりした有意性の目安）
    out["premium_significant"] = (
        (out["overall_gih_wr"] < out["gih_ci_low"])
        | (out["overall_gih_wr"] > out["gih_ci_high"])
    )
    return out


def normalize_colors(colors: str | None) -> str:
    """'RW' -> 'WR' のように WUBRG 順へ正規化する。"""
    if not colors or (isinstance(colors, float) and np.isnan(colors)):
        return ""
    order = "WUBRG"
    return "".join(c for c in order if c in str(colors).upper())


COLOR_PAIRS = [
    "WU", "WB", "WR", "WG", "UB", "UR", "UG", "BR", "BG", "RG",
]

ARCHETYPE_NAMES_JA = {
    "WU": "アゾリウス", "WB": "オルゾフ", "WR": "ボロス", "WG": "セレズニア",
    "UB": "ディミーア", "UR": "イゼット", "UG": "シミック", "BR": "ラクドス",
    "BG": "ゴルガリ", "RG": "グルール",
    "W": "白単", "U": "青単", "B": "黒単", "R": "赤単", "G": "緑単",
}
