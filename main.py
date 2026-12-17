"""
Script to analyze history of stocks
- Executed with "streamlit run main.py"
- User will introduce the stock symbols
- yfinance module is used to get the data
- DataManager is used to gather the data as a DF
- PlotlyPlotter is used to create the plots
"""
from api_client import ApiClient
from data_manager import DataManager
from plotly_plotter import PlotlyPlotter
import streamlit as st
from ui_components import (init_session_state,render_analysis_controls,render_chart_guide,render_significant_moves)
from news_client import NewsClient
from ai_analyzer import AIAnalyzer

st.set_page_config(layout="wide") #Wide layout for dashboard
st.title("My stock analyzer")
init_session_state()

#Cache code
@st.cache_data(ttl=86400, show_spinner="Downloading full history...")
def fetch_stock_data(stock):
    #Instantiates the class and queries the data
    data_stock = ApiClient(stock, period="max")
    return data_stock.data_request()

@st.cache_data(ttl=86400, show_spinner="Loading S&P 500 stocks...")
def get_sp500_tickers():
    return ApiClient.get_sp500_tickers()

def _get_finnhub_api_key():
    try:
        return st.secrets["FINNHUB_API_KEY"]
    except Exception:
        return None

@st.cache_data(ttl=86400, show_spinner="Fetching company news...")
def fetch_company_news(symbol, from_date, to_date, company_name=""):
    api_key = _get_finnhub_api_key()
    if not api_key:
        raise ValueError("FINNHUB_API_KEY not found in .streamlit/secrets.toml")
    print(f"[Finnhub] Requesting news for {symbol} ({from_date} -> {to_date})")
    client = NewsClient(api_key)
    return client.get_company_news(symbol, from_date, to_date, company_name=company_name)

def _get_ai_config():
    try:
        return {
            "api_key": st.secrets["AI_API_KEY"],
            "base_url": st.secrets["AI_BASE_URL"],
            "model": st.secrets["AI_MODEL"],
        }
    except Exception:
        return None


@st.cache_data(ttl=86400, show_spinner="Analyzing catalyst with AI...")
def _cached_ai_analysis(symbol, company_name, move_info, articles, language, base_url, model):
    config = _get_ai_config()
    if not config:
        raise ValueError(
            "Missing AI_API_KEY, AI_BASE_URL, or AI_MODEL in .streamlit/secrets.toml"
        )
    print(f"[AI] Requesting analysis for {symbol} ({move_info['start_date']}) | model={model} | lang={language}")
    analyzer = AIAnalyzer(
        api_key=config["api_key"],
        base_url=base_url,
        model=model,
    )
    return analyzer.analyze_move(
        symbol=symbol,
        company_name=company_name,
        move_info=move_info,
        articles=articles,
        language=language,
    )


def analyze_move_catalyst(symbol, company_name, move_info, articles, language):
    config = _get_ai_config()
    if not config:
        raise ValueError(
            "Missing AI_API_KEY, AI_BASE_URL, or AI_MODEL in .streamlit/secrets.toml"
        )
    return _cached_ai_analysis(
        symbol,
        company_name,
        move_info,
        articles,
        language,
        config["base_url"],
        config["model"],
    )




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
    analyze_clicked = st.button("Analyze", width="stretch")


# Quick period, custom dates & significant move filters
start_date, end_date, z_threshold, require_high_volume = render_analysis_controls()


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
        if len(list_stocks) > 1:
            st.subheader("Multistock Performance Comparison (Base 100)")
            plotly_plot_master = PlotlyPlotter()
            space_base_100 = st.empty()
            st.caption(
                "**What is Base 100?** All stocks start at 100 on the selected start date "
                "to fairly compare their percentage return regardless of share price "
                "(e.g., 120 means +20% and 85 means -15%)."
            )
            st.divider()

        # Rendered outside the multi-stock check so it appears even for a single stock
        st.subheader("Individual Analysis")
        render_chart_guide()

        for stock in list_stocks:
        ### Download data ###
            #Gets data using the function created
            api_data = fetch_stock_data(stock)
            if api_data is None:
                st.error(f"Can't retrieve data for {stock}. Verify the name.")
                continue

        ### Creation of the dataframe ###
            # Create df
            stock_df = DataManager.dataframe_creation(api_data, stock)
            # Add variation column
            df_new_column = DataManager.addition_new_data(stock_df, stock, start_date, end_date)
            if df_new_column.empty:
                st.warning(f"No available data for {stock} between {start_date} and {end_date}.")
                continue

        ### Plotting ###
            #Add data in plot Base 100
            if len(list_stocks) > 1:
                plotly_plot_master.create_multi_line_plot(df_new_column, f'{stock} base 100', stock)
                space_base_100.plotly_chart(plotly_plot_master.fig, width="stretch")

            # Detect significant moves and render individual plot + table
            moves_df = DataManager.get_significant_moves(
                df_new_column,
                stock,
                z_threshold=z_threshold,
                require_high_volume=require_high_volume
            )
            fig_dashboard = PlotlyPlotter.create_static_dashboard(df_new_column, stock, moves_df)
            st.plotly_chart(fig_dashboard, width="stretch")
            ai_config = _get_ai_config()
            render_significant_moves(
                moves_df,
                stock,
                fetch_company_news,
                company_name=sp500_tickers.get(stock, ""),
                analyze_ai_fn=analyze_move_catalyst,
                ai_model_name=ai_config["model"] if ai_config else None
        )





