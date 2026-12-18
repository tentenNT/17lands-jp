import pandas as pd

from src.deck_builder import build_sample_deck, to_arena_format
from src.pool_analysis import tag_card


def _fixture():
    cards, ratings = [], []
    # WU 用に 2-5 マナのカードを十分用意する
    for i in range(30):
        cmc = 1 + (i % 5)
        is_creature = i % 3 != 2
        name = f"Card{i:02d}"
        cards.append({
            "name": name, "cmc": cmc, "rarity": "common",
            "type_line_en": "Creature — Test" if is_creature else "Instant",
            "color_group": "W" if i % 2 == 0 else "U",
            "colors": "W" if i % 2 == 0 else "U",
            "mana_cost": "{1}{W}" if i % 2 == 0 else "{1}{U}",
        })
        ratings.append({
            "name": name, "archetype": "WU", "gih_n": 1000.0,
            "gih_wins": 550.0 - i, "gih_wr": 0.55 - i / 1000,
            "gih_wr_shrunk": 0.55 - i / 1000,
        })
    return pd.DataFrame(ratings), pd.DataFrame(cards)


def test_build_sample_deck_shape():
    ratings, cards = _fixture()
    deck = build_sample_deck(ratings, cards, "WU", min_gih_n=100)
    assert int(deck["count"].sum()) == 40
    spells = deck[deck["rarity"] != "basic"]
    assert int(spells["count"].sum()) == 23
    assert int(spells.loc[spells["is_creature"], "count"].sum()) >= 14
    assert "Deck" in to_arena_format(deck)


def test_tag_card_removal():
    row = pd.Series({
        "oracle_text_en": "Destroy target creature.",
        "type_line_en": "Instant", "keywords": "", "produced_mana": "",
    })
    assert "除去" in tag_card(row)
