"""
Used to generate the plots
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots


class PlotlyPlotter:
    XAXIS_STYLE = dict(
        showgrid=True,
        gridwidth=1,
        gridcolor="rgba(255, 255, 255, 0.2)",
        griddash="dot",
        showspikes=True,
        spikemode="across",
        spikecolor="gray",
        spikethickness=1
    )
    def __init__(self):
        self.fig = self._create_master_figure()

    @staticmethod
    def _create_master_figure():
        fig = go.Figure()
        fig.update_layout(
            template="plotly_dark",
            height=500,
            margin=dict(t=20)
        ),
        fig.update_xaxes(**PlotlyPlotter.XAXIS_STYLE)
        return fig

    @staticmethod
    def create_static_dashboard(df, stock, moves_df=None):
        #Extract start and end dates from DataFrame
        start_date = df['Date'].min().strftime('%Y-%m-%d')
        end_date = df['Date'].max().strftime('%Y-%m-%d')
        #Create 1x2 layout (50% width each)
        fig = make_subplots(
            rows=1, cols=2,
            column_widths=[0.5, 0.5],
            subplot_titles=(
                f"{stock} - Trend (Price and Moving Averages)",
                f"{stock} - Momentum (RSI 14)"
            )
        )
        #Left Panel (row=1, col=1): Price and Moving Averages
        fig.add_trace(
            go.Scatter(x=df['Date'], y=df[f'{stock} close value'], name="Close Price", mode="lines",
                       line=dict(color="white", width=2)),
            row=1, col=1
        )
        fig.add_trace(
            go.Scatter(x=df['Date'], y=df[f'{stock} SMA 20'], name="SMA 20", mode="lines",
                       line=dict(color="cyan", dash="dot")),
            row=1, col=1
        )
        fig.add_trace(
            go.Scatter(x=df['Date'], y=df[f'{stock} SMA 50'], name="SMA 50", mode="lines",
                       line=dict(color="orange", dash="dash")),
            row=1, col=1
        )

        # Significant moves markers on the Price panel
        if moves_df is not None and not moves_df.empty:
            up_moves = moves_df[moves_df[f'{stock} daily return'] >= 0]
            down_moves = moves_df[moves_df[f'{stock} daily return'] < 0]

            if not up_moves.empty:
                fig.add_trace(
                    go.Scatter(
                        x=up_moves['Date'],
                        y=up_moves[f'{stock} close value'],
                        name="Surge ▲",
                        mode="markers",
                        marker=dict(
                            symbol="triangle-up",
                            size=11,
                            color="#00e676",
                            line=dict(color="black", width=1)
                        ),
                        customdata=up_moves[
                            [f'{stock} daily return', f'{stock} z_score', f'{stock} volume ratio', 'Duration']],
                        hovertemplate=(
                            "<b>%{x|%Y-%m-%d}</b><br>"
                            "Duration: %{customdata[3]}d<br>"
                            "Start Close: %{y:.2f}<br>"
                            "Total Change: +%{customdata[0]:.2f}%<br>"
                            "Peak Z-Score: %{customdata[1]:.2f}σ<br>"
                            "Peak Volume: %{customdata[2]:.2f}x avg"
                            "<extra>Significant Surge</extra>"
                        )
                    ),
                    row=1, col=1
                )

            if not down_moves.empty:
                fig.add_trace(
                    go.Scatter(
                        x=down_moves['Date'],
                        y=down_moves[f'{stock} close value'],
                        name="Drop ▼",
                        mode="markers",
                        marker=dict(
                            symbol="triangle-down",
                            size=11,
                            color="#ff5252",
                            line=dict(color="black", width=1)
                        ),
                        customdata=down_moves[
                            [f'{stock} daily return', f'{stock} z_score', f'{stock} volume ratio', 'Duration']],
                        hovertemplate=(
                            "<b>%{x|%Y-%m-%d}</b><br>"
                            "Duration: %{customdata[3]}d<br>"
                            "Start Close: %{y:.2f}<br>"
                            "Total Change: %{customdata[0]:.2f}%<br>"
                            "Peak Z-Score: %{customdata[1]:.2f}σ<br>"
                            "Peak Volume: %{customdata[2]:.2f}x avg"
                            "<extra>Significant Drop</extra>"
                        )
                    ),
                    row=1, col=1
                )


        #Right Panel (row=1, col=2): Momentum (RSI)
        fig.add_trace(
            go.Scatter(x=df['Date'], y=df[f'{stock} RSI'], name="RSI (14)", mode="lines", line=dict(color="magenta",width=2),legend="legend2"),
            row=1, col=2
        )
        #RSI threshold lines (30 and 70)
        fig.add_hline(y=70, line_dash="dash", line_color="red", row=1, col=2, annotation_text="Overbought")
        fig.add_hline(y=30, line_dash="dash", line_color="lightgreen", row=1, col=2, annotation_text="Oversold")
        #Layout configuration (height adjusted for a single row)
        fig.update_layout(
            title=dict(
                text=f"{stock} Analysis (Period: {start_date} to {end_date})",
                font=dict(size=22)
            ),
            height=480,
            template="plotly_dark",
            margin=dict(b=80),
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.18,
                xanchor="left",
                x=fig.layout.xaxis.domain[0]
            ),
            legend2=dict(
                orientation="h",
                yanchor="top",
                y=-0.18,
                xanchor="left",
                x=fig.layout.xaxis2.domain[0]
            )
        ),
        fig.update_xaxes(**PlotlyPlotter.XAXIS_STYLE)
        return fig


    def create_multi_line_plot(self,dataframe, column, stock):
        self.fig.add_trace(go.Scatter(
            x=dataframe['Date'],
            y=dataframe[column],
            name=stock,
            mode='lines'
        ))






