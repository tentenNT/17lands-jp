"""アプリ全体の設定。"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
CACHE_DIR = DATA_DIR / "cache"

# 統計の既定値（UI で変更可能）
DEFAULT_MIN_GIH_N = 500          # ① カード勝率一覧の #GIH 下限
DEFAULT_ARCHETYPE_MIN_GIH_N = 300  # ③ アーキタイプ内の #GIH 下限
DEFAULT_PRIOR_N = 500.0          # 縮小の事前母数
ARCHETYPE_PRIOR_N = 300.0        # アーキタイプ・プレミアムの事前母数

DEFAULT_SET = "TLA"
DEFAULT_FORMAT = "PremierDraft"
