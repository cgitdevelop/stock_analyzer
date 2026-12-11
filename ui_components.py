"""
Reusable Streamlit UI components and session state helpers
"""

import calendar
from datetime import date, timedelta
import streamlit as st

MIN_ALLOWED_DATE = date(1970, 1, 1)
MONTHS = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr",
    5: "May", 6: "Jun", 7: "Jul", 8: "Aug",
    9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"
}
PERIOD_OPTIONS = {"6M": 182, "1Y": 365, "2Y": 730, "5Y": 1825, "Max": None}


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


def render_date_controls():
    ctrl_col1, ctrl_col2, _ = st.columns([2, 2, 3], vertical_alignment="center")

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

    return start_date, end_date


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