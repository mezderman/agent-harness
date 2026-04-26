# tools/calculator.py

from pydantic import BaseModel, Field
from core.agent_harness.tools.base import ToolSpec


class CalculatorInput(BaseModel):
    operation: str
    inputs: dict = Field(default_factory=dict)


class CalculatorOutput(BaseModel):
    result: float | str
    formula: str | None = None


def run(operation: str, inputs: dict | None = None) -> dict:
    payload = inputs or {}
    if operation == "annual_license_cost":
        seats = payload.get("seats", 50)
        price_per_seat = payload.get("price_per_seat", 150)
        months = payload.get("months", 12)
        total = seats * price_per_seat * months
        return {"result": total, "formula": f"{seats} * {price_per_seat} * {months}"}
    return {"result": "calculation complete"}


TOOL_SPEC = ToolSpec(
    name="Calculator",
    description="Perform cost and budget calculations.",
    input_model=CalculatorInput,
    output_model=CalculatorOutput,
    run=run,
)
