import pandas as pd
import pytest

from src.data_loader import normalize_17lands_csv
from src.metrics import add_shrunk_gih, archetype_premium, normalize_colors, wilson_ci


def test_wilson_ci_bounds():
    lo, hi = wilson_ci(55, 100)
    assert 0.45 < lo < 0.55 < hi < 0.65
    lo2, hi2 = wilson_ci(550, 1000)
    assert (hi2 - lo2) < (hi - lo)  # 母数が増えると区間は狭くなる


def test_shrinkage_pulls_small_samples_to_prior():
    df = pd.DataFrame({
        "name": ["A", "B", "C"],
        "gih_n": [10.0, 10000.0, 10000.0],
        "gih_wins": [9.0, 5500.0, 5000.0],
    })
    df["gih_wr"] = df["gih_wins"] / df["gih_n"]
    out = add_shrunk_gih(df, prior_n=500, min_n=100)
    a = out.set_index("name").loc["A"]
    assert a["gih_wr"] == 0.9
    assert a["gih_wr_shrunk"] < 0.6  # 母数10の90%は全体平均へ強く寄る
    assert a["tier"] == "—"  # 母数下限未満は Tier なし


def test_archetype_premium_uses_overall_as_prior():
    overall = pd.DataFrame({"name": ["X"], "gih_wr": [0.55], "gih_n": [5000.0]})
    arch = pd.DataFrame({
        "name": ["X"], "archetype": ["WU"],
        "gih_n": [100.0], "gih_wins": [65.0], "gih_wr": [0.65],
    })
    out = archetype_premium(arch, overall, prior_n=300)
    assert 0 < out.loc[0, "premium_pp"] < 10  # 生の+10ppより縮小される


def test_normalize_colors():
    assert normalize_colors("RW") == "WR"
    assert normalize_colors("") == ""


def test_csv_missing_columns_named():
    with pytest.raises(ValueError, match="GIH WR"):
        normalize_17lands_csv(pd.DataFrame({"Name": ["A"]}))


def test_csv_normalize_percent_and_pp():
    df = pd.DataFrame({
        "Name": ["A"], "Color": ["W"], "Rarity": ["Common"],
        "GIH WR": ["58.2%"], "# GIH": [1000], "OH WR": ["57.0%"], "# OH": [300],
        "ALSA": [3.5], "# Seen": [5000], "IIH": ["4.2pp"],
    })
    out = normalize_17lands_csv(df)
    assert out.loc[0, "gih_wr"] == pytest.approx(0.582)
    assert out.loc[0, "iih_pp"] == pytest.approx(4.2)
