# Stock Analyst

Stock Analyst is an interactive Streamlit dashboard for analyzing S&P 500 equities, detecting statistically unusual price moves, and identifying the news catalysts behind them using Large Language Models.

## What It Does

* **Technical & Comparative Charting:** Renders interactive Plotly charts featuring Close Price, SMA 20, SMA 50, RSI (14), and Base-100 performance comparisons across multiple tickers.
* **Anomaly Detection & Episode Grouping:** Flags statistically significant surges and drops directly on the price chart and consolidates consecutive move days into episodes inside an interactive **Significant Moves** table with configurable Z-Score sensitivity and volume filters.
* **On-Demand Historical News Retrieval:** Fetches company news from Finnhub for any selected move directly from its table row, displaying filtered results in a collapsible feed.
* **AI Catalyst Analysis (English & Spanish):** Evaluates the top filtered news alongside the price and volume metrics of an episode to generate a structured verdict, confidence rating, catalyst category, causal reasoning, and clickable supporting articles.

---

## Specifications & Design Rationale

### 1. Adaptive Anomaly Detection (`60d` Shifted Rolling Z-Score & Volume Ratio)
* **Implementation:** Moves are detected using each stock's rolling Z-Score (daily return standardized against its historical mean and standard deviation) paired with a Volume Ratio threshold (`Volume / rolling mean volume`). Both metrics use a **60-trading-day window shifted by one session** (`.shift(1).rolling(window=60, min_periods=20)`).
* **Why:** Fixed percentage thresholds fail across stocks with different volatility profiles (e.g., a 3% move is extreme for a defensive utility but routine for a high-beta tech stock). Standardizing returns via Z-Score adapts automatically to each ticker. Shifting the window by one day excludes the current session from its own baseline so extreme spikes do not dilute their own score, while a 60-day horizon keeps post-crash volatility from obscuring subsequent moves.

### 2. Multi-Stage News Filtering Pipeline
* **Implementation:** Raw articles from Finnhub pass through four stages before display or LLM analysis:
  1. **Calendar-aware windowing:** Queries 2 calendar days prior to the episode start (3 days for Monday moves to capture Friday after-hours and weekend news) through the episode end date.
  2. **Relevance scoring:** Ranks articles based on direct ticker or company name mentions in the headline, catalyst keywords (`earnings`, `guidance`, `FDA`, `upgrade`, `lawsuit`, etc.), primary financial outlets (Reuters, Bloomberg, CNBC, WSJ, etc.), and penalties for generic clickbait.
  3. **Near-duplicate filtering:** Sorts by relevance score first, then removes syndicated rewrites with normalized headline similarity $\ge 75\%$ (`difflib.SequenceMatcher`), retaining the highest-scoring version.
  4. **Day-balanced selection:** Uses round-robin sampling by date to select the top-scoring articles across every day in the window (15 for the UI feed, 25 for the AI analyzer).
* **Why:** High-coverage stocks often return 200+ articles over a 3-day window. Taking only the most recent headlines introduces recency bias—surfacing post-move commentary while missing the prior evening's catalyst—and wastes LLM context on duplicate wires or filler articles.

### 3. Provider-Agnostic Structured AI Analysis
* **Implementation:** `ai_analyzer.py` uses the OpenAI Python SDK configured via `base_url`, `api_key`, and `model` in `secrets.toml`, validating responses against a `CatalystAnalysis` **Pydantic** schema. The model receives numbered article summaries and returns 1-based article indices rather than raw URLs.
* **Why:** Using the OpenAI-compatible interface allows switching between OpenAI, Google Gemini, Groq, OpenRouter, or local Ollama models through configuration alone, without modifying application code. Enforcing a Pydantic schema keeps UI rendering predictable, avoids fabricated links by mapping indices back to verified Finnhub URLs, and explicitly allows a `"No clear catalyst"` outcome when price action is driven by broader sector or technical flows rather than company news.

### 4. Modular Architecture & Caching
* **Implementation:** Business logic is separated across dedicated modules (`api_client.py`, `data_manager.py`, `news_client.py`, `ai_analyzer.py`, and `ui_components.py`), with external API and LLM calls cached via `@st.cache_data` (24-hour TTL) and triggered only on user request.
* **Why:** Separating data processing, API clients, and UI components simplifies maintenance and testing, while on-demand execution with shared caching respects API rate limits, minimizes token usage, and makes repeated queries instantaneous.

---

## Project Structure

```text
stock_analyst/
├── main.py            # Application entry point, secrets loading, and caching layer
├── api_client.py      # S&P 500 ticker list and historical market data retrieval (yfinance)
├── data_manager.py    # Technical indicators, 60d shifted Z-Score, and move grouping
├── news_client.py     # Finnhub integration, relevance scoring, deduplication, and day balancing
├── ai_analyzer.py     # OpenAI-compatible LLM client with Pydantic output validation
├── ui_components.py   # Streamlit UI components (Plotly charts, moves table, AI & news panels)
└── requirements.txt   # Python dependencies
```

**Tech Stack:** Python · Streamlit · Pandas · Plotly · yfinance · Finnhub API · OpenAI SDK · Pydantic

---

## Local Setup

1. **Clone the repository and install dependencies:**
   ```bash
   git clone [https://github.com/](https://github.com/)<cgitdevelop>/<stock_analyzer>.git
   cd <stock_analyzer>
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Configure API credentials:**
   Create `.streamlit/secrets.toml` (excluded from version control):
   ```toml
   FINNHUB_API_KEY = "your_finnhub_api_key"

   # Compatible with OpenAI, Gemini, Groq, OpenRouter, or Ollama
   AI_API_KEY = "your_llm_api_key"
   AI_BASE_URL = "[https://api.openai.com/v1](https://api.openai.com/v1)"
   AI_MODEL = "gpt-4o-mini"
   ```
   *(Finnhub's free tier provides access to the trailing 12 months of company news.)*

3. **Run the dashboard:**
   ```bash
   streamlit run main.py
   ```