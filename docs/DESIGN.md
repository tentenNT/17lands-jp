# 17Lands JP 設計書（2026-12-18）

日本語版リミテッド攻略サイトとして、①カード勝率一覧 ③アーキタイプ別GIH分析
④カードプール構成分析 ⑤アーキタイプ・サンプルデッキ を実装するための設計と、
その MVP 実装（ブランチ `feature/limited-guide-mvp`）の記録。

## 1. データ源の決定（最重要）

17Lands のデータには2つの経路があり、利用条件がまったく違う。

| 経路 | 内容 | 利用条件 | 本プロジェクトでの扱い |
|---|---|---|---|
| Public Datasets | draft / game / replay の生データ（gzip CSV） | CC BY 4.0。出典明記で利用可 | **本命**。ETL で集計し直して使う |
| サイト上の集計（Card Data / Deck Color Data） | GIH WR 等の集計済み表 | 利用ガイドライン対象。出典明記、新セットは Arena 発売12日目まで代替表示を控える、自動スクレイピングは明示許可なく非推奨 | 自動取得は実装しない。手動 CSV アップロード（個人の速報確認用）のみ |

公開データの公開スケジュールは draft がセット開始2週間後、game が3週間後、
replay が6週間後（17Lands 利用ガイドライン記載）。つまり公開データ経路では
「発売直後の速報」は出せない代わりに、条件を守って公開サイトとして出せる。
速報が要る場面は CSV アップロード経路で個人利用として賄う、という二本立てにする。

- Public Datasets: https://www.17lands.com/public_datasets
- 利用ガイドライン: https://www.17lands.com/usage_guidelines
- 指標定義: https://www.17lands.com/metrics_definitions
- カタログ API: `https://www.17lands.com/api/public_datasets`（セット×形式→ファイルURL）

## 2. アーキテクチャ

```
17Lands Public Datasets (game data, ~50MB gz)
Scryfall API (セット en/ja + 子セット)
        │
        ▼  scripts/build_dataset.py（ETL、オフライン実行）
data/processed/<SET>_<FORMAT>/
  card_ratings.parquet        ① 全体カード評価
  archetype_ratings.parquet   ③ main_colors 別カード評価
  color_ratings.parquet       ③ アーキタイプ勝率
  cards.parquet               ④ カード情報（日本語名・画像・テキスト）
  trophy_decks.parquet        ⑤ 7勝デッキ
  meta.json                   出典・件数・定義上の注意
        │
        ▼  Streamlit（app.py + pages/01〜05）
```

- 生データ（45MB級）はリポジトリに入れない。処理済み Parquet は1セット約2MBなので、
  公開時はコミットして Streamlit Community Cloud 等にそのまま載せるのが現実的。
  将来は GitHub Actions で週次 ETL を回して Parquet を更新する形も可能。
- 技術構成は指定どおり Python / Streamlit / pandas / requests / Parquet・JSON /
  Scryfall / Git・GitHub。グラフは Streamlit 同梱の Altair を使う（追加依存なし）。

### 指標の再計算（game data から）

17Lands の定義どおり、すべて「枚数重み付け」で計算する。

- `#GP` = deck_ 枚数の合計、`GP WR` はその重み付け勝率
- `#OH` = opening_hand_、`#GD` = drawn_（tutored は含めない）
- `#GIH` = OH + GD、`GIH WR` はその重み付け勝率
- `#GNS` = deck − OH − GD − tutored（0未満は0に丸める近似。定義上の「見なかった枚数」）
- `IIH` = GIH WR − GNS WR（pp）

未計算: ALSA / ATA / #Seen / #Picked は draft data（1行=1ピック、150MB級）が必要。
フェーズ2で draft ETL を追加する。ALSA は「最後に見たピック番号」の再現が要るため、
pack_card_ 列から draft×pack ごとに最大ピック番号を取る集計になる。

### 統計処理（src/metrics.py）

生の勝率をそのまま並べると母数の小さいカードが暴れるため、次を標準装備にする。

- **縮小勝率**: `(wins + prior_wr × prior_n) / (n + prior_n)`。①では全体平均、
  ③では「そのカードの全体勝率」を事前に置く（証拠が薄いカードは全体評価に寄る）
- **Wilson 95%信頼区間**: 母数の信頼度を数字で見せる
- **Tier**: 縮小後の z スコアで A+〜F。母数下限未満は Tier を付けない
- **プレミアム**: アーキタイプ縮小GIH − 全体GIH（pp）。全体勝率が
  アーキタイプ側 CI の外にあるかを「有意の目安」として併記する

## 3. 各機能の設計

### ① カード勝率一覧（pages/01_card_ratings.py）

- 表: Tier / 日本語名 / 色 / レアリティ / マナ / GIH WR / 縮小GIH / 95%CI /
  #GIH / OH / GD / GP / IIH。並べ替え・絞り込み（色・レアリティ・名前・#GIH下限）
- 行選択でカード詳細（日本語画像・日本語テキスト・主要指標）
- 散布図 GIH×IIH（点の大きさ=#GIH）で「引くと強い」軸を可視化
- 既存の Tier×色ギャラリーは 02 ページとして残し、CSV アップロード経路を担う。
  画像なしカードで落ちるバグと CSV 列不足の案内、#GIH 下限フィルタを修正済み

### ③ アーキタイプ別 GIH 分析（pages/03_archetype_gih.py）

- アーキタイプ = game data の `main_colors`（スプラッシュは分離しない。
  分離すると母数がさらに減るため。将来 `splash_colors` 有無の内訳を追加可能）
- 色ペア勝率バー + 試合数表（勝率だけ見せない）
- アーキタイプ詳細: プレミアム上位/下位15枚（全体GIHと並記、有意目安つき）
- コモン×色ペアのプレミアム・ヒートマップ（「この色で拾い得/罠」を一覧）
- カード詳細: 全アーキタイプ横断のプレミアム表

注意点: アーキタイプ分割で #GIH は全体の1/10以下になる。だからこそ
プレミアムは全体勝率を事前にした縮小で計算し、下限スライダーを既定300に置く。

### ④ カードプール構成分析（pages/04_card_pool.py）

- 対象は「17Lands game data に現れたカード」= 実際にドラフトで流れるプール。
  Scryfall のセット検索だけだとボーナスシート（TLA なら子セット TLE）を落とすため、
  ETL は子セット（parent_set_code 一致の eternal / masterpiece 等）も取り込む。
  TRK の Stardates（SDS, masterpiece）を落とすと日本語名が欠けレアリティもずれる。
  17Lands 名と Scryfall 名の表記ゆれ（例: "All Good Things . . ."）は
  句読点まわりの空白を寄せた正規化キーで照合する（`src/card_mapper.py`）
- 色×レアリティ枚数、マナカーブ（色別）、キーワード頻度
- 役割タグ: 英語オラクルテキストへの正規表現で 除去/バウンス/打ち消し/
  ドロー/トークン/加速/保護/トリック を自動判定。自動判定は候補であり、
  `data/tags_manual.csv`（name,tag）で人間が上書きできる
- 除去リスト（GIH つき）とサインポスト・アンコモン（2色）の一覧。
  「除去の希少性」は同GIHなら除去優先というピック原則の前提条件そのものなので、
  色ごとの除去枚数を出すことに意味がある

### ⑤ アーキタイプ・サンプルデッキ（pages/05_sample_decks.py）

2種類を区別して出す。

- **実トロフィーデッキ**: game data を draft_id で束ね、7勝したデッキの
  deck_ 構成を抽出（TLA Premier で 8,763 デッキ）。カーブ・Arena 形式出力・
  アーキタイプ内の頻出カード（採用率）つき
- **合成テンプレート**: アーキタイプ別縮小GIH から、カーブ上限・レア上限・
  クリーチャー14枚以上・土地17枚（マナシンボル比率配分）の制約で40枚を生成。
  実在しない統計テンプレートであることを明示する

## 4. MVP の検証結果（TLA PremierDraft）

- ETL: 562,924 試合 / 101,496 ドラフト / 347 カード / トロフィー 8,763 デッキ
- 日本語名・日本語画像の欠落 0 件（子セット TLE 取り込み + oracle_id での日本語印刷補完）
- 全体 GIH WR（枚数重み付け）56.4% — 17Lands ユーザー平均として妥当な水準
- 色ペア勝率: WG 57.3% / WR 57.3% / WU 57.1% が上位、BR 54.0% が最下位
- コモン GIH 上位は青に集中（Lost Days 59.2% 等）。除去タグはコモン12枚・
  アンコモン含め32枚で、青は破壊系除去0枚（バウンス主体）という構成が見えた
- pytest 8件パス、Streamlit AppTest で全ページ例外なしを確認

## 5. 次のフェーズ候補

1. **draft data ETL**: ALSA / ATA / #Seen / #Picked を追加し、①にピック順の軸を足す。
   あわせて P1P1 換算のピック評価（ALSA に対する GIH の割安/割高）も出せる
2. **時系列**: 公開データはスナップショット1回分。週次で ETL を回して
   「環境の推移」（初期に過大評価されていたカード等）を出す
3. **ランク帯フィルタ**: game data の rank 列で Mythic/Diamond 帯だけの評価を分ける
   （公開データには 17Lands の top/middle/bottom 群は含まれない点に注意）
4. **スプラッシュ分析**: splash_colors を使って「3色目を足す価値」を色ペア別に見る
5. **公開運用**: 処理済み Parquet のコミット方針、GitHub Actions での定期 ETL、
   新セット追加手順（`--set` を変えるだけ）の README 化
6. **タグの人手整備**: 役割タグの誤判定を tags_manual.csv で潰し、
   「除去」の定義（ダメージ・-X/-X・格闘・追放）をセットごとにレビューする
