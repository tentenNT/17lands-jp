import streamlit as st
import pandas as pd
import html

from src.scryfall_client import get_card_image

st.set_page_config(layout="wide")

CUSTOM_CSS = """
<style>
.card-item {
    position: relative;
    display: block;
    margin-bottom: 8px;

    /* このカード内でアンカー名を独立させる */
    anchor-scope: --card-anchor;
    z-index: 1;
}

.card-name {
    position: relative;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11px;
    gap: 6px;
    min-height: 42px;
    padding: 6px 9px;
    border: 1.5px solid;
    border-radius: 9px;
    overflow: hidden;

    background-size: cover;
    background-position: center 30%;
    color: white;
    text-shadow: 0 1px 3px black;
    /* ポップアップの位置基準として登録 */
    anchor-name: --card-anchor;
}

.card-name::before {
    content: "";
    position: absolute;
    inset: 0;
    background: rgba(0, 0, 0, 0.55);
}

.card-name-text,
.card-name-gih,
.card-name-sort {
    position: relative;
    z-index: 1;
}

.card-name-text {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
}

.card-name-stats {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    flex-shrink: 0;
    gap: 1px;
}

.card-name-gih {
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
    line-height: 1.2;
}

.card-name-sort {
    font-size: 10px;
    font-weight: 600;
    line-height: 1.1;
    color: rgba(255, 255, 255, 1);
    font-variant-numeric: tabular-nums;
}

.card-item:hover {
    z-index: 1000;
}

/* カード画像と統計情報をまとめる領域 */
.card-preview {
    position: fixed;
    position-anchor: --card-anchor;
    width: 250px;
    max-height: calc(100vh - 24px);
    box-sizing: border-box;
    padding: 8px;
    overflow-y: auto;

    background: #202020;
    border-radius: 10px;

    visibility: hidden;
    opacity: 0;
    transition: opacity 0.15s ease;
    pointer-events: none;
}

.card-item:hover .card-preview {
    visibility: visible;
    opacity: 1;
}

/* カード画像 */
.card-preview img {
    display: block;
    width: 100%;
    max-height: calc(100vh - 100px);
    object-fit: contain;
    border-radius: 6px;
}

/* 統計情報の領域 */
.card-stats {
    padding: 5px 0 0 0;
    color: #eeeeee;
    font-size: 11px;
}

/* 4列のグリッド */
.stats-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0px;
}

/* 各指標 */
.stat-cell {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    min-width: 0;
    gap: 0px;
    line-height: 1.15;
}

/* 指標名 */
.stat-label {
    font-size: 9px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    line-height: 1;
}

/* 指標の数値 */
.stat-value {
    font-size: 11px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    line-height: 1.2;
}

/* 母数 */
.stat-sample {
    font-size: 9px;
    color: #999999;
    white-space: nowrap;
    min-height: 0;
    line-height: 1;
}

/* 右側に表示するカード */
.preview-right .card-preview {
    position-area: right;
    align-self: anchor-center;
    margin-left: 8px;
    position-try-fallbacks: --above-right, --below-right;
}

/* 左側に表示するカード */
.preview-left .card-preview {
    position-area: left;
    align-self: anchor-center;
    margin-right: 8px;
    position-try-fallbacks: --above-left, --below-left;
}

/* 右側表示：上方向への代替配置 */
@position-try --above-right {
    position-area: top right;
    align-self: end;
}

/* 右側表示：下方向への代替配置 */
@position-try --below-right {
    position-area: bottom right;
    align-self: start;
}

/* 左側表示：上方向への代替配置 */
@position-try --above-left {
    position-area: top left;
    align-self: end;
}

/* 左側表示：下方向への代替配置 */
@position-try --below-left {
    position-area: bottom left;
    align-self: start;
}
</style>
"""


COLOR_COLUMNS = {
    "白": "W",
    "青": "U",
    "黒": "B",
    "赤": "R",
    "緑": "G",
}

BORDER_COLORS = {
    "白": "#D6D2B4",
    "青": "#5599D0",
    "黒": "#888888",
    "赤": "#D66B60",
    "緑": "#65A477",
    "マルチ": "#C9A34E",
    "無色": "#999999",
}

COLOR_GROUPS = [
    "白",
    "青",
    "黒",
    "赤",
    "緑",
    "マルチ",
    "無色",
]


# 母数を3桁区切りで表示する
def format_count(value):
    if pd.isna(value):
        return "N/A"
    try:
        return f"{int(float(value)):,}"
    except (ValueError, TypeError):
        return str(value)


def build_stats_html(row):
    """カードの統計情報をHTMLに変換する。"""

    # 統計情報
    stats = [
        ("GIH WR", row["GIH WR"], f'n={format_count(row["# GIH"])}'),
        ("OH WR", row["OH WR"], f'n={format_count(row["# OH"])}'),
        ("ALSA", row["ALSA"], f'n={format_count(row["# Seen"])}'),
        ("IIH", row["IIH"], ""),
    ]

    stats_html = ""

    for label, value, sample in stats:
        safe_label = html.escape(str(label))
        safe_value = html.escape(str(value))
        safe_sample = html.escape(str(sample))

        stats_html += (
            '<div class="stat-cell">'
            f'<span class="stat-label">{safe_label}</span>'
            f'<span class="stat-value">{safe_value}</span>'
            f'<span class="stat-sample">{safe_sample}</span>'
            '</div>'
        )

    return stats_html


def group_cards_by_color(cards):
    """カードを色ごとに分類する。"""

    grouped_cards = {
        color: [] for color in COLOR_GROUPS
    }

    for _, row in cards.iterrows():
        color = str(row["Color"]).strip()

        if color in COLOR_COLUMNS.values():
            color_name = next(
                name for name, code in COLOR_COLUMNS.items()
                if code == color
            )
        elif color in ["", "nan", "None"]:
            color_name = "無色"
        else:
            color_name = "マルチ"

        grouped_cards[color_name].append(row)

    return grouped_cards

def build_card_html(row, border_color, preview_position, sort_column):
    """カード1枚分のHTMLを生成する。"""

    card_name = (
        row["Japanese Name"]
        if pd.notna(row["Japanese Name"])
        else row["Name"]
    )

    safe_name = html.escape(str(card_name))

    gih_wr = (
        str(row["GIH WR"])
        if pd.notna(row["GIH WR"])
        else "N/A"
    )
    safe_gih_wr = html.escape(gih_wr)

    # 並べ替え指標の値
    sort_value = (
        str(row[sort_column])
        if pd.notna(row[sort_column])
        else "N/A"
    )

    safe_sort_value = html.escape(sort_value)

    image_url = row["Image"]

    if pd.notna(image_url):
        safe_url = html.escape(str(image_url), quote=True)

        stats_html = build_stats_html(row)

        image_html = f"""
        <div class="card-preview">
            <img src="{safe_url}">
            <div class="card-stats">
                <div class="stats-grid">
                    {stats_html}
                </div>
            </div>
        </div>
        """
    else:
        image_html = ""

    sort_html = ""

    if sort_column != "GIH WR":
        sort_html = (
            f'<span class="card-name-sort">'
            f'{safe_sort_value}'
            f'</span>'
        )

    return (
        f'<div class="card-item {preview_position}">'
        f'<div class="card-name" '
        f'style="border-color: {border_color}; '
        f'background-image: url({safe_url});">'
        f'<span class="card-name-text">{safe_name}</span>'
        f'<div class="card-name-stats">'
        f'<span class="card-name-gih">{safe_gih_wr}</span>'
        f'{sort_html}'
        f'</div>'
        f'</div>'
        f'{image_html}'
        f'</div>'
    )

def fetch_card_images(names, progress, status):
    """カード画像を取得し、結果のリストを返す。"""

    results = []

    total = len(names)

    for i, name in enumerate(names):
        status.write(
            f"取得中: {name} ({i + 1}/{total})"
        )

        result = get_card_image(name)
        results.append(result)

        progress.progress((i + 1) / total)

    return results


def render_gallery(cards, BORDER_COLORS):
    """色別にカードを分類し、ギャラリーを表示する。"""

    st.subheader("Card Gallery")

    # 並べ替え条件
    sort_options = {
        "GIH WR（高い順）": ("GIH WR", False),
        "OH WR（高い順）": ("OH WR", False),
        "ALSA（低い順）": ("ALSA", True),
        "IIH（高い順）": ("IIH", False),
    }

    sort_label = st.selectbox(
        "並べ替え",
        options=list(sort_options.keys()),
    )

    sort_column, ascending = sort_options[sort_label]

    # 数値として並べ替える
    sort_values = pd.to_numeric(
        cards[sort_column].astype(str)
        .str.replace("%", "", regex=False)
        .str.replace("pp", "", regex=False),
        errors="coerce",
    )

    cards = (
        cards.assign(_sort_value=sort_values)
        .sort_values(
            by="_sort_value",
            ascending=ascending,
            na_position="last",
            kind="stable",
        )
        .drop(columns="_sort_value")
    )

    # 色ごとに分類
    grouped_cards = group_cards_by_color(cards)

    # 7列のギャラリーを表示
    columns = st.columns(7)

    for column, (color_name, card_list) in zip(
        columns, grouped_cards.items()
    ):
        with column:
            st.subheader(color_name)
            st.caption(f"{len(card_list)}枚")

            # カード画像の表示方向を決定
            preview_position = (
                "preview-right"
                if color_name in ["白", "青", "黒", "赤"]
                else "preview-left"
            )

            for row in card_list:
                card_html = build_card_html(
                    row,
                    BORDER_COLORS[color_name],
                    preview_position,
                    sort_column,
                )

                st.markdown(
                    card_html,
                    unsafe_allow_html=True
                )


def handle_image_fetch(df):
    """画像取得ボタンと取得処理を管理する。"""

    if st.button("日本語カード画像を取得"):
        progress = st.progress(0)
        status = st.empty()

        results = fetch_card_images(
            df["Name"],
            progress,
            status
        )

        df["Image"] = [
            r["image"] for r in results
        ]

        df["Japanese Name"] = [
            r["name_ja"] for r in results
        ]

        df["Image Status"] = [
            r["status"] for r in results
        ]

        st.session_state["card_data"] = df

        status.success("画像の取得が完了しました！")


##ページ表示
st.title("Card Data")
st.caption("17Lands Japanese Analytics")

st.markdown(
    CUSTOM_CSS,
    unsafe_allow_html=True
)

# CSVアップロード
uploaded_file = st.file_uploader(
    "17Lands CSVをアップロード",
    type=["csv"]
)

if uploaded_file is not None:

    df = pd.read_csv(uploaded_file)

    st.success(f"{len(df)}枚のカードを読み込みました")

    # CSVの内容確認
    with st.expander("CSVデータを確認"):
        st.dataframe(df)

    # 画像取得
    handle_image_fetch(df)
    
    # 取得済みデータの表示
    if "card_data" in st.session_state:

        cards = st.session_state["card_data"]

        render_gallery(cards, BORDER_COLORS)

else:
    st.info("17LandsのCSVファイルをアップロードしてください。")


