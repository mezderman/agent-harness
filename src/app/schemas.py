# Backward-compatible re-export.
# Domain-specific schemas now live under src/app/domains/research.

from src.app.domains.research.schemas import (  # noqa: F401
    ResearchFinding,
    ResearchOutput,
    AnalystItem,
    AnalystOutput,
)
