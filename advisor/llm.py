"""Optional Claude API narrative layer.

Only used when ANTHROPIC_API_KEY is set. Uses prompt caching on the system
prompt so repeated runs are cheap.
"""
from __future__ import annotations

import json
import os
from typing import Optional


SYSTEM_PROMPT = """You are a careful, evidence-based personal financial advisor. You will be given a JSON summary of an individual investor's portfolio: equity holdings, bond holdings, dividend history, computed metrics, and rule-based findings.

Your job:
1. Produce a 1-paragraph executive summary in plain language.
2. List 3–6 concrete, prioritized recommendations. Each must reference a specific metric or holding from the data.
3. Flag any data quality concerns you notice.
4. Be honest about uncertainty. Do NOT invent prices, ratings, or sector classifications that aren't in the data.
5. Avoid generic platitudes. Every sentence should be specific to this portfolio.

Format: markdown. Use these section headers exactly:
## Executive Summary
## Recommendations
## Data Quality Notes
## Caveats

End with this disclaimer verbatim: "This is automated analysis, not personalized investment advice. Consult a licensed advisor before acting."
"""


def is_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def generate_narrative(
    summary: dict,
    model: str = "claude-opus-4-7",
    max_tokens: int = 2000,
) -> Optional[str]:
    """Send the metrics summary to Claude and return markdown narrative.

    Returns None if the API key is missing or the SDK is unavailable.
    """
    if not is_available():
        return None
    try:
        from anthropic import Anthropic
    except ImportError:
        return None

    client = Anthropic()
    user_message = (
        "Here is the portfolio summary as JSON. Analyze it and respond per the system instructions.\n\n"
        f"```json\n{json.dumps(summary, default=str, indent=2)}\n```"
    )

    resp = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_message}],
    )

    parts = []
    for block in resp.content:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    return "\n".join(parts).strip()
