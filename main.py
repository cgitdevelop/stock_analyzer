"""
Script to analyze history of stocks
- Executed with "streamlit run main.py"
- User will introduce the stock symbols
- API is used to get stock data with ApiClient()
- DataManager is used to gather the data as a DF
- PlotlyPlotter is used to create the plots
"""



from api_client import ApiClient
from data_manager import DataManager
from plotly_plotter import PlotlyPlotter
import plotly.graph_objects as go
import pandas as pd
import streamlit as st

st.set_page_config(layout="wide") #Wide layout for dashboard
st.title("My stock analyzer")

#Cache code
@st.cache_data(ttl=86400, show_spinner="Descargando datos de la API...") #it states 1 day of cache, and adds a message
def fetch_stock_data(stock):
    #Instantiates the class and queries the data
    data_stock = ApiClient(stock)
    return data_stock.data_request()

@st.cache_data(ttl=86400, show_spinner="Loading S&P 500 tickers...")
def get_sp500_tickers():
    url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
    tables = pd.read_html(url, storage_options={'User-Agent': 'Mozilla/5.0'})
    df_sp500 = tables[0]
    return sorted(df_sp500['Symbol'].tolist())

#User selection from S&P 500 list or custom tickers
sp500_tickers = get_sp500_tickers()
col1, col2 = st.columns([4, 1], vertical_alignment="bottom") #it creates 2 columns to show Analyze button

with col1:
    raw_stocks = st.multiselect(
        "Which stocks do you want to analyze?",
        options=sp500_tickers,
        placeholder="Search S&P 500 or type any ticker and press Enter (e.g., NOK)...",
        accept_new_options=True
    )

with col2:
    analyze_clicked = st.button("Analyze", use_container_width=True)

# Split comma-separated entries, normalize (trim, uppercase), and deduplicate preserving order
list_stocks = list(dict.fromkeys(
    part.strip().upper()
    for entry in raw_stocks
    for part in entry.split(',')
    if part.strip() #It avoids the error of creating one entry with 2 stocks not readable by the API
))

if list_stocks:
    if analyze_clicked:
        data_manager = DataManager()
        #Initialize multi-stock plot if there are multiple stocks
        if len(list_stocks) > 1:
            fig_master = go.Figure()
            fig_master.update_layout(
                title_text="Performance Comparison (Base 100)",
                template="plotly_dark",
                height=500
            )
            space_base_100 = st.empty()
            st.divider()
            plotly_plot_master = PlotlyPlotter(fig_master)

        for stock in list_stocks:

        ### Download of data from API ###
            #Gets data using the function created
            api_data = fetch_stock_data(stock)
            # Check if too many queries used
            if api_data is None:
                st.error("Stopping process due to excess of API requests")
                break

        ### Creation of the dataframe ###
            # Create df
            stock_df = data_manager.dataframe_creation(api_data, stock)
            # Add variation column
            df_new_column = data_manager.addition_new_data(stock_df, stock)

        ### Plotting ###
            #Add data in plot Base 100
            if len(list_stocks) > 1:
                plotly_plot_master.create_multi_line_plot(df_new_column, f'{stock} base 100', stock)
                space_base_100.plotly_chart(fig_master, use_container_width=True)

            #Render of individual plot
            fecha_inicio = df_new_column['Date'].min().strftime('%Y-%m-%d')
            fecha_fin = df_new_column['Date'].max().strftime('%Y-%m-%d')

            st.subheader(f"Individual Analysis: {stock}")
            st.text(f"Data period: {fecha_inicio} to {fecha_fin}")

            plotly_plot_ind = PlotlyPlotter(None)
            fig_dashboard = plotly_plot_ind.create_static_dashboard(df_new_column, stock)
            st.plotly_chart(fig_dashboard, use_container_width=True)





