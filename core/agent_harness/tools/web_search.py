# tools/web_search.py

import os
import httpx
from pydantic import BaseModel
from core.agent_harness.tools.base import ToolSpec


class WebSearchInput(BaseModel):
    query: str


class WebSearchOutput(BaseModel):
    results: list[dict]


def run(query: str) -> dict:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise RuntimeError("Missing TAVILY_API_KEY. Add it to your .env file.")

    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": "basic",
        "max_results": 5,
    }
    try:
        response = httpx.post(
            "https://api.tavily.com/search",
            json=payload,
            timeout=12,
        )
        response.raise_for_status()
        raw_results = response.json().get("results", [])
    except Exception as exc:
        raise RuntimeError(f"WebSearch provider call failed: {exc}") from exc

    cleaned_results = [
        {
            "title": item.get("title"),
            "url": item.get("url"),
            "content": item.get("content") or "",
        }
        for item in raw_results
    ]
    return {"results": cleaned_results}


TOOL_SPEC = ToolSpec(
    name="WebSearch",
    description="Search the web for current information.",
    input_model=WebSearchInput,
    output_model=WebSearchOutput,
    run=run,
)
