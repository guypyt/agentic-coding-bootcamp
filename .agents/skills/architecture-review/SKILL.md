---
name: architecture-review
description: Review an existing codebase's architecture and recommend improvements that fit its actual constraints. Use for architecture assessments and design trade-off reviews.
---

# Architecture Review

Keep the review read-only. Do not edit application files or run commands that change project state.

1. Read project instructions and documentation, then inspect entry points, modules, and relevant tests. Trace key execution and data flows to identify the architectural style, module responsibilities, and dependencies.
2. Evaluate cohesion within modules and coupling across boundaries. Identify unnecessary complexity and risks to maintainability or scalability using documented requirements and observed behavior. State any assumptions and evidence gaps.
3. Recommend the simplest design that meets the project's needs. Preserve effective boundaries and keep proposed changes proportional to project size. Consider microservices only when demonstrated requirements justify the operational cost. Explain the benefits, costs, and trade-offs of each significant recommendation.

## Report

- **Current Architecture** — Summarize the style, responsibilities, and main flows.
- **Strengths** — Identify design choices worth preserving.
- **Findings with file references** — Cite repository paths and line numbers where available. Report only findings supported by inspected evidence.
- **Risks and Severity** — Rate each substantiated risk as low, medium, or high and explain its likelihood and impact.
- **Recommended Improvements** — Prioritize concrete changes by impact and effort. Say when the current design is sufficient.
- **Trade-offs** — Explain what each significant change improves and what it costs under current constraints.
