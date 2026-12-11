---
name: omni-orchestrator
description: Unified Meta-Orchestrator that routes any user task across 1,000+ indexed skills on demand using the omni-skills-router MCP server or omni-skills CLI, avoiding context bloat and skill conflicts.
---

# Omni-Orchestrator

Use this skill when a task spans multiple domains, when the required skill was excluded from the initial prompt due to context budget limits, or when you want to discover and apply the best specialized `SKILL.md` dynamically.

## Workflow

1. **Route the task**:
   - Call MCP tool `omni_route_task(task="<user goal>", limit=5)` (or run `omni-skills route "<user goal>"`).
   - If you need a specific domain, filter with `omni_search_skills(query="...", domain="...")`.
2. **Load only the top 1–3 skills**:
   - Call `omni_get_skill(identifier="<skill name or id>")` (or `omni-skills show "<skill>"`) to read the exact `SKILL.md` instructions.
   - Never load dozens of unrelated skills into context at once.
3. **Execute cleanly**:
   - Follow the loaded skill's instructions.
   - If the task spans independent domains (e.g., backend API + UI audit + security review), delegate each domain to a subagent with the corresponding skill loaded.
4. **Keep the index fresh**:
   - After installing new skills or plugins, run `omni-skills index` to refresh `~/.gemini/omni-skills/index.json`.
