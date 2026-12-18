# 17Lands JP

17Lands の公開データを、日本語カード名・日本語画像で読み解く
MTG リミテッド攻略サイト（Streamlit）。

## ページ

- **① カード勝率一覧** — GIH WR ランキング（縮小評価・信頼区間つき）
- **カードギャラリー** — Tier×色タイル表示。17Lands CSV アップロード対応
- **③ アーキタイプ別 GIH 分析** — 色ペア勝率とカードのプレミアム
- **④ カードプール構成分析** — カーブ・除去枚数・サインポスト
- **⑤ サンプルデッキ** — 実7勝デッキと統計テンプレート

設計の詳細は [docs/DESIGN.md](docs/DESIGN.md)。

## 使い方

```bash
pip install -r requirements.txt

# データ作成（17Lands Public Datasets + Scryfall から集計）
python -m scripts.build_dataset --set TLA --format PremierDraft

# 起動
streamlit run app.py
```

新しいセットを追加するときは `--set` を変えて再実行するだけです
（公開データセットにそのセットが載っている必要があります）。
`--format` はセットごとに公開名が異なる場合があります。例えば
スター・トレック（TRK）は `PremierDraft` 単体が無く、
`--set TRK --format PremierDraftCombined` を使います。利用可能な
組み合わせは 17Lands の公開データセットカタログで確認してください。

## データ出典

- 集計データ: [17Lands Public Datasets](https://www.17lands.com/public_datasets)
  （CC BY 4.0）を game data から再計算
- カード情報・画像: [Scryfall](https://scryfall.com)
- 17Lands サイト上の集計データを代替表示する場合は
  [利用ガイドライン](https://www.17lands.com/usage_guidelines) に従ってください
  （出典明記・新セット12日エンバーゴ・自動取得の抑制）

本プロジェクトは 17Lands および Wizards of the Coast と提携していません。

## 技術構成

Python 3.12+ / Streamlit / pandas / requests / Parquet・JSON /
Scryfall API / Git・GitHub / VSCode
