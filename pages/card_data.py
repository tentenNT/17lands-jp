import streamlit as st
import pandas as pd
import html

from src.scryfall_client import get_card_image


st.title("Card Data")
st.caption("17Lands Japanese Analytics")


st.markdown("""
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
    display: block;
    padding: 6px 9px;
    border: 1.5px solid;
    border-radius: 9px;
    font-size: 12px;
    line-height: 1.4;
    color: inherit;
    background: rgba(128, 128, 128, 0.06);
    cursor: default;
    overflow-wrap: anywhere;

    /* カード名をアンカーにする */
    anchor-name: --card-anchor;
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
    padding: 8px 4px 2px;
    color: #eeeeee;
    font-size: 13px;
}

/* 統計情報の各行 */
.stat-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 5px 2px;
    border-bottom: 1px solid #444444;
}

.stat-row:last-child {
    border-bottom: none;
}

/* 指標名と母数 */
.stat-label {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-weight: 600;
}

/* 母数 */
.stat-sample {
    font-size: 10px;
    font-weight: normal;
    color: #999999;
}

/* 指標の数値 */
.stat-value {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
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
""", unsafe_allow_html=True)


border_colors = {
    "白": "#D6D2B4",
    "青": "#5599D0",
    "黒": "#888888",
    "赤": "#D66B60",
    "緑": "#65A477",
    "マルチカラー": "#C9A34E",
    "無色": "#999999",
}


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
    if st.button("日本語カード画像を取得"):

        progress = st.progress(0)
        status = st.empty()

        results = []

        for i, name in enumerate(df["Name"]):

            status.write(
                f"取得中: {name} ({i + 1}/{len(df)})"
            )

            result = get_card_image(name)
            results.append(result)

            progress.progress((i + 1) / len(df))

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

    # 取得済みデータの表示
    if "card_data" in st.session_state:

        cards = st.session_state["card_data"]

        st.subheader("Card Gallery")

        color_columns = {
            "白": "W",
            "青": "U",
            "黒": "B",
            "赤": "R",
            "緑": "G",
        }

        # 色別にカードを分類
        grouped_cards = {
            "白": [],
            "青": [],
            "黒": [],
            "赤": [],
            "緑": [],
            "マルチカラー": [],
            "無色": [],
        }

        for _, row in cards.iterrows():
            color = str(row["Color"]).strip()

            if color in color_columns.values():
                color_name = next(
                    name for name, code in color_columns.items()
                    if code == color
                )
            elif color in ["", "nan", "None"]:
                color_name = "無色"
            else:
                color_name = "マルチカラー"

            grouped_cards[color_name].append(row)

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
                    card_name = (
                        row["Japanese Name"]
                        if pd.notna(row["Japanese Name"])
                        else row["Name"]
                    )

                    safe_name = html.escape(str(card_name))
                    border_color = border_colors[color_name]

                    image_url = row["Image"]

                    if pd.notna(image_url):
                        safe_url = html.escape(str(image_url), quote=True)

                        # 母数を3桁区切りで表示する
                        def format_count(value):
                            if pd.isna(value):
                                return "N/A"
                            try:
                                return f"{int(float(value)):,}"
                            except (ValueError, TypeError):
                                return str(value)

                        # 統計情報
                        stats = [
                            ("GIH WR", row["GIH WR"], "# " + format_count(row["# GIH"])),
                            ("OH WR", row["OH WR"], "# " + format_count(row["# OH"])),
                            ("ALSA", row["ALSA"], "# " + format_count(row["# Seen"])),
                            ("IIH", row["IIH"], None),
                        ]

                        stats_html = ""

                        for label, value, sample in stats:
                            safe_label = html.escape(str(label))
                            safe_value = html.escape(str(value))

                            if sample is not None:
                                safe_sample = html.escape(str(sample))
                                sample_html = (
                                    f'<span class="stat-sample">{safe_sample}</span>'
                                )
                            else:
                                sample_html = ""

                            stats_html += (
                                '<div class="stat-row">'
                                '<span class="stat-label">'
                                f'{safe_label}'
                                f'{sample_html}'
                                '</span>'
                                f'<span class="stat-value">{safe_value}</span>'
                                '</div>'
                            )

                        image_html = f"""
                        <div class="card-preview">
                            <img src="{safe_url}">
                            <div class="card-stats">
                                {stats_html}
                            </div>
                        </div>
                        """
                    else:
                        image_html = ""

                    st.markdown(
                        f"""
                        <div class="card-item {preview_position}">
                            <div class="card-name"
                                style="border-color: {border_color};">
                                {safe_name}
                            </div>
                            {image_html}
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

else:
    st.info("17LandsのCSVファイルをアップロードしてください。")


