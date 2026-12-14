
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


def get_card_image(card_name):
    """
    Scryfallから日本語版カード画像を取得する。
    取得結果はJSONにキャッシュする。
    """

    cache = load_cache()

    if card_name in cache:
        return cache[card_name]

    search_name = card_name.replace('"', '')
    query = f'{search_name} lang:ja'

    try:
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

        time.sleep(0.1)

        if response.status_code == 200:
            cards = response.json().get("data", [])

            if cards:
                card = cards[0]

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
                    "status": "found",
                }
            else:
                result = {
                    "image": None,
                    "name_ja": None,
                    "status": "not_found",
                }

        elif response.status_code == 404:
            result = {
                "image": None,
                "name_ja": None,
                "status": "not_found",
            }

        else:
            result = {
                "image": None,
                "name_ja": None,
                "status": "error",
            }

    except requests.RequestException:
        result = {
            "image": None,
            "name_ja": None,
            "status": "error",
        }

    if result["status"] != "error":
        cache[card_name] = result
        save_cache(cache)

    return result
