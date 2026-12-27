# 3dagent

Claude Code skills that design, slice and print 3D models on a Bambu Lab P1S (+ AMS) over the LAN.

- Skills: `.claude/skills/3d-print` (orchestrator), `3d-design`, `3d-slice`, `3d-printer`.
- Plan, findings and decisions: `specs/3d-print-agent-plan.md` (keep it updated with non-obvious learnings).
- Secrets live in `.env` (gitignored, template in `.env.example`). Never echo or commit them.
- **Never start a print without explicit user approval for that exact job** (see `3d-printer` safety rules).
- Python scripts are `uv run --script` with inline dependencies; no virtualenv needed.
