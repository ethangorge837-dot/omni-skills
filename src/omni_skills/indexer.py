"""Scan, parse, deduplicate, and classify SKILL.md files into a fast JSON index."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

DEFAULT_INDEX_PATH = Path.home() / ".gemini" / "omni-skills" / "index.json"

DOMAIN_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "security-pentest",
        (
            "hunt-",
            "redteam",
            "pentest",
            "osint",
            "exploit",
            "attack",
            "security-audit",
            "bug-bounty",
            "bugcrowd",
            "idor",
            "xss",
            "sqli",
            "rce",
            "ssrf",
            "ssti",
            "xxe",
            "csrf",
            "mfa-bypass",
            "auth-bypass",
            "hipaa",
        ),
    ),
    (
        "science-bio",
        (
            "chemistry",
            "genomics",
            "structural-biology",
            "scientific-literature",
            "alphafold",
            "alphagenome",
            "pdb_",
            "pdb-",
            "pubmed",
            "arxiv",
            "biorxiv",
            "europepmc",
            "openalex",
            "uniprot",
            "rdkit",
            "pymol",
            "chembl",
            "pubchem",
            "clinvar",
            "gnomad",
            "ensembl",
            "gtex",
            "jaspar",
            "interpro",
            "reactome",
            "foldseek",
            "uberon",
            "ncbi",
            "science_overview",
        ),
    ),
    (
        "media-video",
        (
            "muapi",
            "higgsfield",
            "remotion",
            "video",
            "storyboard",
            "thumbnail",
            "instagram",
            "youtube",
            "rednote",
            "drone-style",
            "fashion-try-on",
            "logo-",
            "3d-logo",
            "action-figure",
            "photo-pack",
            "music-video",
            "sound-engineer",
            "voice-audio",
            "talking-baby",
            "ugc-",
            "genmedia",
            "nano-banana",
            "seedance",
        ),
    ),
    (
        "ui-ux-design",
        (
            "ui-",
            "ux-",
            "design",
            "better-ui",
            "better-colors",
            "better-layout",
            "better-motion",
            "better-typography",
            "better-accessibility",
            "better-interface",
            "better-writing",
            "color-",
            "typography",
            "layout",
            "animation",
            "motion",
            "figma",
            "accessibility",
            "a11y",
            "wireframe",
            "critique-",
            "law-of-",
            "impeccable",
            "fitts-law",
            "hicks-law",
            "jakobs-law",
            "millers-law",
            "teslers-law",
            "von-restorff",
            "zeigarnik",
            "peak-end",
            "serial-position",
            "dark-mode",
            "icon-",
            "spacing-system",
            "theming",
            "theme-factory",
        ),
    ),
    (
        "data-cloud-gcp",
        (
            "bigquery",
            "gcp-",
            "data-",
            "dbt-",
            "dataform",
            "spark",
            "airflow",
            "gcs-",
            "bigtable",
            "firebase",
            "firestore",
            "supabase",
            "postgres",
            "drizzle",
            "terraform",
            "docker",
            "cloudflare",
            "vercel",
            "cloud-",
            "google-cloud-storage",
            "schema-mapping",
            "dak-setup",
        ),
    ),
    (
        "writing-fabric",
        (
            "fabric-",
            "writing",
            "essay",
            "summarize",
            "translate",
            "doc-coauthoring",
            "slides",
            "pptx",
            "docx",
            "pdf",
            "xlsx",
            "li-",
            "newsletter",
            "email-composer",
            "report-writing",
            "technical-writer",
        ),
    ),
    (
        "antigravity-meta",
        (
            "agy-",
            "antigravity",
            "swarm",
            "plugin",
            "skill-",
            "conversations",
            "automation",
            "run-workflow",
            "migrate-",
            "generative_ui",
            "mcp-app",
            "ui-plugin",
        ),
    ),
    (
        "dev-architecture",
        (
            "flutter",
            "dart-",
            "react",
            "nextjs",
            "typescript",
            "vitest",
            "playwright",
            "chrome-devtools",
            "android",
            "swift",
            "xcode",
            "api-",
            "code-",
            "codebase",
            "refactor",
            "tdd",
            "git-",
            "mcp-",
            "llm-",
            "agent",
            "frontend",
            "fullstack",
            "backend",
            "websocket",
            "testing",
            "webapp-testing",
            "pwa-",
            "monorepo",
            "microservices",
            "caching",
            "error-handling",
            "logging",
            "performance",
            "diagnosing-bugs",
            "state-machine",
        ),
    ),
]


@dataclass
class SkillRecord:
    """Normalized metadata for a single discovered skill."""

    id: str
    name: str
    description: str
    domain: str
    source_type: str
    plugin_name: str | None
    path: str
    sha256: str
    priority: int
    line_count: int
    byte_size: int


def default_skill_roots() -> list[Path]:
    """Return default Antigravity skill discovery roots or OMNI_SKILLS_ROOTS."""
    env_roots = os.environ.get("OMNI_SKILLS_ROOTS", "").strip()
    if env_roots:
        return [Path(p.strip()).expanduser() for p in env_roots.split(os.pathsep) if p.strip()]

    gemini_dir = Path.home() / ".gemini"
    return [
        gemini_dir / "antigravity" / "builtin" / "skills",
        gemini_dir / "config" / "skills",
        gemini_dir / "config" / "plugins",
    ]


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].strip()
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Extract simple YAML frontmatter key/value pairs and the remaining body."""
    match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?(.*)$", text, re.DOTALL)
    if not match:
        return {}, text

    raw_meta, body = match.group(1), match.group(2)
    meta: dict[str, str] = {}
    current_key: str | None = None

    for line in raw_meta.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"^[A-Za-z0-9_-]+\s*:", line):
            key, val = line.split(":", 1)
            current_key = key.strip().lower()
            val = val.strip()
            if val in (">", "|", ">-", "|-"):
                meta[current_key] = ""
            else:
                meta[current_key] = _strip_quotes(val)
        elif current_key and (line.startswith("  ") or line.startswith("\t")):
            existing = meta.get(current_key, "")
            addition = line.strip()
            meta[current_key] = f"{existing} {addition}".strip()

    return meta, body


def _fallback_description(body: str) -> str:
    for line in body.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return stripped[:240]
    return "No description provided."


def classify_domain(name: str, description: str, path_str: str) -> str:
    """Assign a primary domain category to a skill."""
    haystack = f"{name} {path_str}".lower()
    for domain, keywords in DOMAIN_RULES:
        if any(kw in haystack for kw in keywords):
            return domain

    desc_lower = description.lower()
    for domain, keywords in DOMAIN_RULES:
        if any(kw in desc_lower for kw in keywords):
            return domain

    return "productivity-ops"


def _source_info(skill_file: Path) -> tuple[str, str | None, int]:
    parts = [p.lower() for p in skill_file.parts]
    norm = str(skill_file).lower()

    if "\\builtin\\skills\\" in norm or "/builtin/skills/" in norm:
        return "builtin", None, 20

    if "\\config\\plugins\\" in norm or "/config/plugins/" in norm:
        try:
            idx = parts.index("plugins")
            plugin_name = skill_file.parts[idx + 1]
        except (ValueError, IndexError):
            plugin_name = "unknown"
        is_all = "\\skills.all\\" in norm or "/skills.all/" in norm
        return "plugin", plugin_name, 10 if is_all else 30

    if "\\config\\skills\\" in norm or "/config/skills/" in norm:
        try:
            idx = parts.index("skills")
            rel_parts = skill_file.parts[idx + 1 : -1]
            nested_penalty = 5 if len(rel_parts) > 1 else 0
        except ValueError:
            nested_penalty = 0
        return "user", None, 40 - nested_penalty

    return "custom", None, 25


def discover_skill_files(roots: Iterable[Path]) -> list[Path]:
    """Find all SKILL.md files under the given root directories."""
    found: list[Path] = []
    seen_resolved: set[Path] = set()
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("SKILL.md")):
            resolved = path.resolve()
            if resolved not in seen_resolved:
                seen_resolved.add(resolved)
                found.append(path)
    return found


def build_record(skill_file: Path) -> SkillRecord:
    """Parse a single SKILL.md file into a SkillRecord."""
    raw = skill_file.read_text(encoding="utf-8", errors="replace")
    meta, body = parse_frontmatter(raw)

    source_type, plugin_name, priority = _source_info(skill_file)
    default_name = skill_file.parent.name
    if default_name.lower() in ("skills", "skills.all") and plugin_name:
        default_name = plugin_name

    name = meta.get("name") or default_name
    description = meta.get("description") or _fallback_description(body)
    sha256 = hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()
    domain = classify_domain(name, description, str(skill_file))

    slug = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-") or "skill"
    prefix = f"{plugin_name}:" if plugin_name else f"{source_type}:"

    return SkillRecord(
        id=f"{prefix}{slug}",
        name=name,
        description=description,
        domain=domain,
        source_type=source_type,
        plugin_name=plugin_name,
        path=str(skill_file),
        sha256=sha256,
        priority=priority,
        line_count=len(raw.splitlines()),
        byte_size=len(raw.encode("utf-8", errors="replace")),
    )


def deduplicate_records(records: list[SkillRecord]) -> tuple[list[SkillRecord], list[dict[str, str]]]:
    """Keep the highest-priority canonical record per normalized skill name."""
    by_name: dict[str, list[SkillRecord]] = {}
    for rec in records:
        key = rec.name.strip().lower()
        by_name.setdefault(key, []).append(rec)

    canonical: list[SkillRecord] = []
    duplicates: list[dict[str, str]] = []

    for key in sorted(by_name):
        group = sorted(by_name[key], key=lambda r: (-r.priority, len(r.path)))
        winner = group[0]
        canonical.append(winner)
        for loser in group[1:]:
            duplicates.append(
                {
                    "name": loser.name,
                    "kept_path": winner.path,
                    "dropped_path": loser.path,
                    "same_content": str(winner.sha256 == loser.sha256).lower(),
                }
            )

    return canonical, duplicates


def build_index(
    roots: Iterable[Path] | None = None,
    output_path: Path | None = None,
) -> dict:
    """Scan roots, build canonical deduplicated index, and save to JSON."""
    target_roots = list(roots) if roots is not None else default_skill_roots()
    files = discover_skill_files(target_roots)
    all_records = [build_record(f) for f in files]
    canonical, duplicates = deduplicate_records(all_records)

    domain_counts: dict[str, int] = {}
    source_counts: dict[str, int] = {}
    for rec in canonical:
        domain_counts[rec.domain] = domain_counts.get(rec.domain, 0) + 1
        source_counts[rec.source_type] = source_counts.get(rec.source_type, 0) + 1

    index_data = {
        "version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "roots": [str(r) for r in target_roots],
        "stats": {
            "total_files_scanned": len(all_records),
            "unique_skills": len(canonical),
            "duplicates_collapsed": len(duplicates),
            "by_domain": dict(sorted(domain_counts.items())),
            "by_source": dict(sorted(source_counts.items())),
        },
        "skills": [asdict(r) for r in canonical],
        "duplicates": duplicates,
    }

    dest = output_path or DEFAULT_INDEX_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(index_data, indent=2, ensure_ascii=False), encoding="utf-8")
    return index_data


def load_index(index_path: Path | None = None) -> dict:
    """Load an existing index JSON, or build it automatically if missing."""
    path = index_path or DEFAULT_INDEX_PATH
    if not path.exists():
        return build_index(output_path=path)
    return json.loads(path.read_text(encoding="utf-8"))
