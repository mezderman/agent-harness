# Backward-compatible re-export.
# Domain-specific registry now lives under src/app/domains/research.

from src.app.domains.research.agent_registry import (  # noqa: F401
    AGENT_SPECS,
    OUTPUT_MODELS,
    get_agent_registry,
    get_supervisor_catalog,
    get_output_model_map,
)
