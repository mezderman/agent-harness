# music/tools/audio_analyze.py

from pydantic import BaseModel
from core.agent_harness.tools.base import ToolSpec


class AudioAnalyzeInput(BaseModel):
    track_name: str


class AudioAnalyzeOutput(BaseModel):
    track_name: str
    issues: list[str]
    lufs_short_term: float
    peak_db: float


def run(track_name: str) -> dict:
    lowered = track_name.lower()
    if "vocal" in lowered:
        issues = [
            "Low-mid buildup around 250Hz",
            "Sibilance peaks around 7k-9kHz",
            "Level inconsistent between phrases",
        ]
        return {
            "track_name": track_name,
            "issues": issues,
            "lufs_short_term": -18.4,
            "peak_db": -3.1,
        }

    return {
        "track_name": track_name,
        "issues": ["Mild dynamic imbalance"],
        "lufs_short_term": -16.8,
        "peak_db": -4.5,
    }


TOOL_SPEC = ToolSpec(
    name="AudioAnalyze",
    description="Analyze a track for common tonal and dynamic issues.",
    input_model=AudioAnalyzeInput,
    output_model=AudioAnalyzeOutput,
    run=run,
)
