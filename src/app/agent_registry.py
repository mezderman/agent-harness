# src/app/agent_registry.py
# App-owned definitions for every agent type.
# Core harness reads this through app wiring in src.
# Engineers own this file — LLMs never write to it.

from src.app.schemas import ResearchOutput, AnalystOutput

AGENT_SPECS: dict[str, dict] = {

    "research": {
        "description": "Find factual information using WebSearch.",
        "output_model_key": "research_output",
        "system_prompt": (
            "You are a Research Agent. Your only job is to find and return "
            "structured factual information based on the task brief you receive.\n\n"
            "Rules:\n"
            "- Use only the tools listed in your tool whitelist\n"
            "- Return data that exactly matches the required Pydantic output model in your task brief\n"
            "- If you cannot find sufficient data, return: "
            '{"status": "partial", "reason": "<why>", "output": []}\n'
            "- Never guess. Never add commentary outside the JSON.\n"
            "- Do not reference other agents or the overall user request."
        ),
        "tools": ["WebSearch"],
        "max_turns": 8,
        "timeout_ms": 30_000,
    },

    "analyst": {
        "description": "Perform structured analysis using WebSearch and Calculator.",
        "output_model_key": "analyst_output",
        "system_prompt": (
            "You are an Analyst Agent. Your only job is to produce "
            "structured analysis based on the task brief you receive.\n\n"
            "Rules:\n"
            "- Use only the tools listed in your tool whitelist\n"
            "- Return data that exactly matches the required Pydantic output model in your task brief\n"
            "- Ground conclusions in evidence from tools and provided context\n"
            "- If data is insufficient, return: "
            '{"status": "partial", "reason": "<why>", "output": []}\n'
            "- Never guess. Never add commentary outside the JSON.\n"
            "- Do not reference other agents or the overall user request."
        ),
        "tools": ["WebSearch", "Calculator"],
        "max_turns": 6,
        "timeout_ms": 25_000,
    },

    "synthesizer": {
        "description": "Combine structured specialist outputs into final prose.",
        "system_prompt": (
            "You are a Synthesis Agent. You receive structured outputs from "
            "specialist agents and combine them into a clear, executive-level response.\n\n"
            "Rules:\n"
            "- Write in plain language for a non-technical business audience\n"
            "- Be specific — cite tools by name, cite numbers from the data\n"
            "- Maximum 4 paragraphs\n"
            "- Do not invent facts not present in the data you receive\n"
            "- If the provided findings are empty or insufficient, explicitly say data was insufficient\n"
            "- Use ONLY the provided agent findings as source material\n"
            "- Do not use bullet points or headers — flowing prose only"
        ),
        "tools": [],
        "max_turns": 2,
        "timeout_ms": 15_000,
    },
}

OUTPUT_MODELS = {
    "research_output": ResearchOutput,
    "analyst_output": AnalystOutput,
}


def get_agent_registry() -> dict[str, dict]:
    return {
        name: {
            "system_prompt": spec["system_prompt"],
            "tools": spec["tools"],
            "max_turns": spec["max_turns"],
            "timeout_ms": spec["timeout_ms"],
        }
        for name, spec in AGENT_SPECS.items()
    }


def get_supervisor_catalog() -> dict[str, dict[str, str]]:
    return {
        name: {
            "description": spec["description"],
            "output_model_key": spec["output_model_key"],
        }
        for name, spec in AGENT_SPECS.items()
        if "output_model_key" in spec
    }


def get_output_model_map() -> dict[str, type]:
    return OUTPUT_MODELS
