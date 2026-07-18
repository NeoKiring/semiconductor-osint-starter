# Development Roadmap — Parallel Execution Overlay

The original M0–M12 product roadmap remains valid. v1.2.0 changes how independent Tasks are executed.

- M0–M2: default 1–2 parallel lanes; schemas and architecture serialized.
- M3–M5: 2 lanes; source adapters may parallelize, Evidence schema remains serialized.
- M6 Domain Packs: up to 3 lanes by domain.
- M7 Signal Lab: up to 3 independent research lanes; shared time-series schema serialized.
- M8 AI adapters: provider adapters may parallelize; shared LLM interface serialized.
- M9 Reports: renderer/output formats may parallelize.
- M10 Verification: test families may parallelize, final gate serialized.
- M11–M12: deployment/release remains R2.
