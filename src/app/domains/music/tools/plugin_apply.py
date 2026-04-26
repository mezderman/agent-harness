# music/tools/plugin_apply.py

from pydantic import BaseModel, Field
from core.agent_harness.tools.base import ToolSpec


class PluginApplyInput(BaseModel):
    track_name: str
    chain: list[dict] = Field(default_factory=list)
    dry_run: bool = True


class PluginApplyOutput(BaseModel):
    track_name: str
    applied: bool
    dry_run: bool
    operations: list[str] = Field(default_factory=list)


def run(track_name: str, chain: list[dict] | None = None, dry_run: bool = True) -> dict:
    ops = []
    for step in (chain or []):
        plugin = step.get("plugin", "UnknownPlugin")
        action = step.get("action", "No action specified")
        ops.append(f"{plugin}: {action}")
    return {
        "track_name": track_name,
        "applied": not dry_run,
        "dry_run": dry_run,
        "operations": ops,
    }


TOOL_SPEC = ToolSpec(
    name="PluginApply",
    description="Apply or simulate plugin chain operations on a track.",
    input_model=PluginApplyInput,
    output_model=PluginApplyOutput,
    run=run,
)
