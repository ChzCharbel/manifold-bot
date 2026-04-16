import os
import json
import requests

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = """You are a calibrated prediction market analyst.
Your job is to estimate the probability that a given event will resolve YES.

Rules:
- Be calibrated: if you're uncertain, stay near 0.5
- Output ONLY a JSON object, no markdown, no preamble
- Format: {"probability": 0.XX, "confidence": "low|medium|high", "reasoning": "brief explanation"}
- probability must be between 0.05 and 0.95
- If you truly cannot assess, return {"probability": null, "confidence": "low", "reasoning": "insufficient info"}
"""

def estimate_probability(question, market_prob, close_time=None):
    """
    Use Claude Haiku to estimate probability.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")

    user_prompt = f"""Prediction market question: "{question}"
Current market probability: {market_prob:.0%}
{"Closes: " + close_time if close_time else ""}

Based on your knowledge, estimate the true probability this resolves YES.
Return ONLY the JSON object."""

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    payload = {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 200,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": user_prompt}],
    }

    try:
        r = requests.post(ANTHROPIC_URL, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        data = r.json()

        text = data["content"][0]["text"].strip()
        text = text.replace("```json", "").replace("```", "").strip()

        return json.loads(text)

    except json.JSONDecodeError:
        return {"probability": None, "confidence": "low", "reasoning": "parse error"}
    except Exception as e:
        return {"probability": None, "confidence": "low", "reasoning": str(e)}