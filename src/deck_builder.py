"""サンプルデッキ生成（⑤の合成テンプレート側）。

実トロフィーデッキ（build_dataset が game data から抽出）とは別に、
アーキタイプ別 GIH から「典型的な40枚」を合成する。
あくまで統計テンプレートであり、実在のデッキではないことを
UI 側で明示する。制約:

- 呪文23枚 / 土地17枚（基本土地のみで色配分、特殊土地は別枠で最大2）
- クリーチャー14枚以上
- マナカーブ上限: 1:2, 2:6, 3:6, 4:5, 5:3, 6+:3
- レア+神話は最大3枚、アンコモンは最大10枚（現実的なプール寄りに）
- 同名は最大2枚まで（コモンの複数枚採用を許容）
"""

from __future__ import annotations

import pandas as pd

CURVE_CAPS = {0: 2, 1: 2, 2: 6, 3: 6, 4: 5, 5: 3, 6: 3}
RARITY_CAPS = {"rare": 3, "mythic": 3, "uncommon": 10}
BASIC_LANDS = {"W": "Plains", "U": "Island", "B": "Swamp", "R": "Mountain", "G": "Forest"}


def _bucket(cmc: float) -> int:
    return int(min(6, max(0, cmc or 0)))


def build_sample_deck(
    archetype_ratings: pd.DataFrame,
    cards: pd.DataFrame,
    archetype: str,
    min_gih_n: float = 200.0,
    spells: int = 23,
) -> pd.DataFrame:
    """アーキタイプ別評価から合成サンプルデッキを作る。

    archetype_ratings は metrics.archetype_premium 済みを想定。
    戻り値は採用カード一覧（count 列つき、土地含む）。
    """
    card_idx = cards.set_index("name")
    pool = archetype_ratings[
        (archetype_ratings["archetype"] == archetype)
        & (archetype_ratings["gih_n"] >= min_gih_n)
    ].copy()
    pool = pool.join(card_idx[["cmc", "rarity", "type_line_en", "color_group", "colors", "mana_cost"]], on="name")
    # アーキタイプの色に合うカードだけ（無色と、色が部分集合のもの）
    arch = set(archetype)
    pool = pool[pool["colors"].fillna("").apply(lambda c: set(c) <= arch)]
    pool = pool[~pool["type_line_en"].fillna("").str.contains("Land")]
    pool = pool.sort_values("gih_wr_shrunk", ascending=False)

    chosen: list[dict] = []
    curve_used: dict[int, int] = {}
    rarity_used: dict[str, int] = {"rare": 0, "mythic": 0, "uncommon": 0}
    creatures = 0

    def _try_add(row: pd.Series, count: int, relax_curve: bool = False) -> bool:
        nonlocal creatures
        bucket = _bucket(row["cmc"])
        rarity = str(row["rarity"])
        if not relax_curve and curve_used.get(bucket, 0) + count > CURVE_CAPS[bucket]:
            return False
        if rarity in RARITY_CAPS and rarity_used[rarity] + count > RARITY_CAPS[rarity]:
            return False
        is_creature = "Creature" in str(row["type_line_en"])
        chosen.append({"name": row["name"], "count": count, "cmc": row["cmc"],
                       "rarity": rarity, "is_creature": is_creature,
                       "gih_wr_shrunk": row["gih_wr_shrunk"], "gih_n": row["gih_n"]})
        curve_used[bucket] = curve_used.get(bucket, 0) + count
        if rarity in rarity_used:
            rarity_used[rarity] += count
        if is_creature:
            creatures += count
        return True

    # 1周目: 高評価順に1枚ずつ。クリーチャー不足を見越して後半で調整する
    for _, row in pool.iterrows():
        if sum(c["count"] for c in chosen) >= spells:
            break
        _try_add(row, 1)
    # 2周目: 枠が余れば2枚目を許容
    if sum(c["count"] for c in chosen) < spells:
        chosen_names = {c["name"] for c in chosen}
        for _, row in pool.iterrows():
            if sum(c["count"] for c in chosen) >= spells:
                break
            if row["name"] in chosen_names and row["rarity"] == "common":
                _try_add(row, 1)
    # 3周目: カーブ上限の合計が足りないプールでは、上限を緩めて23枚に届かせる
    if sum(c["count"] for c in chosen) < spells:
        chosen_names = {c["name"] for c in chosen}
        for _, row in pool.iterrows():
            if sum(c["count"] for c in chosen) >= spells:
                break
            if row["name"] not in chosen_names:
                _try_add(row, 1, relax_curve=True)
    # クリーチャーが14未満なら、非クリーチャーの最下位をクリーチャーと交換
    if creatures < 14:
        chosen_names = {c["name"] for c in chosen}
        spare_creatures = pool[
            pool["type_line_en"].fillna("").str.contains("Creature")
            & ~pool["name"].isin(chosen_names)
        ]
        for _, row in spare_creatures.iterrows():
            if creatures >= 14:
                break
            non_creatures = [c for c in chosen if not c["is_creature"]]
            if not non_creatures:
                break
            worst = min(non_creatures, key=lambda c: c["gih_wr_shrunk"])
            chosen.remove(worst)
            curve_used[_bucket(worst["cmc"])] -= worst["count"]
            if _try_add(row, 1):
                pass
            else:  # カーブ制約で入らない場合は戻す
                chosen.append(worst)
                curve_used[_bucket(worst["cmc"])] += worst["count"]
                break

    deck = pd.DataFrame(chosen)
    # 土地: マナシンボルの比率で17枚を配分
    pips = {c: 0 for c in archetype}
    for _, r in deck.iterrows():
        cost = str(card_idx.loc[r["name"], "mana_cost"] or "")
        for c in archetype:
            pips[c] += cost.count("{" + c + "}") * int(r["count"])
    total_pips = sum(pips.values()) or 1
    lands = {c: max(1, round(17 * pips[c] / total_pips)) for c in archetype}
    while sum(lands.values()) > 17:
        lands[max(lands, key=lands.get)] -= 1
    while sum(lands.values()) < 17:
        lands[max(pips, key=pips.get)] += 1
    land_rows = [
        {"name": BASIC_LANDS[c], "count": n, "cmc": 0, "rarity": "basic",
         "is_creature": False, "gih_wr_shrunk": float("nan"), "gih_n": 0}
        for c, n in lands.items()
    ]
    return pd.concat([deck, pd.DataFrame(land_rows)], ignore_index=True)


def to_arena_format(deck: pd.DataFrame) -> str:
    lines = ["Deck"]
    for _, r in deck.sort_values(["cmc", "name"]).iterrows():
        lines.append(f"{int(r['count'])} {r['name']}")
    return "\n".join(lines)
