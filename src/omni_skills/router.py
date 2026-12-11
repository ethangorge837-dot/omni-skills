"""Search, route, load, and export skills from the Omni-Skills index."""

from __future__ import annotations

import json
import math
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "de",
        "des",
        "du",
        "en",
        "et",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "la",
        "le",
        "les",
        "of",
        "on",
        "or",
        "par",
        "pour",
        "que",
        "qui",
        "the",
        "to",
        "un",
        "une",
        "use",
        "using",
        "with",
    }
)


def tokenize(text: str) -> list[str]:
    """Split text into normalized search tokens."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


def search_skills(
    index: dict[str, Any],
    query: str,
    domain: str | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Rank skills by relevance to a query using BM25-style scoring and exact boosts."""
    skills = index.get("skills", [])
    if domain:
        domain_l = domain.strip().lower()
        skills = [s for s in skills if s.get("domain", "").lower() == domain_l]

    if not skills:
        return []

    q_lower = query.strip().lower()
    q_tokens = tokenize(query)
    if not q_tokens and not q_lower:
        return [
            {
                "id": s["id"],
                "name": s["name"],
                "domain": s["domain"],
                "source_type": s["source_type"],
                "description": s["description"],
                "score": 1.0,
            }
            for s in skills[:limit]
        ]

    docs_tokens: list[list[str]] = []
    df: Counter[str] = Counter()
    for s in skills:
        doc_text = f"{s['name']} {s['name']} {s['domain']} {s['description']}"
        toks = tokenize(doc_text)
        docs_tokens.append(toks)
        for t in set(toks):
            df[t] += 1

    n_docs = len(skills)
    avg_dl = sum(len(d) for d in docs_tokens) / max(n_docs, 1)
    k1, b = 1.5, 0.75

    scored: list[tuple[float, dict[str, Any]]] = []
    for s, doc_toks in zip(skills, docs_tokens):
        score = 0.0
        tf = Counter(doc_toks)
        dl = len(doc_toks) or 1

        for qt in q_tokens:
            if qt in tf:
                idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
                freq = tf[qt]
                denom = freq + k1 * (1.0 - b + b * (dl / avg_dl))
                score += idf * ((freq * (k1 + 1.0)) / denom)

        name_l = s["name"].lower()
        if q_lower == name_l:
            score += 25.0
        elif q_lower and name_l.startswith(q_lower):
            score += 10.0
        elif q_lower and q_lower in name_l:
            score += 5.0

        if score > 0:
            scored.append((score, s))

    scored.sort(key=lambda item: (-item[0], -item[1].get("priority", 0), item[1]["name"]))

    results: list[dict[str, Any]] = []
    for score, s in scored[:limit]:
        results.append(
            {
                "id": s["id"],
                "name": s["name"],
                "domain": s["domain"],
                "source_type": s["source_type"],
                "plugin_name": s.get("plugin_name"),
                "description": s["description"],
                "path": s["path"],
                "score": round(score, 3),
            }
        )
    return results


def find_skill(index: dict[str, Any], identifier: str) -> dict[str, Any] | None:
    """Resolve a skill by exact ID, exact name, or best search match."""
    ident = identifier.strip().lower()
    skills = index.get("skills", [])

    for s in skills:
        if s["id"].lower() == ident:
            return s
    for s in skills:
        if s["name"].lower() == ident:
            return s

    matches = search_skills(index, identifier, limit=1)
    if matches:
        match_id = matches[0]["id"]
        for s in skills:
            if s["id"] == match_id:
                return s
    return None


def get_skill_content(
    index: dict[str, Any],
    identifier: str,
    max_chars: int = 24000,
) -> dict[str, Any] | None:
    """Load the full SKILL.md content for a resolved skill."""
    skill = find_skill(index, identifier)
    if not skill:
        return None

    skill_path = Path(skill["path"])
    if not skill_path.exists():
        return {**skill, "error": f"File not found: {skill_path}", "content": ""}

    content = skill_path.read_text(encoding="utf-8", errors="replace")
    truncated = False
    if max_chars > 0 and len(content) > max_chars:
        content = content[:max_chars] + "\n\n[... truncated ...]"
        truncated = True

    return {
        "id": skill["id"],
        "name": skill["name"],
        "domain": skill["domain"],
        "source_type": skill["source_type"],
        "plugin_name": skill.get("plugin_name"),
        "description": skill["description"],
        "path": skill["path"],
        "truncated": truncated,
        "content": content,
    }


def route_task(index: dict[str, Any], task: str, limit: int = 5) -> dict[str, Any]:
    """Recommend the best domain and top matching skills for a user task."""
    matches = search_skills(index, task, limit=limit)
    domain_votes: Counter[str] = Counter(m["domain"] for m in matches)
    primary_domain = domain_votes.most_common(1)[0][0] if domain_votes else "productivity-ops"

    return {
        "task": task,
        "recommended_domain": primary_domain,
        "matches": matches,
    }


def export_bundle(
    index: dict[str, Any],
    output_dir: Path,
    domain: str | None = None,
) -> dict[str, Any]:
    """Export deduplicated skills into a clean directory layout organized by domain."""
    skills = index.get("skills", [])
    if domain:
        domain_l = domain.strip().lower()
        skills = [s for s in skills if s.get("domain", "").lower() == domain_l]

    output_dir.mkdir(parents=True, exist_ok=True)
    exported = 0
    manifest_entries: list[dict[str, str]] = []

    for s in skills:
        src = Path(s["path"])
        if not src.exists():
            continue
        safe_name = re.sub(r"[^a-z0-9._-]+", "-", s["name"].lower()).strip("-") or "skill"
        dest_dir = output_dir / s["domain"] / safe_name
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest_dir / "SKILL.md")
        exported += 1
        manifest_entries.append(
            {
                "id": s["id"],
                "name": s["name"],
                "domain": s["domain"],
                "source_type": s["source_type"],
                "relative_path": f"{s['domain']}/{safe_name}/SKILL.md",
            }
        )

    manifest = {
        "exported_count": exported,
        "domain_filter": domain,
        "skills": manifest_entries,
    }
    (output_dir / "bundle-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return manifest
