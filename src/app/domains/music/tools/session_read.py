# music/tools/session_read.py

import json
import shutil
from pathlib import Path
from pydantic import BaseModel, Field
from core.agent_harness.tools.base import ToolSpec


class SessionReadInput(BaseModel):
    path: str | None = None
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


def _default_sample_path() -> Path:
    # .../src/app/domains/music/tools/session_read.py -> .../src/app/domains/music/samples/session_sample.json
    return Path(__file__).resolve().parent.parent / "samples" / "session_sample.json"


def _prepare_workspace_session_path(raw_path: Path, sample_path: Path) -> Path:
    # If caller passes a directory (common for workspace input_dir), write/read input/session.json.
    target = raw_path / "session.json" if raw_path.is_dir() else raw_path

    # If file doesn't exist yet, seed it from sample for reproducible local input.
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sample_path, target)
    return target


def run(path: str | None = None, section: str = "full", include_plugins: bool = True) -> dict:
    default_path = _default_sample_path().resolve()
    session_path = default_path
    if path:
        candidate = Path(path).expanduser().resolve()
        # If a workspace path is provided, materialize input/session.json and read from it.
        if candidate.exists():
            target = _prepare_workspace_session_path(candidate, default_path)
            if target.suffix.lower() == ".json":
                session_path = target
        # For explicit file paths that don't exist yet, create from sample if .json target.
        elif candidate.suffix.lower() == ".json":
            target = _prepare_workspace_session_path(candidate, default_path)
            session_path = target

    try:
        raw = json.loads(session_path.read_text(encoding="utf-8"))
    except Exception as exc:
        # If candidate fails to parse, retry with bundled sample before failing.
        if session_path != default_path:
            try:
                raw = json.loads(default_path.read_text(encoding="utf-8"))
                session_path = default_path
            except Exception as fallback_exc:
                raise RuntimeError(
                    f"Failed to parse session JSON at {session_path}: {exc}; "
                    f"fallback sample also failed: {fallback_exc}"
                ) from fallback_exc
        else:
            raise RuntimeError(f"Failed to parse session JSON at {session_path}: {exc}") from exc

    tracks = []
    for track in raw.get("tracks", []):
        plugin_items = track.get("plugins", [])
        plugins = []
        for item in plugin_items:
            if isinstance(item, str):
                plugins.append(item)
            elif isinstance(item, dict):
                plugins.append(str(item.get("name", "UnknownPlugin")))
        tracks.append(
            {
                "name": str(track.get("name", "Unnamed Track")),
                "kind": str(track.get("kind", "audio")),
                "plugins": plugins if include_plugins else [],
            }
        )

    return {
        "session_name": str(raw.get("session_name", f"Session ({section})")),
        "bpm": int(raw.get("bpm", 120)),
        "key": raw.get("key"),
        "tracks": tracks,
    }


TOOL_SPEC = ToolSpec(
    name="SessionRead",
    description="Read DAW session structure, tracks, and inserts.",
    input_model=SessionReadInput,
    output_model=SessionReadOutput,
    run=run,
)
