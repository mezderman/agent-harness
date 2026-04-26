# music/tools/plugin_suggest.py

from pydantic import BaseModel, Field
from core.agent_harness.tools.base import ToolSpec


class PluginSuggestInput(BaseModel):
    track_name: str
    goal: str
    issues: list[str] | None = None


class PluginMove(BaseModel):
    plugin: str
    action: str
    starter_setting: str


class PluginSuggestOutput(BaseModel):
    track_name: str
    chain: list[PluginMove] = Field(default_factory=list)
    rationale: str


def run(track_name: str, goal: str, issues: list[str] | None = None) -> dict:
    issue_list = issues or []
    chain = [
        {
            "plugin": "EQ",
            "action": "Cut 250Hz by ~2dB; HPF around 80Hz",
            "starter_setting": "Q=1.2, dynamic off",
        },
        {
            "plugin": "Compressor",
            "action": "Gentle leveling compression",
            "starter_setting": "Ratio 3:1, attack 20ms, release 80ms",
        },
    ]
    if any("sibilance" in i.lower() for i in issue_list):
        chain.append(
            {
                "plugin": "De-esser",
                "action": "Control harsh sibilance band",
                "starter_setting": "Center 7.5kHz, medium depth",
            }
        )

    return {
        "track_name": track_name,
        "chain": chain,
        "rationale": f"Designed for goal '{goal}' using detected issues.",
    }


TOOL_SPEC = ToolSpec(
    name="PluginSuggest",
    description="Suggest a plugin chain and starter settings per track.",
    input_model=PluginSuggestInput,
    output_model=PluginSuggestOutput,
    run=run,
)
