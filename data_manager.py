"""
Used to create a DataFrame from the data obtained with the API
- It gathers data in a structured way
- It adds new columns with the new calculations to generate the plots
"""


import pandas as pd

class DataManager:
    @staticmethod
    def dataframe_creation(data, stock):
        # Copy to avoid mutating Streamlit's cached DataFrame
        stock_df = data.copy()
        # Ensure ascending chronological order
        stock_df = stock_df.sort_index(ascending=True)
        # Rename 'Close' column to match the rest of the app
        stock_df = stock_df.rename(columns={'Close': f'{stock} close value'})
        # Move DatetimeIndex ('Date') to a regular column and remove timezone
        stock_df = stock_df.reset_index()
        stock_df['Date'] = stock_df['Date'].dt.tz_localize(None)
        return stock_df

    @staticmethod
    def addition_new_data(stock_df, stock, start_date=None, end_date=None):
        # Remove initial NaN only if the Close price is missing
        stock_df = stock_df.dropna(subset=[f'{stock} close value'])

        #Calculate indicators on FULL history (so SMA 50 and RSI are accurate from day 1 of the selected range)
        stock_df[f'{stock} SMA 20'] = stock_df[f'{stock} close value'].rolling(window=20).mean().round(2)
        stock_df[f'{stock} SMA 50'] = stock_df[f'{stock} close value'].rolling(window=50).mean().round(2)

        delta = stock_df[f'{stock} close value'].diff()
        gain = delta.clip(lower=0)
        loss = -1 * delta.clip(upper=0)
        avg_gain = gain.ewm(com=13, adjust=False).mean()
        avg_loss = loss.ewm(com=13, adjust=False).mean()
        rs = avg_gain / avg_loss
        stock_df[f'{stock} RSI'] = (100 - (100 / (1 + rs))).round(2)

        #Remove rows with NaN from rolling calculations
        stock_df = stock_df.dropna()

        #Filter by selected date range
        if start_date and end_date:
            mask = (stock_df['Date'] >= pd.Timestamp(start_date)) & (stock_df['Date'] <= pd.Timestamp(end_date))
            stock_df = stock_df.loc[mask].copy()

        #Avoid crash if no data exists in the selected range
        if stock_df.empty:
            return stock_df

        #Calculate Base 100 starting from the filtered start_date
        stock_df[f'{stock} base 100'] = (
                (stock_df[f'{stock} close value'] / stock_df[f'{stock} close value'].iloc[0]) * 100
        ).round(2)

        stock_df = stock_df.reset_index(drop=True)
        return stock_df









