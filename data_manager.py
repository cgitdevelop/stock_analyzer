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

        # Calculate daily return %, rolling Z-Score (60d prior) and Volume Ratio (60d prior)
        daily_ret = stock_df[f'{stock} close value'].pct_change() * 100
        ret_rolling = daily_ret.shift(1).rolling(window=60, min_periods=20)
        ret_mean = ret_rolling.mean()
        ret_std = ret_rolling.std().replace(0, float('nan'))

        stock_df[f'{stock} daily return'] = daily_ret.round(2)
        stock_df[f'{stock} z_score'] = ((daily_ret - ret_mean) / ret_std).round(2)

        vol_ma = stock_df['Volume'].shift(1).rolling(window=60, min_periods=20).mean().replace(0, float('nan'))
        stock_df[f'{stock} volume ratio'] = (stock_df['Volume'] / vol_ma).round(2)

        # Add new column with date of previous day
        stock_df['Previous Date'] = stock_df['Date'].shift(1)

        # Remove rows with NaN from rolling calculations
        stock_df = stock_df.dropna(subset=[f'{stock} SMA 50', f'{stock} RSI', f'{stock} z_score'])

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

    @staticmethod
    def get_significant_moves(df, stock, z_threshold=2.0, require_high_volume=True, volume_threshold=1.5):
        df_sorted = df.sort_values('Date').reset_index(drop=True)
        mask = df_sorted[f'{stock} z_score'].abs() >= z_threshold
        if require_high_volume:
            mask &= df_sorted[f'{stock} volume ratio'] >= volume_threshold

        filtered = df_sorted.loc[mask].copy()
        if filtered.empty:
            return filtered

        # Group consecutive trading sessions moving in the same direction
        is_consecutive = filtered.index.to_series().diff().eq(1)
        direction = filtered[f'{stock} daily return'] >= 0
        same_direction = direction.eq(direction.shift(1))
        group_id = (~(is_consecutive & same_direction)).cumsum()

        episodes = []
        for _, group in filtered.groupby(group_id):
            cum_return = ((1 + group[f'{stock} daily return'] / 100).prod() - 1) * 100
            peak_z_idx = group[f'{stock} z_score'].abs().idxmax()

            episodes.append({
                'Date': group['Date'].iloc[0],
                'Previous Date': group['Previous Date'].iloc[0],
                'End Date': group['Date'].iloc[-1],
                'Duration': len(group),
                f'{stock} close value': group[f'{stock} close value'].iloc[0],
                f'{stock} daily return': round(cum_return, 2),
                f'{stock} z_score': group.loc[peak_z_idx, f'{stock} z_score'],
                f'{stock} volume ratio': group[f'{stock} volume ratio'].max(),
            })

        return pd.DataFrame(episodes).sort_values('Date', ascending=False).reset_index(drop=True)






