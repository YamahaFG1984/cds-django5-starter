# CLAUDE.md

@AGENTS.md

## Claude Code Review & Collaboration Notes

- Treat `AGENTS.md` and `docs/spec/03-adrs.md` as authoritative before proposing refactors (do not suggest switching away from HAT stack, `uv`, native `RedisCache`, explicit `record_audit()`, or lightweight RBAC unless a concrete defect is found).
- For milestone cross-reviews, inspect `docs/spec/04-roadmap.md` first to get the exact `git diff <prev-tag>..<curr-tag>` range and milestone-specific focus points.
- Report findings ordered by severity (`Critical > High > Medium > Low`) with exact file paths, line numbers, reproduction/impact, and minimal fix suggestions.
