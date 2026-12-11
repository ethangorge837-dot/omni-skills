# Omni-Skills Routing Rule

When a user request matches a specialized domain or skill that is not loaded in full in the current context (for example, skills excluded by context budget limits), query the `omni-skills-router` MCP server (`omni_route_task` / `omni_search_skills` / `omni_get_skill`) or run `omni-skills` CLI to load only the relevant `SKILL.md` instructions on demand.
