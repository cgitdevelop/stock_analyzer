"""
Reusable Streamlit UI components and session state helpers
"""

import calendar
from datetime import date, timedelta
import streamlit as st
from news_client import NewsClient

MIN_ALLOWED_DATE = date(1970, 1, 1)
MONTHS = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr",
    5: "May", 6: "Jun", 7: "Jul", 8: "Aug",
    9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"
}
PERIOD_OPTIONS = {"6M": 182, "1Y": 365, "2Y": 730, "5Y": 1825, "Max": None}
SENSITIVITY_OPTIONS = {"Relaxed": 1.5, "Normal": 2.0, "Strict": 2.5}
MAX_DISPLAY_NEWS = 15
MAX_AI_NEWS = 25
AI_LANGUAGE_OPTIONS = ["English", "Español"]

CONFIDENCE_META = {
    "High": {"color": "green", "English": "High", "Español": "Alta"},
    "Medium": {"color": "orange", "English": "Medium", "Español": "Media"},
    "Low": {"color": "red", "English": "Low", "Español": "Baja"},
    "No clear catalyst": {
        "color": "gray",
        "English": "No clear catalyst",
        "Español": "Sin catalizador claro",
    },
}



def _set_date_state(prefix, target_date):
    st.session_state[f"{prefix}_year"] = target_date.year
    st.session_state[f"{prefix}_month"] = target_date.month
    st.session_state[f"{prefix}_day"] = target_date.day


def _get_date_from_state(prefix):
    y = st.session_state[f"{prefix}_year"]
    m = st.session_state[f"{prefix}_month"]
    max_day = calendar.monthrange(y, m)[1]
    if st.session_state[f"{prefix}_day"] > max_day:
        st.session_state[f"{prefix}_day"] = max_day
    return date(y, m, st.session_state[f"{prefix}_day"])


def init_session_state():
    today = date.today()
    if "start_year" not in st.session_state:
        _set_date_state("start", today - timedelta(days=365))
    if "end_year" not in st.session_state:
        _set_date_state("end", today)
    if "quick_period" not in st.session_state:
        st.session_state.quick_period = "1Y"
    if "analyzed" not in st.session_state:
        st.session_state.analyzed = False
    if "move_sensitivity" not in st.session_state:
        st.session_state.move_sensitivity = "Normal"
    if "require_high_volume" not in st.session_state:
        st.session_state.require_high_volume = True
    if "news_loaded" not in st.session_state:
        st.session_state.news_loaded = set()
    if "ai_loaded" not in st.session_state:
        st.session_state.ai_loaded = set()
    if "active_move" not in st.session_state:
        st.session_state.active_move = {}

def _on_period_change():
    selected = st.session_state.quick_period
    if selected is not None:
        days = PERIOD_OPTIONS[selected]
        end = date.today()
        start = MIN_ALLOWED_DATE if days is None else end - timedelta(days=days)
        _set_date_state("start", start)
        _set_date_state("end", end)


def _on_manual_date_change():
    # Unselect quick period if the user picks a custom date
    st.session_state.quick_period = None


def _date_selector(title, prefix):
    years = list(range(date.today().year, MIN_ALLOWED_DATE.year - 1, -1))
    st.caption(title)
    c_year, c_month, c_day = st.columns([1.1, 1.1, 0.9])

    year = c_year.selectbox(
        "Year", years, key=f"{prefix}_year",
        on_change=_on_manual_date_change, label_visibility="collapsed"
    )
    month = c_month.selectbox(
        "Month", list(MONTHS.keys()), format_func=lambda m: MONTHS[m],
        key=f"{prefix}_month", on_change=_on_manual_date_change, label_visibility="collapsed"
    )

    max_day = calendar.monthrange(year, month)[1]
    if st.session_state[f"{prefix}_day"] > max_day:
        st.session_state[f"{prefix}_day"] = max_day

    day = c_day.selectbox(
        "Day", list(range(1, max_day + 1)), key=f"{prefix}_day",
        on_change=_on_manual_date_change, label_visibility="collapsed"
    )
    return date(year, month, day)


def render_analysis_controls():
    ctrl_col1, ctrl_col2, ctrl_col3, _ = st.columns([2, 2, 2, 1], vertical_alignment="center")

    with ctrl_col1:
        st.segmented_control(
            "Period",
            options=list(PERIOD_OPTIONS.keys()),
            key="quick_period",
            on_change=_on_period_change,
            label_visibility="collapsed"
        )

    preview_start = _get_date_from_state("start")
    preview_end = _get_date_from_state("end")

    with ctrl_col2:
        with st.popover(f"📅 {preview_start.strftime('%Y-%m-%d')} → {preview_end.strftime('%Y-%m-%d')}"):
            start_date = _date_selector("Start (Year / Month / Day)", "start")
            end_date = _date_selector("End (Year / Month / Day)", "end")

    vol_tag = "High Vol" if st.session_state.require_high_volume else "Any Vol"
    with ctrl_col3:
        with st.popover(f"⚡ Moves: {st.session_state.move_sensitivity} · {vol_tag}"):
            sensitivity = st.radio(
                "Sensitivity (Z-Score threshold)",
                options=list(SENSITIVITY_OPTIONS.keys()),
                horizontal=True,
                key="move_sensitivity"
            )
            st.caption("Relaxed: |Z| ≥ 1.5σ · Normal: |Z| ≥ 2.0σ · Strict: |Z| ≥ 2.5σ")
            require_high_volume = st.toggle(
                "Require high volume (≥ 1.5x 60d avg)",
                key="require_high_volume"
            )

    z_threshold = SENSITIVITY_OPTIONS[sensitivity]
    return start_date, end_date, z_threshold, require_high_volume


def render_chart_guide():
    with st.expander("ℹ️ How to read the individual charts (Price, SMA & RSI)"):
        info_col1, info_col2 = st.columns(2)
        with info_col1:
            st.markdown(
                """
                **Left Chart — Trend (Price & Moving Averages)**
                * **Close Price (white):** Closing price for each trading session.
                * **SMA 20 (dotted cyan):** 20-day Simple Moving Average (~1 month). Tracks the **short-term** trend.
                * **SMA 50 (dashed orange):** 50-day Simple Moving Average (~2.5 months). Tracks the **medium-term** trend.
                * **Markers (▲ green / ▼ red):** Statistically unusual daily moves (based on Z-Score and volume filters). Hover over any marker for details.
                * *Quick read:* When SMA 20 crosses above SMA 50, it often signals bullish momentum; crossing below suggests weakness or a downtrend.
                """
            )
        with info_col2:
            st.markdown(
                """
                **Right Chart — Momentum (RSI 14)**
                * **RSI (magenta):** Relative Strength Index (0 to 100). Measures the speed and magnitude of recent price moves over the last 14 trading days.
                * **Red line (70 — Overbought):** The stock has risen sharply; it may be stretched in the short term and due for a pullback.
                * **Green line (30 — Oversold):** The stock has dropped sharply; it may signal selling exhaustion and a potential bounce.
                """
            )

def _escape_markdown(text):
    # Prevent Streamlit from rendering '$' in financial headlines as LaTeX math
    return text.replace("$", r"\$")

def _centered_cell(text, bold=False, color=None):
    weight = "font-weight: 600;" if bold else ""
    color_css = f"color: {color};" if color else ""
    st.markdown(
        f"<div style='text-align: center; {weight} {color_css}'>{text}</div>",
        unsafe_allow_html=True,
    )

def _render_ai_analysis_card(analysis, ai_articles, language):
    is_es = language == "Español"
    labels = {
        "title": "Análisis de Catalizador (IA)" if is_es else "AI Catalyst Analysis",
        "confidence": "Confianza" if is_es else "Confidence",
        "category": "Categoría" if is_es else "Category",
        "summary": "Resumen" if is_es else "Summary",
        "reasoning": "Razonamiento causal" if is_es else "Causal Reasoning",
        "sources": "Artículos de respaldo" if is_es else "Supporting Articles",
        "no_sources": (
            "No se citó ningún artículo como catalizador claro."
            if is_es else "No specific article cited as a clear driver."
        ),
    }

    conf_key = analysis.get("confidence", "No clear catalyst")
    conf_info = CONFIDENCE_META.get(conf_key, CONFIDENCE_META["No clear catalyst"])
    conf_text = conf_info[language]
    conf_color = conf_info["color"]

    with st.container(border=True):
        st.markdown(f"**✨ {labels['title']}** — {_escape_markdown(analysis.get('verdict', ''))}")
        st.markdown(
            f"**{labels['confidence']}:** :{conf_color}[**{conf_text}**] · "
            f"**{labels['category']}:** {_escape_markdown(analysis.get('catalyst_type', 'Unknown'))}"
        )
        st.markdown(f"**{labels['summary']}:** {_escape_markdown(analysis.get('summary', ''))}")
        st.markdown(f"**{labels['reasoning']}:** {_escape_markdown(analysis.get('causal_explanation', ''))}")

        key_ids = analysis.get("key_article_ids", [])
        st.markdown(f"**{labels['sources']}:**")
        if not key_ids:
            st.caption(labels["no_sources"])
        else:
            for idx in key_ids:
                art = ai_articles[idx - 1]
                headline = _escape_markdown(art["headline"])
                if art["url"]:
                    st.markdown(f"* [{idx}] **[{headline}]({art['url']})** ({art['date']} · {art['source']})")
                else:
                    st.markdown(f"* [{idx}] **{headline}** ({art['date']} · {art['source']})")

def render_significant_moves(
    moves_df,
    stock,
    fetch_news_fn,
    company_name="",
    analyze_ai_fn=None,
    ai_model_name=None
):
    count = len(moves_df)
    with st.expander(f"⚡ Significant Moves — {stock} ({count} detected)"):
        if moves_df.empty:
            st.info(
                "No significant moves detected in this period with the current settings. "
                "Try switching to Relaxed sensitivity or turning off the high-volume filter."
            )
            return

        active_start = st.session_state.active_move.get(stock)
        rows_by_date = {}
        articles = None
        from_str = ""
        to_str = ""

        # Top split: compact table on the left, AI controls + AI card on the right
        col_table, col_ai = st.columns([1.0, 1.1], gap="large")

        with col_table:
            col_widths = [1.25, 0.65, 0.9, 1.1, 1.2, 1.2, 1.35]
            headers = ["Start Date", "Days", "Close", "Change (%)", "Peak Z-Score", "Peak Volume", "News"]
            table_height = 360 if len(moves_df) > 8 else "content"

            with st.container(height=table_height, border=True):
                header_cols = st.columns(col_widths, gap="small", vertical_alignment="center")
                for col, title in zip(header_cols, headers):
                    with col:
                        _centered_cell(title, bold=True)

                st.markdown(
                    "<hr style='margin: 6px 0 8px 0; border: none; border-top: 1px solid rgba(128,128,128,0.4);'>",
                    unsafe_allow_html=True,
                )

                for idx, (_, row) in enumerate(moves_df.iterrows()):
                    start_str = row['Date'].strftime('%Y-%m-%d')
                    rows_by_date[start_str] = row

                    ret_val = float(row[f'{stock} daily return'])
                    sign = "+" if ret_val >= 0 else ""
                    ret_color = "#00C853" if ret_val >= 0 else "#FF5252"

                    row_from, row_to = NewsClient.calculate_news_window(row['Previous Date'], row['End Date'])
                    row_req_key = (stock, row_from.strftime('%Y-%m-%d'), row_to.strftime('%Y-%m-%d'))
                    is_active = (active_start == start_str)

                    row_cols = st.columns(col_widths, gap="small", vertical_alignment="center")
                    with row_cols[0]:
                        _centered_cell(start_str)
                    with row_cols[1]:
                        _centered_cell(f"{int(row['Duration'])}d")
                    with row_cols[2]:
                        _centered_cell(f"{row[f'{stock} close value']:.2f}")
                    with row_cols[3]:
                        _centered_cell(f"{sign}{ret_val:.2f}%", bold=True, color=ret_color)
                    with row_cols[4]:
                        _centered_cell(f"{row[f'{stock} z_score']:.2f}σ")
                    with row_cols[5]:
                        _centered_cell(f"{row[f'{stock} volume ratio']:.2f}x")
                    with row_cols[6]:
                        btn_label = "👁️ Viewing" if is_active else "📰 Fetch"
                        btn_type = "primary" if is_active else "secondary"
                        if st.button(
                            btn_label,
                            key=f"fetch_move_{stock}_{start_str}",
                            type=btn_type,
                            width="stretch",
                        ):
                            if is_active:
                                st.session_state.active_move.pop(stock, None)
                            else:
                                st.session_state.active_move[stock] = start_str
                                st.session_state.news_loaded.add(row_req_key)
                            st.rerun()

                    if idx < len(moves_df) - 1:
                        st.markdown(
                            "<hr style='margin: 4px 0; border: none; border-top: 1px solid rgba(128,128,128,0.18);'>",
                            unsafe_allow_html=True,
                        )

        selected_row = rows_by_date.get(active_start)

        with col_ai:
            if selected_row is None:
                st.info("👈 Click **📰 Fetch** on any row to inspect news and run AI catalyst analysis.")
            else:
                sel_start_str = selected_row['Date'].strftime('%Y-%m-%d')
                sel_ret = float(selected_row[f'{stock} daily return'])

                from_date, to_date = NewsClient.calculate_news_window(
                    selected_row['Previous Date'], selected_row['End Date']
                )
                from_str = from_date.strftime('%Y-%m-%d')
                to_str = to_date.strftime('%Y-%m-%d')

                if from_date < date.today() - timedelta(days=365):
                    st.caption(
                        "⚠️ Note: Finnhub's free tier only covers the last 12 months. "
                        "Older dates may return no news."
                    )

                request_key = (stock, from_str, to_str)
                if request_key in st.session_state.news_loaded:
                    try:
                        articles = fetch_news_fn(stock, from_str, to_str, company_name)
                    except Exception as e:
                        st.error(f"Could not fetch news: {e}")
                        st.session_state.news_loaded.discard(request_key)
                        st.session_state.active_move.pop(stock, None)
                        articles = None

                    if articles is not None and not articles:
                        st.info(
                            f"No company news found on Finnhub for {stock} "
                            f"between {from_str} and {to_str}."
                        )
                    elif articles:
                        ai_articles = NewsClient.select_top_news(articles, limit=MAX_AI_NEWS)

                        # Row 1: Language label + radio buttons inline, tight gap, centered
                        with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
                            st.markdown("**AI output language**", width="content")
                            ai_language = st.radio(
                                "AI output language",
                                options=AI_LANGUAGE_OPTIONS,
                                horizontal=True,
                                key=f"ai_lang_{stock}_{from_str}_{to_str}",
                                label_visibility="collapsed",
                                width="content",
                            )

                        # Row 2: Analyze button + model info inline to the right, centered
                        with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
                            ai_clicked = st.button(
                                "✨ Analyze catalyst with AI",
                                key=f"ai_btn_{stock}_{from_str}_{to_str}",
                                width="content",
                                disabled=(analyze_ai_fn is None or not ai_model_name),
                            )
                            if ai_model_name:
                                st.caption(
                                    f"Model: `{ai_model_name}` · Analyzes top {len(ai_articles)} "
                                    f"filtered articles ({from_str} → {to_str}).",
                                    width="content",
                                )
                            else:
                                st.caption(
                                    "⚠️ Configure `AI_API_KEY`, `AI_BASE_URL`, and `AI_MODEL` in "
                                    "`.streamlit/secrets.toml`.",
                                    width="content",
                                )

                        ai_request_key = (stock, from_str, to_str, ai_language, ai_model_name or "")
                        if ai_clicked:
                            st.session_state.ai_loaded.add(ai_request_key)

                        if ai_request_key in st.session_state.ai_loaded and analyze_ai_fn and ai_model_name:
                            move_info = {
                                "start_date": sel_start_str,
                                "end_date": selected_row['End Date'].strftime('%Y-%m-%d'),
                                "duration_days": int(selected_row['Duration']),
                                "start_close": float(selected_row[f'{stock} close value']),
                                "total_return_pct": sel_ret,
                                "peak_z_score": float(selected_row[f'{stock} z_score']),
                                "peak_volume_ratio": float(selected_row[f'{stock} volume ratio']),
                                "news_window_from": from_str,
                                "news_window_to": to_str,
                            }
                            try:
                                analysis = analyze_ai_fn(
                                    stock, company_name, move_info, ai_articles, ai_language
                                )
                                _render_ai_analysis_card(analysis, ai_articles, ai_language)
                            except Exception as e:
                                st.error(f"Could not run AI analysis: {e}")
                                st.session_state.ai_loaded.discard(ai_request_key)

        # Bottom full-width section (OUTSIDE col_table / col_ai, below the table)
        if articles:
            total = len(articles)
            with st.container(border=True):
                show_news = st.toggle(
                    f"📰 **Fetched news** (Found {total} unique articles · {from_str} → {to_str})",
                    value=False,
                    key=f"expand_news_{stock}_{from_str}_{to_str}",
                )

                if show_news:
                    show_all = False
                    if total > MAX_DISPLAY_NEWS:
                        col_cap, col_chk = st.columns([3, 1], vertical_alignment="center")
                        col_cap.caption(
                            f"Showing top {MAX_DISPLAY_NEWS} most relevant (balanced across days)."
                        )
                        show_all = col_chk.checkbox(
                            "Show all",
                            key=f"show_all_news_{stock}_{from_str}",
                        )

                    visible_articles = (
                        articles if show_all
                        else NewsClient.select_top_news(articles, limit=MAX_DISPLAY_NEWS)
                    )
                    container_height = 420 if len(visible_articles) > 3 else "content"

                    with st.container(height=container_height, border=False):
                        for idx, art in enumerate(visible_articles):
                            headline = _escape_markdown(art["headline"])
                            if art["url"]:
                                st.markdown(f"**[{headline}]({art['url']})**")
                            else:
                                st.markdown(f"**{headline}**")

                            st.caption(
                                f"{art['datetime']} · {art['source']} · Relevance: {art['score']}"
                            )

                            if art["summary"]:
                                st.markdown(_escape_markdown(art["summary"]))

                            if idx < len(visible_articles) - 1:
                                st.divider()