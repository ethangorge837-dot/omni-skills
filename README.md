# Omni-Skills

**One unified utility for 1,000+ AI agent skills**:
1. **Indexer & Deduplicator** — Scans all `SKILL.md` files across built-in, user, and plugin roots, collapses duplicates by priority, and classifies them into 9 domains.
2. **CLI & Zero-Dependency MCP Router** — Searches (`BM25` + exact boosts), routes tasks, and loads only the needed `SKILL.md` on demand without blowing up your LLM context window.
3. **Antigravity Plugin & Meta-Orchestrator** — Ready-to-install plugin (`plugin.json`, `mcp_config.json`, `omni-orchestrator` skill, and one-command installers for Windows/macOS/Linux).

## Quick Start

### Install (Windows PowerShell)
```powershell
.\scripts\install.ps1
```

### Install (Linux / macOS)
```bash
bash ./scripts/install.sh
```

### CLI Usage
```bash
# Scan & index all local skills
omni-skills index

# Show stats & domains
omni-skills stats
omni-skills domains

# Search skills
omni-skills search "flutter layout" --limit 5

# Route a task to the best domain & skills
omni-skills route "Audit a REST API for IDOR vulnerabilities"

# Print a skill's full instructions
omni-skills show hunt-idor

# Export a clean deduplicated bundle by domain (or all domains)
omni-skills export-bundle ./dist_bundle --domain security-pentest
```

### MCP Server (`omni-skills-router`)
Run `omni-skills-mcp` over stdio (configured automatically in `mcp_config.json`). Tools exposed:
- `omni_search_skills(query, domain?, limit?)`
- `omni_get_skill(identifier, max_chars?)`
- `omni_route_task(task, limit?)`
- `omni_list_domains()`

## Publishing to GitHub safely
By default, `.gitignore` excludes `data/` and `dist_bundle/` so third-party skills and local machine paths are not accidentally published without license review. Use `omni-skills export-bundle` when you intentionally want to package your own deduplicated skill collection.

## License
MIT (for the `omni-skills` tooling). Individual third-party skills retain their respective licenses.
