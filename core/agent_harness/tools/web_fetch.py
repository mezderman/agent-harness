# tools/web_fetch.py

from pydantic import BaseModel
from core.agent_harness.tools.base import ToolSpec


class WebFetchInput(BaseModel):
    url: str


class WebFetchOutput(BaseModel):
    url: str
    content: str


def run(url: str) -> dict:
    # Replace with real provider call.
    return {
        "url": url,
        "content": "Fetched page content (truncated).",
    }


TOOL_SPEC = ToolSpec(
    name="WebFetch",
    description="Fetch the content of a URL.",
    input_model=WebFetchInput,
    output_model=WebFetchOutput,
    run=run,
)
