"""
Script to analyze history of stocks
- Executed with "streamlit run main.py"
- User will introduce the stock symbols
- API is used to get stock data with ApiClient()
- DataManager is used to gather the data as a DF
- PlotlyPlotter is used to create the plots
"""

import calendar
from datetime import date, timedelta
from api_client import ApiClient
from data_manager import DataManager
from plotly_plotter import PlotlyPlotter
import plotly.graph_objects as go
import pandas as pd
import streamlit as st

st.set_page_config(layout="wide") #Wide layout for dashboard
st.title("My stock analyzer")

#Cache code
@st.cache_data(ttl=86400, show_spinner="Downloading full history...")
def fetch_stock_data(stock):
    #Instantiates the class and queries the data
    data_stock = ApiClient(stock, period="max")
    return data_stock.data_request()

@st.cache_data(ttl=86400, show_spinner="Loading S&P 500 stocks...")
def get_sp500_tickers():
    url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
    tables = pd.read_html(url, storage_options={'User-Agent': 'Mozilla/5.0'})
    df_sp500 = tables[0]
    df_sp500['Symbol'] = df_sp500['Symbol'].str.replace('.', '-', regex=False)
    df_sp500 = df_sp500.sort_values('Symbol')
    return dict(zip(df_sp500['Symbol'], df_sp500['Security']))


# Configuración de fechas y periodos rápidos
today = date.today()
min_allowed_date = date(1970, 1, 1)
YEARS = list(range(today.year, min_allowed_date.year - 1, -1))
MONTHS = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr",
    5: "May", 6: "Jun", 7: "Jul", 8: "Aug",
    9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"
}
PERIOD_OPTIONS = {"6M": 182, "1Y": 365, "2Y": 730, "5Y": 1825, "Max": None}

def set_date_state(prefix, target_date):
    st.session_state[f"{prefix}_year"] = target_date.year
    st.session_state[f"{prefix}_month"] = target_date.month
    st.session_state[f"{prefix}_day"] = target_date.day

def get_date_from_state(prefix):
    y = st.session_state[f"{prefix}_year"]
    m = st.session_state[f"{prefix}_month"]
    max_day = calendar.monthrange(y, m)[1]
    if st.session_state[f"{prefix}_day"] > max_day:
        st.session_state[f"{prefix}_day"] = max_day
    return date(y, m, st.session_state[f"{prefix}_day"])

# Inicializar estado (por defecto: último año)
if "start_year" not in st.session_state:
    set_date_state("start", today - timedelta(days=365))
if "end_year" not in st.session_state:
    set_date_state("end", today)
if "quick_period" not in st.session_state:
    st.session_state.quick_period = "1Y"
if "analyzed" not in st.session_state:
    st.session_state.analyzed = False

def on_period_change():
    selected = st.session_state.quick_period
    if selected is not None:
        days = PERIOD_OPTIONS[selected]
        end = date.today()
        start = min_allowed_date if days is None else end - timedelta(days=days)
        set_date_state("start", start)
        set_date_state("end", end)

def on_manual_date_change():
    # Desmarca el periodo rápido si el usuario elige una fecha manual
    st.session_state.quick_period = None

def date_selector(title, prefix):
    st.caption(title)
    c_year, c_month, c_day = st.columns([1.1, 1.1, 0.9])
    year = c_year.selectbox(
        "Año", YEARS, key=f"{prefix}_year",
        on_change=on_manual_date_change, label_visibility="collapsed"
    )
    month = c_month.selectbox(
        "Mes", list(MONTHS.keys()), format_func=lambda m: MONTHS[m],
        key=f"{prefix}_month", on_change=on_manual_date_change, label_visibility="collapsed"
    )
    max_day = calendar.monthrange(year, month)[1]
    if st.session_state[f"{prefix}_day"] > max_day:
        st.session_state[f"{prefix}_day"] = max_day
    day = c_day.selectbox(
        "Día", list(range(1, max_day + 1)), key=f"{prefix}_day",
        on_change=on_manual_date_change, label_visibility="collapsed"
    )
    return date(year, month, day)


#Stock selection from S&P 500 list
sp500_tickers = get_sp500_tickers()
col1, col2 = st.columns([4, 1], vertical_alignment="bottom") #it creates 2 columns to show Analyze button

with col1:
    raw_stocks = st.multiselect(
        "Which stocks do you want to analyze?",
        options=list(sp500_tickers.keys()),
        format_func=lambda s: f"{s} - {sp500_tickers[s]}" if s in sp500_tickers else s,
        placeholder="Search by ticker or company name (e.g., AAPL, Apple, NOK)...",
        accept_new_options=True
    )

with col2:
    analyze_clicked = st.button("Analyze", use_container_width=True)

# Barra compacta de periodo rápido y fechas personalizadas
ctrl_col1, ctrl_col2, _ = st.columns([2, 2, 3], vertical_alignment="center")

with ctrl_col1:
    st.segmented_control(
        "Period",
        options=list(PERIOD_OPTIONS.keys()),
        key="quick_period",
        on_change=on_period_change,
        label_visibility="collapsed"
    )

preview_start = get_date_from_state("start")
preview_end = get_date_from_state("end")

with ctrl_col2:
    with st.popover(f"📅 {preview_start.strftime('%Y-%m-%d')} → {preview_end.strftime('%Y-%m-%d')}"):
        start_date = date_selector("Start (Year / Month / Day)", "start")
        end_date = date_selector("End (Year / Month / Day)", "end")



#Normalize stock list
list_stocks = list(dict.fromkeys(
    part.strip().upper()
    for entry in raw_stocks
    for part in entry.split(',')
    if part.strip()
))

#Persist analysis state so changing dates updates plots automatically
if analyze_clicked:
    st.session_state.analyzed = True
if not list_stocks:
    st.session_state.analyzed = False



#Run analysis and render plots
if list_stocks and st.session_state.analyzed:
    if start_date >= end_date:
        st.warning("Start date must be earlier than end date.")
    else:
        data_manager = DataManager()

        if len(list_stocks) > 1:
            fig_master = go.Figure()
            fig_master.update_layout(
                title_text="Performance Comparison (Base 100)",
                template="plotly_dark",
                height=500
            )
            fig_master.update_xaxes(
                showgrid=True,
                gridwidth=1,
                gridcolor="rgba(255, 255, 255, 0.2)",
                griddash="dot",
                showspikes=True, spikemode="across", spikecolor="gray", spikethickness=1
            )
            space_base_100 = st.empty()
            st.caption(
                "**What is Base 100?** All stocks start at 100 on the selected start date "
                "to fairly compare their percentage return regardless of share price "
                "(e.g., 120 means +20% and 85 means -15%)."
            )
            st.divider()
            plotly_plot_master = PlotlyPlotter(fig_master)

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


        for stock in list_stocks:
        ### Download data ###
            #Gets data using the function created
            api_data = fetch_stock_data(stock)
            # Check if too many queries used
            if api_data is None:
                st.error(f"Can't retrieve data for {stock}. Verify the name.")
                continue

        ### Creation of the dataframe ###
            # Create df
            stock_df = data_manager.dataframe_creation(api_data, stock)
            # Add variation column
            df_new_column = data_manager.addition_new_data(stock_df, stock, start_date, end_date)
            if df_new_column.empty:
                st.warning(f"No available data for {stock} between {start_date} and {end_date}.")
                continue

        ### Plotting ###
            #Add data in plot Base 100
            if len(list_stocks) > 1:
                plotly_plot_master.create_multi_line_plot(df_new_column, f'{stock} base 100', stock)
                space_base_100.plotly_chart(fig_master, use_container_width=True)

            #Render of individual plot
            fecha_inicio = df_new_column['Date'].min().strftime('%Y-%m-%d')
            fecha_fin = df_new_column['Date'].max().strftime('%Y-%m-%d')

            company_name = sp500_tickers.get(stock)
            title_label = f"{stock} - {company_name}" if company_name else stock
            st.subheader(f"Individual Analysis: {title_label}")
            st.text(f"Data period: {fecha_inicio} to {fecha_fin}")

            plotly_plot_ind = PlotlyPlotter(None)
            fig_dashboard = plotly_plot_ind.create_static_dashboard(df_new_column, stock)
            st.plotly_chart(fig_dashboard, use_container_width=True)





