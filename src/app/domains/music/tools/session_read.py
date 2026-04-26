# music/tools/session_read.py

from pydantic import BaseModel, Field
from core.agent_harness.tools.base import ToolSpec


class SessionReadInput(BaseModel):
    section: str = "full"
    include_plugins: bool = True


class SessionTrack(BaseModel):
    name: str
    kind: str
    plugins: list[str] = Field(default_factory=list)


class SessionReadOutput(BaseModel):
    session_name: str
    bpm: int
    key: str | None = None
    tracks: list[SessionTrack] = Field(default_factory=list)


def run(section: str = "full", include_plugins: bool = True) -> dict:
    base_tracks = [
        {"name": "Lead Vocal", "kind": "audio", "plugins": ["EQ", "Compressor", "De-esser"]},
        {"name": "Kick", "kind": "audio", "plugins": ["EQ", "Transient Shaper"]},
        {"name": "Bass", "kind": "audio", "plugins": ["EQ", "Compressor"]},
    ]
    if not include_plugins:
        for track in base_tracks:
            track["plugins"] = []
    return {
        "session_name": f"Demo Session ({section})",
        "bpm": 120,
        "key": "A minor",
        "tracks": base_tracks,
    }


TOOL_SPEC = ToolSpec(
    name="SessionRead",
    description="Read DAW session structure, tracks, and inserts.",
    input_model=SessionReadInput,
    output_model=SessionReadOutput,
    run=run,
)
