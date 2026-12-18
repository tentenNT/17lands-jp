"""17Lands 公開データセット + Scryfall から処理済みデータを作る ETL。

使い方:
    python -m scripts.build_dataset --set TLA --format PremierDraft

入力:
- 17Lands Public Datasets（CC BY 4.0）game data
  https://www.17lands.com/api/public_datasets で URL を解決する
- Scryfall API（セットの en / ja カード）

出力: data/processed/<SET>_<FORMAT>/
- card_ratings.parquet       ① 全体カード評価
- archetype_ratings.parquet  ③ アーキタイプ（main_colors）別カード評価
- color_ratings.parquet      ③ アーキタイプ別勝率
- cards.parquet              ④ Scryfall カード情報（日本語名・画像つき）
- trophy_decks.parquet       ⑤ 7勝デッキ（実デッキ）
- meta.json                  出典・件数・定義上の注意

指標は 17Lands の定義に合わせ枚数重み付けで計算する:
#GIH = opening_hand + drawn の枚数合計、GIH WR はその重み付け勝率。
tutored は GD/GIH に含めず、GNS（見なかった枚数）の控除にだけ使う。
ALSA/ATA は draft data が必要なため MVP では未計算（フェーズ2）。
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from src.card_mapper import build_pool_name_index, match_pool_name

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
HEADERS = {"User-Agent": "17LandsJP/0.1 (limited guide; contact via GitHub tentenNT)", "Accept": "application/json"}
CATALOG_URL = "https://www.17lands.com/api/public_datasets"
BASIC_LANDS = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"}


def resolve_game_url(set_code: str, event_type: str) -> tuple[str, str]:
    r = requests.get(CATALOG_URL, headers=HEADERS, timeout=30)
    r.raise_for_status()
    for entry in r.json():
        if entry["expansion"] == set_code and entry["event_type"] == event_type:
            return entry["urls"]["game"], entry.get("last_updated", "")
    raise SystemExit(f"公開データセットに {set_code} {event_type} がありません")


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        print(f"cache: {dest.name}")
        return dest
    print(f"download: {url}")
    with requests.get(url, headers=HEADERS, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    return dest


# ---------------------------------------------------------------- game data

def aggregate_game_data(path: Path):
    """game data をチャンク集計し、全体/アーキタイプ別統計とトロフィーデッキを返す。"""
    card_names: list[str] | None = None
    # key: archetype ("" = 全体) -> dict of arrays
    stats: dict[str, dict[str, np.ndarray]] = {}
    color_games: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # games, wins
    drafts: dict[str, dict] = {}
    total_games = 0

    def _blank(n: int) -> dict[str, np.ndarray]:
        return {k: np.zeros(n, dtype=np.float64) for k in
                ["gp_n", "gp_w", "oh_n", "oh_w", "gd_n", "gd_w", "gns_n", "gns_w"]}

    reader = pd.read_csv(path, chunksize=30_000, low_memory=False)
    for chunk in reader:
        if card_names is None:
            card_names = [c[5:] for c in chunk.columns if c.startswith("deck_")]
            stats[""] = _blank(len(card_names))
        won = chunk["won"].astype(str).isin(["True", "true", "1"]).to_numpy(dtype=np.float64)
        total_games += len(chunk)

        deck = chunk[[f"deck_{c}" for c in card_names]].to_numpy(dtype=np.float64)
        oh = chunk[[f"opening_hand_{c}" for c in card_names]].to_numpy(dtype=np.float64)
        drawn = chunk[[f"drawn_{c}" for c in card_names]].to_numpy(dtype=np.float64)
        tutored = chunk[[f"tutored_{c}" for c in card_names]].to_numpy(dtype=np.float64)
        gns = np.clip(deck - oh - drawn - tutored, 0, None)

        def _accumulate(key: str, mask: np.ndarray) -> None:
            s = stats.setdefault(key, _blank(len(card_names)))
            w = won[mask]
            s["gp_n"] += deck[mask].sum(axis=0); s["gp_w"] += (deck[mask] * w[:, None]).sum(axis=0)
            s["oh_n"] += oh[mask].sum(axis=0);   s["oh_w"] += (oh[mask] * w[:, None]).sum(axis=0)
            s["gd_n"] += drawn[mask].sum(axis=0); s["gd_w"] += (drawn[mask] * w[:, None]).sum(axis=0)
            s["gns_n"] += gns[mask].sum(axis=0); s["gns_w"] += (gns[mask] * w[:, None]).sum(axis=0)

        _accumulate("", np.ones(len(chunk), dtype=bool))

        arch = chunk["main_colors"].fillna("").astype(str).to_numpy()
        for a in np.unique(arch):
            mask = arch == a
            _accumulate(a, mask)
            color_games[a][0] += int(mask.sum())
            color_games[a][1] += int(won[mask].sum())

        # トロフィーデッキ用: draft_id ごとに勝敗とデッキ構成（初回）を保持
        for i, draft_id in enumerate(chunk["draft_id"].astype(str)):
            d = drafts.get(draft_id)
            if d is None:
                deck_counts = {
                    card_names[j]: int(deck[i, j])
                    for j in np.nonzero(deck[i])[0]
                }
                d = {"wins": 0, "losses": 0, "main_colors": str(chunk["main_colors"].iloc[i]),
                     "splash_colors": str(chunk["splash_colors"].iloc[i]),
                     "rank": str(chunk["rank"].iloc[i]), "deck": deck_counts}
                drafts[draft_id] = d
            if won[i]:
                d["wins"] += 1
            else:
                d["losses"] += 1
        print(f"\r games={total_games:,} drafts={len(drafts):,}", end="", flush=True)
    print()
    return card_names, stats, color_games, drafts, total_games


def _ratings_frame(card_names, s) -> pd.DataFrame:
    def wr(w, n):
        return np.divide(w, n, out=np.full_like(w, np.nan, dtype=float), where=n > 0)
    gih_n = s["oh_n"] + s["gd_n"]
    gih_w = s["oh_w"] + s["gd_w"]
    df = pd.DataFrame({
        "name": card_names,
        "gp_n": s["gp_n"], "gp_wins": s["gp_w"], "gp_wr": wr(s["gp_w"], s["gp_n"]),
        "oh_n": s["oh_n"], "oh_wins": s["oh_w"], "oh_wr": wr(s["oh_w"], s["oh_n"]),
        "gd_n": s["gd_n"], "gd_wins": s["gd_w"], "gd_wr": wr(s["gd_w"], s["gd_n"]),
        "gih_n": gih_n, "gih_wins": gih_w, "gih_wr": wr(gih_w, gih_n),
        "gns_n": s["gns_n"], "gns_wins": s["gns_w"], "gns_wr": wr(s["gns_w"], s["gns_n"]),
    })
    df["iih_pp"] = (df["gih_wr"] - df["gns_wr"]) * 100
    return df


# ------------------------------------------------------------------ scryfall

def fetch_scryfall_set(set_code: str, lang: str) -> list[dict]:
    cards, url = [], "https://api.scryfall.com/cards/search"
    params = {"q": f"set:{set_code.lower()} lang:{lang} game:paper", "unique": "cards"}
    while url:
        r = requests.get(url, params=params, headers=HEADERS, timeout=30)
        r.raise_for_status()
        payload = r.json()
        cards.extend(payload.get("data", []))
        url, params = payload.get("next_page"), None
        time.sleep(0.15)
    return cards


def _image(card: dict, size: str = "normal") -> str | None:
    uris = card.get("image_uris")
    if not uris and card.get("card_faces"):
        uris = card["card_faces"][0].get("image_uris") or {}
    return (uris or {}).get(size)


def _face(card: dict, key: str):
    if card.get(key):
        return card[key]
    faces = card.get("card_faces") or []
    return faces[0].get(key) if faces else None


# ドラフトプールに混ざる子セットの set_type。
# eternal: TLA の TLE 等のボーナスシート / masterpiece: TRK の SDS（Stardates）等
RELATED_SET_TYPES = ("eternal", "expansion", "draft_innovation", "masterpiece")


def filter_related_set_codes(sets: list[dict], set_code: str) -> list[str]:
    """Scryfall セット一覧から、対象セットの子セットコードを抜き出す。"""
    return [
        s["code"] for s in sets
        if s.get("parent_set_code") == set_code.lower()
        and s.get("set_type") in RELATED_SET_TYPES
    ]


def related_set_codes(set_code: str) -> list[str]:
    """ボーナスシート等の子セット（parent_set_code が一致する eternal / masterpiece 等）を返す。"""
    r = requests.get("https://api.scryfall.com/sets", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return filter_related_set_codes(r.json().get("data", []), set_code)


def fetch_ja_by_oracle(oracle_id: str) -> dict:
    """日本語印刷を oracle_id で探す（他セットの再録で日本語版がある場合用）。"""
    r = requests.get(
        "https://api.scryfall.com/cards/search",
        params={"q": f"oracle_id:{oracle_id} lang:ja", "unique": "prints",
                "order": "released", "dir": "desc"},
        headers=HEADERS, timeout=30,
    )
    time.sleep(0.15)
    if not r.ok:
        return {}
    for c in r.json().get("data", []):
        if c.get("printed_name") or _face(c, "printed_name"):
            return c
    return {}


def build_cards(set_code: str, pool_names: list[str]) -> pd.DataFrame:
    codes = [set_code.lower()] + related_set_codes(set_code)
    print(f"scryfall sets: {codes}")
    en, ja = [], []
    for code in codes:
        en.extend(fetch_scryfall_set(code, "en"))
        ja.extend(fetch_scryfall_set(code, "ja"))
    # 同じカードが複数セットにある場合は本体セットの印刷を優先
    en.sort(key=lambda c: 0 if c["set"] == set_code.lower() else 1)
    seen_oracle: set[str] = set()
    en_unique = []
    for c in en:
        oid = c.get("oracle_id")
        if oid in seen_oracle:
            continue
        seen_oracle.add(oid)
        en_unique.append(c)
    en = en_unique
    ja_by_oracle = {c["oracle_id"]: c for c in ja if c.get("oracle_id")}
    pool = set(pool_names)
    pool_exact, pool_norm = build_pool_name_index(pool_names)
    used_pool: set[str] = set()

    rows = []
    for c in en:
        front = c["name"].split(" // ")[0]
        # 完全一致を優先し、表記ゆれ（句読点まわりの空白等）は正規化キーで寄せる
        matched = match_pool_name([c["name"], front], pool_exact, pool_norm)
        in_pool = matched is not None and matched not in used_pool
        name17 = matched if in_pool else front
        if in_pool:
            used_pool.add(matched)
        j = ja_by_oracle.get(c.get("oracle_id"), {})
        colors = "".join(c.get("colors") or (_face(c, "colors") or []))
        rows.append({
            "name": name17,
            "name_en": c["name"],
            "name_ja": _face(j, "printed_name") or j.get("printed_name"),
            "oracle_id": c.get("oracle_id"),
            "mana_cost": _face(c, "mana_cost"),
            "cmc": c.get("cmc"),
            "colors": colors,
            "color_identity": "".join(c.get("color_identity") or []),
            "color_group": colors if len(colors) == 1 else ("M" if colors else "C"),
            "rarity": c.get("rarity"),
            "type_line_en": c.get("type_line"),
            "type_line_ja": _face(j, "printed_type_line") or j.get("printed_type_line"),
            "oracle_text_en": _face(c, "oracle_text"),
            "oracle_text_ja": _face(j, "printed_text") or j.get("printed_text"),
            "keywords": ", ".join(c.get("keywords") or []),
            "image_en": _image(c), "image_ja": _image(j) if j else None,
            "art_crop": _image(c, "art_crop"),
            "produced_mana": "".join(c.get("produced_mana") or []),
            "booster": bool(c.get("booster")),
            "collector_number": c.get("collector_number"),
            "is_basic_land": front in BASIC_LANDS,
            "in_17lands_pool": in_pool,
        })
    df = pd.DataFrame(rows)
    # 日本語印刷がセット内に無いカードは oracle_id で他セットの日本語版を探す
    for i, r in df.iterrows():
        if pd.isna(r["name_ja"]) and r["oracle_id"]:
            j = fetch_ja_by_oracle(r["oracle_id"])
            if j:
                df.at[i, "name_ja"] = _face(j, "printed_name") or j.get("printed_name")
                df.at[i, "type_line_ja"] = _face(j, "printed_type_line") or j.get("printed_type_line")
                df.at[i, "oracle_text_ja"] = _face(j, "printed_text") or j.get("printed_text")
                df.at[i, "image_ja"] = _image(j)
    # 17Lands 側にあるが Scryfall セット検索で拾えなかったカード（ボーナスシート等）を補う
    missing = pool - set(df["name"])
    for name in sorted(missing):
        r = requests.get("https://api.scryfall.com/cards/named",
                         params={"exact": name}, headers=HEADERS, timeout=30)
        time.sleep(0.15)
        if not r.ok:
            print(f"  scryfall miss: {name}")
            continue
        c = r.json()
        colors = "".join(c.get("colors") or (_face(c, "colors") or []))
        df.loc[len(df)] = {
            "name": name, "name_en": c["name"], "name_ja": None,
            "oracle_id": c.get("oracle_id"), "mana_cost": _face(c, "mana_cost"),
            "cmc": c.get("cmc"), "colors": colors,
            "color_identity": "".join(c.get("color_identity") or []),
            "color_group": colors if len(colors) == 1 else ("M" if colors else "C"),
            "rarity": c.get("rarity"), "type_line_en": c.get("type_line"),
            "type_line_ja": None, "oracle_text_en": _face(c, "oracle_text"),
            "oracle_text_ja": None, "keywords": ", ".join(c.get("keywords") or []),
            "image_en": _image(c), "image_ja": None, "art_crop": _image(c, "art_crop"),
            "produced_mana": "".join(c.get("produced_mana") or []),
            "booster": bool(c.get("booster")), "collector_number": c.get("collector_number"),
            "is_basic_land": name in BASIC_LANDS, "in_17lands_pool": True,
        }
    return df


# ---------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, help="セットコード（例 TLA）")
    ap.add_argument("--format", default="PremierDraft")
    ap.add_argument("--trophy-wins", type=int, default=7)
    args = ap.parse_args()
    set_code, event_type = args.set.upper(), args.format

    url, last_updated = resolve_game_url(set_code, event_type)
    raw = download(url, RAW_DIR / f"game_data_public.{set_code}.{event_type}.csv.gz")
    card_names, stats, color_games, drafts, total_games = aggregate_game_data(raw)

    from src.metrics import normalize_colors
    overall = _ratings_frame(card_names, stats[""])
    arch_frames = []
    for arch, s in stats.items():
        if arch == "":
            continue
        f = _ratings_frame(card_names, s)
        f["archetype"] = normalize_colors(arch)
        f["archetype_raw"] = arch
        arch_frames.append(f)
    archetype_ratings = pd.concat(arch_frames, ignore_index=True)

    color_ratings = pd.DataFrame([
        {"archetype": normalize_colors(a), "archetype_raw": a, "games": g, "wins": w,
         "wr": w / g if g else np.nan}
        for a, (g, w) in color_games.items()
    ]).sort_values("games", ascending=False)

    cards = build_cards(set_code, card_names)

    trophies = []
    for draft_id, d in drafts.items():
        if d["wins"] >= args.trophy_wins:
            trophies.append({
                "draft_id": draft_id, "archetype": normalize_colors(d["main_colors"]),
                "splash_colors": d["splash_colors"], "rank": d["rank"],
                "wins": d["wins"], "losses": d["losses"],
                "deck_json": json.dumps(d["deck"], ensure_ascii=False),
                "deck_size": sum(d["deck"].values()),
            })
    trophy_df = pd.DataFrame(trophies)
    print(f"trophy decks: {len(trophy_df)}")

    out = PROCESSED_DIR / f"{set_code}_{event_type}"
    out.mkdir(parents=True, exist_ok=True)
    overall.to_parquet(out / "card_ratings.parquet", index=False)
    archetype_ratings.to_parquet(out / "archetype_ratings.parquet", index=False)
    color_ratings.to_parquet(out / "color_ratings.parquet", index=False)
    cards.to_parquet(out / "cards.parquet", index=False)
    trophy_df.to_parquet(out / "trophy_decks.parquet", index=False)
    meta = {
        "set": set_code, "format": event_type,
        "source": "17Lands Public Datasets (CC BY 4.0)",
        "source_url": url, "catalog_last_updated": last_updated,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "total_games": total_games, "total_drafts": len(drafts),
        "cards": len(card_names), "trophy_decks": len(trophy_df),
        "notes": [
            "GIH/OH/GD/GP は 17Lands 定義どおり枚数重み付けで game data から再計算",
            "GNS は deck - opening_hand - drawn - tutored（0未満は0）で近似",
            "ALSA/ATA は draft data が必要なため未計算（フェーズ2）",
            "アーキタイプは main_colors で定義し、スプラッシュは分離していない",
        ],
        "attribution": "Data from 17Lands.com (CC BY 4.0). Card data and images from Scryfall.",
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"done -> {out}")


if __name__ == "__main__":
    main()
