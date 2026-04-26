# Agent Harness

A lightweight multi-agent harness built around OpenAI and PydanticAI for structured, validated task execution.

This project separates reusable harness runtime code from app-specific agent definitions, so you can evolve domain behavior without rewriting the orchestration layer.

## Core Idea

The harness takes a user request and processes it through specialized stages:

- A supervisor plans the work and breaks it into sub-tasks.
- An orchestrator executes that plan in parallel or sequence.
- Specialized sub-agents run in isolated workspaces with restricted tool access.
- A synthesizer combines validated sub-agent outputs into one final answer.

The design emphasizes typed outputs, isolation, observability, and predictable execution over ad-hoc agent behavior.

## Architecture

The system is split into two top-level areas:

- `core/agent_harness`: reusable runtime framework.
- `src/app`: application-specific configuration, schemas, and wiring.

This boundary keeps the harness generic while letting each app own prompts, agent catalog, and output models.

## Main Components

- **Supervisor (LLM)**  
  Interprets the user request and emits a structured task plan (strategy + task list + per-task context).

- **Orchestrator (Python)**  
  Owns execution flow, task scheduling, lifecycle transitions, and synthesis orchestration.

- **Core Synthesizer (fallback)**  
  Provides deterministic merge behavior when no app-level synthesizer is injected.

- **Sub-Agent (LLM worker)**  
  Executes one scoped task with only allowed tools and a typed output model.

- **Task Manager (Python)**  
  Tracks task state and finish reasons (`complete`, `stopped`, `max_steps`, `error`).

- **Tool Registry (Python plugin layer)**  
  Auto-discovers tools, validates tool input/output, and enforces workspace boundaries.

- **App Registry (`src/app/agent_registry.py`)**  
  Declares agent roles, prompts, tool whitelists, limits, and output model keys.

- **App Synthesizer (optional override)**  
  Lets each project provide custom LLM synthesis style and response policy.

## Execution Flow

1. User request enters the app entry point.
2. Supervisor returns a plan with tasks and context.
3. Orchestrator creates and runs tasks.
4. Each task instantiates a sub-agent with app-provided config.
5. Sub-agent runs tools and returns validated structured output.
6. Orchestrator synthesizes successful results.
7. If an app synthesizer is provided, it is used; otherwise core fallback synthesis is used.

If no valid specialist results exist, synthesis returns a reliability-safe fallback instead of guessing.

## Workspace and Memory Model

Each sub-agent runs in an isolated folder under `.agent_workspace`.

Within each workspace:

- `input/` stores task packets.
- `output/` stores final artifacts such as `result.json`.
- `scratch/` is temporary working space.
- `memory.md` is an index of prior entries.
- `memory_pages/` stores per-run memory pages with links to artifacts.

On each task, sub-agents read indexed memory first and decide what is relevant to include.

## Tooling Model

Tools are implemented as individual modules with typed input/output contracts.  
Runtime behavior includes:

- tool auto-discovery,
- centralized execution,
- schema validation,
- access-policy checks for workspace safety.

This enables easy extension while keeping execution controlled and auditable.

## Design Principles

- **Separation of concerns**: core runtime vs app behavior.
- **Structured outputs**: Pydantic models for consistency and validation.
- **Isolation by default**: per-agent workspace and tool sandboxing.
- **Deterministic lifecycle**: explicit states and finish reasons.
- **Composable extensibility**: add agents/tools without editing core logic.

## Current App Roles

The default app demonstrates three roles:

- **Research**: collects factual findings via web search.
- **Analyst**: transforms findings into structured assessments.
- **Synthesizer**: produces executive-readable final response from validated outputs only.

## Configuration Summary

Environment configuration is intentionally minimal:

- `OPENAI_API_KEY` for model access.
- `TAVILY_API_KEY` for real web search.

Startup can optionally clear `.agent_workspace` sessions to enforce clean runs.

## Why This Harness

Use this project when you want multi-agent behavior with strict schema validation, clear boundaries, and production-oriented control over execution flow—without a heavy orchestration framework.
