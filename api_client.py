"""
Used to connect to Yahoo Finance through yfinance to gather stock data
"""

import yfinance as yf
import pandas as pd

class ApiClient:
    def __init__(self, symbol, period="max"):
        self.symbol = symbol
        self.period = period  # Options: "6mo", "1y", "2y", "5y", "max"

    def data_request(self):
        try:
            ticker = yf.Ticker(self.symbol)
            df = ticker.history(period=self.period)
            if df.empty:
                print(f"Data not found for {self.symbol}")
                return None
            return df
        except Exception as e:
            print(f"Error when obtaining data for {self.symbol}: {e}")
            return None

    @staticmethod
    def get_sp500_tickers():
        try:
            url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
            tables = pd.read_html(url, storage_options={'User-Agent': 'Mozilla/5.0'})
            df_sp500 = tables[0]
            df_sp500['Symbol'] = df_sp500['Symbol'].str.replace('.', '-', regex=False)
            df_sp500 = df_sp500.sort_values('Symbol')
            return dict(zip(df_sp500['Symbol'], df_sp500['Security']))
        except Exception as e:
            print(f"Error loading S&P 500 tickers: {e}")
            return {}