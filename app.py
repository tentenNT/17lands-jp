"""17Lands JP — 日本語版リミテッド攻略サイト（Streamlit）。

起動: streamlit run app.py
データ作成: python -m scripts.build_dataset --set TLA --format PremierDraft
"""

import streamlit as st

from src.ui import attribution, dataset_picker

st.set_page_config(page_title="17Lands JP", layout="wide")
st.title("17Lands JP — 日本語版リミテッド攻略")
st.caption("17Lands の公開データを、日本語カード名・日本語画像で読み解くための攻略サイトです。")

data = dataset_picker()
if data is not None:
    meta = data["meta"]
    cols = st.columns(4)
    cols[0].metric("セット", meta["set"])
    cols[1].metric("フォーマット", meta["format"])
    cols[2].metric("試合数", f"{meta['total_games']:,}")
    cols[3].metric("トロフィーデッキ", f"{meta['trophy_decks']:,}")

st.markdown(
    """
### ページ案内

- **① カード勝率一覧** — GIH WR ランキング。母数で縮小した評価と信頼区間つき
- **カードギャラリー** — Tier×色のタイル表示（従来ページ）。17Lands CSV アップロード対応
- **③ アーキタイプ別 GIH 分析** — 色ペアごとの勝率と、カードの「プレミアム」（その色でどれだけ評価が上がるか）
- **④ カードプール構成分析** — 色×レアリティ、カーブ、除去の枚数、サインポスト
- **⑤ サンプルデッキ** — 実際の7勝デッキと、統計から合成したテンプレート

### データの読み方

- **GIH WR**（引いたゲームの勝率）が主指標です。ただし母数が小さいカードはブレるので、
  このサイトでは母数で縮小した「縮小GIH」と95%信頼区間を併記します
- **IIH**（引いた時と引かなかった時の勝率差）は「引くとどれだけ勝ちに寄るか」の目安です
- アーキタイプ別では母数がさらに減るため、プレミアムは全体評価へ寄せてから計算しています

### データ出典と利用条件

- 集計は [17Lands Public Datasets](https://www.17lands.com/public_datasets)（CC BY 4.0）を
  game data から再計算したものです。公開データはセット発売から数週間遅れて公開されます
- カード名・画像・テキストは [Scryfall](https://scryfall.com) から取得しています
- 17Lands のサイト上の集計（Card Data 等）を代替表示する場合は、
  [利用ガイドライン](https://www.17lands.com/usage_guidelines)（出典明記・新セット12日エンバーゴ・自動取得の抑制）に従ってください。
  このアプリは公開データセット経路を本命とし、CSV アップロードは個人の速報確認用です
"""
)
attribution()
