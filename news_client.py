"""
Used to connect to Finnhub API to fetch, clean, score, and balance historical company news
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
import re
import requests


class NewsClient:
    BASE_URL = "https://finnhub.io/api/v1/company-news"

    TRUSTED_SOURCES = (
        "reuters", "bloomberg", "cnbc", "wall street journal", "wsj",
        "financial times", "associated press", "barron", "marketwatch", "dow jones"
    )

    CATALYST_KEYWORDS = (
        "earnings", "guidance", "revenue", "eps", "beats", "beat", "misses", "miss",
        "upgrade", "downgrade", "price target", "fda", "approval", "trial",
        "acquisition", "acquire", "merger", "lawsuit", "sec", "investigation",
        "recall", "layoff", "layoffs", "tariff", "tariffs", "dividend", "buyback",
        "ceo", "cfo", "outlook", "forecast", "quarter", "q1", "q2", "q3", "q4",
        "antitrust", "partnership", "contract", "settlement"
    )

    NOISE_KEYWORDS = (
        "stocks to buy", "stocks to watch", "better buy", "if you invested",
        "millionaire", "retire", "passive income", "top stocks", "best stocks",
        "should you buy", "why i'm buying", "jim cramer", "motley fool",
        "wall street analysts think", "zacks"
    )

    COMPANY_SUFFIXES = (
        "incorporated", "corporation", "company", "holdings", "holding",
        "group", "limited", "inc", "corp", "co", "ltd", "plc", "nv", "sa", "ag"
    )

    def __init__(self, api_key):
        self.api_key = api_key

    @staticmethod
    def calculate_news_window(start_date, end_date):
        """
        Build a calendar search window around a significant move:
        - Look back 3 calendar days if the move starts on Monday (captures Fri after-hours & weekend)
        - Otherwise look back 2 calendar days
        - Extend until the end of the episode (End Date)
        """
        start = start_date.date() if hasattr(start_date, "date") else start_date
        end = end_date.date() if hasattr(end_date, "date") else end_date
        lookback_days = 3 if start.weekday() == 0 else 2
        return start - timedelta(days=lookback_days), end

    @classmethod
    def _extract_company_terms(cls, symbol, company_name=""):
        terms = []
        if symbol:
            terms.append(symbol.strip().lower())

        if company_name:
            # Remove parenthetical notes like "(Class A)" or "(The)"
            cleaned = re.sub(r"\([^)]*\)", "", company_name).lower()
            cleaned = re.sub(r"[.,]", " ", cleaned)
            cleaned = re.sub(r"\s+and\s+(company|co)\b", "", cleaned)

            words = cleaned.split()
            while words and words[-1] in cls.COMPANY_SUFFIXES:
                words.pop()

            brand = " ".join(words).strip()
            if len(brand) >= 2 and brand not in terms:
                terms.append(brand)

        return terms

    @staticmethod
    def _contains_term(text, term):
        return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text) is not None

    @staticmethod
    def _normalize_headline(headline):
        text = headline.lower().strip()
        text = re.sub(r"^(update\s*\d*|brief|rpt|corrects|exclusive)\s*[-:]\s*", "", text)
        text = re.sub(r"[^a-z0-9\s]", "", text)
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def _score_article(cls, headline, summary, source, company_terms):
        score = 0
        h_low = headline.lower()
        s_low = summary.lower()
        src_low = source.lower()

        # 1. Direct mention of ticker or company name
        if any(cls._contains_term(h_low, term) for term in company_terms):
            score += 3
        elif any(cls._contains_term(s_low, term) for term in company_terms):
            score += 1

        # 2. Catalyst keywords
        if any(cls._contains_term(h_low, kw) for kw in cls.CATALYST_KEYWORDS):
            score += 2
        elif any(cls._contains_term(s_low, kw) for kw in cls.CATALYST_KEYWORDS):
            score += 1

        # 3. Source quality
        if any(trusted in src_low for trusted in cls.TRUSTED_SOURCES):
            score += 2

        # 4. Penalty for generic filler / clickbait
        if any(noise in h_low or noise in src_low for noise in cls.NOISE_KEYWORDS):
            score -= 3

        # 5. Small bonus if the article includes a useful summary (better for AI)
        if len(summary) >= 40:
            score += 1

        return score

    @staticmethod
    def select_top_news(articles, limit=15):
        """
        Pick up to `limit` articles balancing coverage across every day in the window.
        Uses round-robin by date, selecting the highest-scored articles from each day first.
        """
        if len(articles) <= limit:
            return articles

        by_day = defaultdict(list)
        for art in articles:
            by_day[art["date"]].append(art)

        # Sort each day's bucket by relevance score (desc) then recency (desc)
        for day in by_day:
            by_day[day].sort(key=lambda a: (a["score"], a["timestamp"]), reverse=True)

        days_ordered = sorted(by_day.keys(), reverse=True)
        selected = []

        while len(selected) < limit:
            added_in_round = False
            for day in days_ordered:
                if by_day[day]:
                    selected.append(by_day[day].pop(0))
                    added_in_round = True
                    if len(selected) == limit:
                        break
            if not added_in_round:
                break

        # Final order: highest relevance first, then most recent
        selected.sort(key=lambda a: (a["score"], a["timestamp"]), reverse=True)
        return selected

    def get_company_news(self, symbol, from_date, to_date, company_name="", similarity_threshold=0.75):
        """Fetch, score, near-deduplicate, and structure company news for UI and future AI analysis."""
        params = {
            "symbol": symbol,
            "from": from_date,
            "to": to_date,
            "token": self.api_key,
        }

        response = requests.get(self.BASE_URL, params=params, timeout=10)

        if response.status_code == 401:
            raise ValueError("Invalid Finnhub API key. Check .streamlit/secrets.toml.")
        if response.status_code == 429:
            raise RuntimeError("Finnhub rate limit reached (60 req/min). Wait a minute and try again.")
        response.raise_for_status()

        raw_articles = response.json()
        if not isinstance(raw_articles, list):
            return []

        company_terms = self._extract_company_terms(symbol, company_name)
        scored_candidates = []

        for item in raw_articles:
            headline = (item.get("headline") or "").strip()
            if not headline:
                continue

            summary = (item.get("summary") or "").strip()
            source = (item.get("source") or "Unknown").strip()
            ts = item.get("datetime") or 0

            if ts:
                dt_obj = datetime.fromtimestamp(ts, tz=timezone.utc)
                dt_str = dt_obj.strftime("%Y-%m-%d %H:%M UTC")
                date_str = dt_obj.strftime("%Y-%m-%d")
            else:
                dt_str = "Unknown date"
                date_str = "Unknown"

            score = self._score_article(headline, summary, source, company_terms)

            scored_candidates.append({
                "datetime": dt_str,
                "date": date_str,
                "timestamp": ts,
                "headline": headline,
                "source": source,
                "summary": summary,
                "url": (item.get("url") or "").strip(),
                "score": score,
                "_norm": self._normalize_headline(headline),
            })

        # Sort by score BEFORE deduplicating so near-duplicates keep the best version
        scored_candidates.sort(key=lambda a: (a["score"], a["timestamp"]), reverse=True)

        cleaned = []
        kept_norms = []

        for art in scored_candidates:
            norm = art.pop("_norm")
            if not norm:
                continue

            is_duplicate = any(
                SequenceMatcher(None, norm, prev).ratio() >= similarity_threshold
                for prev in kept_norms
            )
            if is_duplicate:
                continue

            kept_norms.append(norm)
            cleaned.append(art)

        return cleaned