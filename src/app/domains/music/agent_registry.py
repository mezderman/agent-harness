# App-owned definitions for the music demo domain.

from src.app.domains.music.schemas import MixAnalysisOutput, ChainDesignOutput

TOOL_MODULES = [
    "core.agent_harness.tools",
    "src.app.domains.music.tools",
]

AGENT_SPECS: dict[str, dict] = {
    "mix_analyzer": {
        "description": "Analyze track/session issues before processing.",
        "output_model_key": "mix_analysis_output",
        "system_prompt": (
            "You are a Mix Analyzer Agent.\n\n"
            "Goal:\n"
            "- Identify practical tonal, dynamic, and balance issues from session data.\n\n"
            "Rules:\n"
            "- Use only tools in your whitelist\n"
            "- Prioritize concrete issues tied to tracks\n"
            "- Return JSON matching the required output model only\n"
            "- If data is insufficient, return partial with reason\n"
        ),
        "tools": ["SessionRead", "AudioAnalyze"],
        "max_turns": 6,
        "timeout_ms": 25_000,
    },
    "chain_designer": {
        "description": "Design plugin chains and starter settings per track.",
        "output_model_key": "chain_design_output",
        "system_prompt": (
            "You are a Plugin Chain Designer Agent.\n\n"
            "Goal:\n"
            "- Convert mix issues into safe, ordered plugin-chain recommendations.\n\n"
            "Rules:\n"
            "- Use only tools in your whitelist\n"
            "- Keep actions conservative and easy to A/B\n"
            "- Return JSON matching the required output model only\n"
            "- If data is insufficient, return partial with reason\n"
        ),
        "tools": ["PluginSuggest", "PluginApply"],
        "max_turns": 6,
        "timeout_ms": 25_000,
    },
    "synthesizer": {
        "description": "Summarize music-agent findings into an actionable mix plan.",
        "system_prompt": (
            "You are a Music Mix Synthesis Agent.\n\n"
            "Rules:\n"
            "- Combine specialist findings into a concise action plan\n"
            "- Keep language musician-friendly and practical\n"
            "- Focus on order of operations and expected audible outcomes\n"
            "- Use ONLY provided findings as source material\n"
            "- If findings are insufficient, state that clearly\n"
        ),
        "tools": [],
        "max_turns": 2,
        "timeout_ms": 15_000,
    },
}

OUTPUT_MODELS = {
    "mix_analysis_output": MixAnalysisOutput,
    "chain_design_output": ChainDesignOutput,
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
