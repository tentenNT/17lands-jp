
import json
import time
from pathlib import Path

import requests

API_URL = "https://api.scryfall.com"

BASE_DIR = Path(__file__).resolve().parent.parent

CACHE_DIR = BASE_DIR / "data" / "cache"
CACHE_FILE = CACHE_DIR / "scryfall_cards.json"

HEADERS = {
    "User-Agent": "17LandsJP/0.1",
    "Accept": "application/json",
}


def load_cache():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    if CACHE_FILE.exists():
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    return {}


def save_cache(cache):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)

def get_collector_number(card):
    number = card.get("collector_number", "")
    digits = "".join(
        char for char in number
        if char.isdigit()
    )
    return int(digits) if digits else float("inf")

def get_card_image(card_name):
    """
    Scryfallからカード画像を取得する。
    日本語版を優先し、見つからなければ英語版を取得する。
    取得結果はJSONにキャッシュする。
    """

    cache = load_cache()

    if card_name in cache:
        return cache[card_name]

    # カード名に含まれる引用符を除去
    search_name = card_name.replace('"', '')

    try:
        cards = []

        # 日本語版、英語版の順に検索
        for language in ["ja", "en"]:
            query = f'!"{search_name}" lang:{language}'

            response = requests.get(
                f"{API_URL}/cards/search",
                params={
                    "q": query,
                    "unique": "prints",
                    "order": "released",
                    "dir": "desc",
                },
                headers=HEADERS,
                timeout=15,
            )

            time.sleep(0.5)

            if response.status_code == 200:
                cards = response.json().get("data", [])

                if cards:
                    break

            elif response.status_code != 404:
                break

        if cards:
            card = min(cards, key=get_collector_number)

            # 通常カードと両面カードに対応
            image_uris = card.get("image_uris")

            if not image_uris:
                faces = card.get("card_faces", [])
                if faces:
                    image_uris = faces[0].get("image_uris")

            result = {
                "image": (
                    image_uris.get("normal")
                    if image_uris else None
                ),
                "name_ja": card.get("printed_name"),
                "rarity": card.get("rarity"),
                "status": "found",
            }

        elif response.status_code == 404 or response.status_code == 200:
            result = {
                "image": None,
                "name_ja": None,
                "status": "not_found",
                "rarity": None,
            }

        else:
            result = {
                "image": None,
                "name_ja": None,
                "status": "error",
                "rarity": None,
            }

    except requests.RequestException:
        result = {
            "image": None,
            "name_ja": None,
            "status": "error",
            "rarity": None,
        }

    if result["status"] != "error":
        cache[card_name] = result
        save_cache(cache)

    return result
