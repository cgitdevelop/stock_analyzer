"""
Used to analyze potential news catalysts behind significant stock moves
using any OpenAI-compatible LLM provider (Gemini, Groq, OpenRouter, Ollama, OpenAI).
"""

import re
from typing import Literal
from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError, field_validator


class CatalystAnalysis(BaseModel):
    verdict: str = Field(
        description="One-line verdict explaining whether the news explains the move"
    )
    confidence: Literal["High", "Medium", "Low", "No clear catalyst"] = Field(
        description="Confidence that the provided articles drove the stock move"
    )
    catalyst_type: str = Field(
        description="Short category (Earnings, Analyst Rating, Regulation/FDA, Product, Macro, M&A, Legal, Sector, Unknown)"
    )
    summary: str = Field(
        description="2-3 sentence executive summary"
    )
    causal_explanation: str = Field(
        description="Explanation connecting (or ruling out) article timing and sentiment vs. the price move"
    )
    key_article_ids: list[int] = Field(
        default_factory=list,
        description="1-based indices of supporting articles from the provided list; empty if no clear catalyst"
    )

    @field_validator("confidence", mode="before")
    @classmethod
    def normalize_confidence(cls, value):
        if not isinstance(value, str):
            return "No clear catalyst"
        confidence_options = {
            "high":"High",
            "alta": "High",
            "medium": "Medium",
            "media": "Medium",
            "low": "Low",
            "baja": "Low"
        }
        v = value.strip().lower()
        return confidence_options.get(v,"No clear catalyst")

class AIAnalyzer:
    def __init__(self, api_key, base_url, model):
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    @staticmethod
    def _extract_json(raw_text):
        """Strip Markdown code fences or extra prose if a model wraps the JSON."""
        text = (raw_text or "").strip()
        fenced = re.search(
            r"```(?:json)?\s*(\{.*?\})\s*```",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        )
        if fenced:
            return fenced.group(1)
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start:end + 1]
        return text

    @staticmethod
    def _format_articles(articles):
        lines = []
        for idx, art in enumerate(articles, start=1):
            summary = (art.get("summary") or "").strip()
            if len(summary) > 350:
                summary = summary[:347] + "..."
            lines.append(
                f"[{idx}] {art['datetime']} | {art['source']} | {art['headline']}\n"
                f"    Summary: {summary or 'N/A'}"
            )
        return "\n".join(lines)

    def analyze_move(self, symbol, company_name, move_info, articles, language="English"):
        """Analyze whether the provided news explains a significant move. Returns a plain dict."""
        company_label = f"{company_name} ({symbol})" if company_name else symbol
        sign = "+" if move_info["total_return_pct"] >= 0 else ""

        system_prompt = (
            "You are a senior equity research analyst investigating unusual stock price moves.\n"
            "Analyze ONLY the provided market data and news articles. Do NOT invent facts, numbers, "
            "or external events that are not in the articles.\n"
            "Pay special attention to timing: after-hours news on the day before, pre-market news, "
            "or weekend news can drive the move on Start Date; later articles may be post-move reactions.\n"
            "If none of the articles plausibly explain the move (e.g. generic filler, wrong direction, "
            "or unrelated topics), explicitly set confidence to 'No clear catalyst' and leave "
            "key_article_ids empty.\n\n"
            f"LANGUAGE RULE: Write 'verdict', 'catalyst_type', 'summary', and 'causal_explanation' "
            f"in {language}. Keep 'confidence' strictly as one of: "
            "'High', 'Medium', 'Low', or 'No clear catalyst'.\n\n"
            "Respond ONLY with a valid JSON object matching this exact schema:\n"
            "{\n"
            '  "verdict": "string",\n'
            '  "confidence": "High" | "Medium" | "Low" | "No clear catalyst",\n'
            '  "catalyst_type": "string",\n'
            '  "summary": "string",\n'
            '  "causal_explanation": "string",\n'
            '  "key_article_ids": [1, 3]\n'
            "}"
        )

        user_prompt = (
            f"Stock: {company_label}\n"
            f"Move episode: {move_info['start_date']} to {move_info['end_date']} "
            f"({move_info['duration_days']} trading day(s))\n"
            f"Start Close: {move_info['start_close']:.2f}\n"
            f"Total Change: {sign}{move_info['total_return_pct']:.2f}%\n"
            f"Peak Z-Score: {move_info['peak_z_score']:.2f}\n"
            f"Peak Volume Ratio: {move_info['peak_volume_ratio']:.2f}x (vs 60d avg)\n"
            f"News Window: {move_info['news_window_from']} to {move_info['news_window_to']}\n\n"
            f"Articles ({len(articles)}):\n"
            f"{self._format_articles(articles)}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.2,
                response_format={"type": "json_object"},
            )
        except Exception as e:
            # Some OpenAI-compatible free models reject the response_format parameter
            err_text = str(e).lower()
            if "response_format" in err_text or "json_object" in err_text:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.2,
                )
            else:
                raise

        raw_content = response.choices[0].message.content
        if not raw_content:
            raise ValueError(f"Model '{self.model}' returned an empty response.")

        json_text = self._extract_json(raw_content)

        try:
            result = CatalystAnalysis.model_validate_json(json_text)
        except ValidationError as e:
            raise ValueError(
                f"Model '{self.model}' did not return valid JSON matching the expected schema: {e}"
            ) from e

        # Keep only valid, unique 1-based article indices
        result.key_article_ids = [
            idx for idx in dict.fromkeys(result.key_article_ids)
            if isinstance(idx, int) and 1 <= idx <= len(articles)
        ]

        return result.model_dump()