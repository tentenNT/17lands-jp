"""カード名照合（正規化・プール照合）と子セット抽出のテスト。"""

from scripts.build_dataset import filter_related_set_codes
from src.card_mapper import build_pool_name_index, match_pool_name, normalize_card_name


def test_normalize_absorbs_punctuation_spacing():
    # 17Lands "All Good Things . . ." と Scryfall "All Good Things..."
    assert normalize_card_name("All Good Things . . .") == normalize_card_name("All Good Things...")
    assert normalize_card_name("All Good Things…") == normalize_card_name("All Good Things...")


def test_normalize_keeps_words_distinct():
    assert normalize_card_name("Firebending Lesson") != normalize_card_name("Fire Bending Lesson")
    assert normalize_card_name("It'll Quench Ya!") == normalize_card_name("It’ll Quench Ya!")


def test_match_prefers_exact_then_normalized():
    exact, norm = build_pool_name_index(["All Good Things . . .", "Lost Days"])
    assert match_pool_name(["Lost Days"], exact, norm) == "Lost Days"
    assert match_pool_name(["All Good Things..."], exact, norm) == "All Good Things . . ."
    assert match_pool_name(["Not In Pool"], exact, norm) is None


def test_match_uses_front_name_for_double_faced():
    exact, norm = build_pool_name_index(["Front Face"])
    assert match_pool_name(["Front Face // Back Face", "Front Face"], exact, norm) == "Front Face"


def test_ambiguous_normalized_key_is_not_used():
    exact, norm = build_pool_name_index(["A . B", "A. B"])
    assert match_pool_name(["a.b"], exact, norm) is None
    # 完全一致は曖昧さの影響を受けない
    assert match_pool_name(["A . B"], exact, norm) == "A . B"


def test_filter_related_set_codes_includes_masterpiece_child():
    sets = [
        {"code": "trk", "parent_set_code": None, "set_type": "expansion"},
        {"code": "sds", "parent_set_code": "trk", "set_type": "masterpiece"},
        {"code": "trc", "parent_set_code": "trk", "set_type": "commander"},
        {"code": "atrk", "parent_set_code": "trk", "set_type": "memorabilia"},
        {"code": "tle", "parent_set_code": "tla", "set_type": "eternal"},
    ]
    assert filter_related_set_codes(sets, "TRK") == ["sds"]
    assert filter_related_set_codes(sets, "TLA") == ["tle"]
