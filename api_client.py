"""
Used to connect to Yahoo Finance through yfinance to gather stock data
"""

import yfinance as yf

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
