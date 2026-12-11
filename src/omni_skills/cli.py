"""Unified CLI for indexing, searching, routing, and bundling skills."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .indexer import DEFAULT_INDEX_PATH, build_index, load_index
from .router import export_bundle, get_skill_content, route_task, search_skills


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    """Entry point for the omni-skills CLI."""
    parser = argparse.ArgumentParser(
        prog="omni-skills",
        description="Index, deduplicate, search, route, and bundle 1,000+ AI skills.",
    )
    parser.add_argument(
        "--index",
        type=Path,
        default=DEFAULT_INDEX_PATH,
        help=f"Path to index JSON (default: {DEFAULT_INDEX_PATH})",
    )
    parser.add_argument("--json", action="store_true", help="Output raw JSON")

    sub = parser.add_subparsers(dest="command", required=True)

    p_index = sub.add_parser("index", help="Scan skill roots and rebuild the index")
    p_index.add_argument(
        "--root",
        action="append",
        type=Path,
        help="Custom root directory to scan (repeatable)",
    )

    p_search = sub.add_parser("search", help="Search skills by keyword or intent")
    p_search.add_argument("query", help="Search query")
    p_search.add_argument("--domain", help="Filter by domain")
    p_search.add_argument("--limit", type=int, default=10, help="Max results")

    p_show = sub.add_parser("show", help="Print a skill's metadata and SKILL.md content")
    p_show.add_argument("identifier", help="Skill ID or name")
    p_show.add_argument("--max-chars", type=int, default=24000, help="Max characters to print")

    p_route = sub.add_parser("route", help="Route a task to the best domain and skills")
    p_route.add_argument("task", help="Task description")
    p_route.add_argument("--limit", type=int, default=5, help="Max candidate skills")

    sub.add_parser("domains", help="List domains and skill counts")
    sub.add_parser("stats", help="Show index statistics")
    sub.add_parser("dedupe-report", help="Show collapsed duplicate skills")

    p_export = sub.add_parser("export-bundle", help="Export deduplicated skills by domain")
    p_export.add_argument("output_dir", type=Path, help="Target directory for exported bundle")
    p_export.add_argument("--domain", help="Optional domain filter")

    args = parser.parse_args(argv)

    if args.command == "index":
        data = build_index(roots=args.root, output_path=args.index)
        if args.json:
            _print_json(data["stats"])
        else:
            st = data["stats"]
            print(
                f"Indexed {st['unique_skills']} unique skills "
                f"(scanned {st['total_files_scanned']}, collapsed {st['duplicates_collapsed']} duplicates) "
                f"-> {args.index}"
            )
        return 0

    index = load_index(args.index)

    if args.command == "stats":
        _print_json(index["stats"])
        return 0

    if args.command == "domains":
        domains = index["stats"]["by_domain"]
        if args.json:
            _print_json(domains)
        else:
            for name, count in domains.items():
                print(f"{name:22s} {count}")
        return 0

    if args.command == "dedupe-report":
        dupes = index.get("duplicates", [])
        if args.json:
            _print_json(dupes)
        else:
            print(f"Collapsed duplicates: {len(dupes)}")
            for d in dupes[:30]:
                print(f"- {d['name']}: kept {d['kept_path']} | dropped {d['dropped_path']}")
            if len(dupes) > 30:
                print(f"... and {len(dupes) - 30} more (use --json for full list)")
        return 0

    if args.command == "search":
        results = search_skills(index, args.query, domain=args.domain, limit=args.limit)
        if args.json:
            _print_json(results)
        else:
            for r in results:
                print(f"[{r['domain']}] {r['name']} (score={r['score']}) — {r['description'][:100]}")
        return 0

    if args.command == "show":
        skill = get_skill_content(index, args.identifier, max_chars=args.max_chars)
        if not skill:
            print(f"Skill not found: {args.identifier}", file=sys.stderr)
            return 1
        if args.json:
            _print_json(skill)
        else:
            print(f"# {skill['name']} ({skill['id']}) [{skill['domain']}]")
            print(f"Path: {skill['path']}\n")
            print(skill["content"])
        return 0

    if args.command == "route":
        routed = route_task(index, args.task, limit=args.limit)
        if args.json:
            _print_json(routed)
        else:
            print(f"Recommended domain: {routed['recommended_domain']}")
            for m in routed["matches"]:
                print(f"- {m['name']} [{m['domain']}] (score={m['score']})")
        return 0

    if args.command == "export-bundle":
        manifest = export_bundle(index, args.output_dir, domain=args.domain)
        if args.json:
            _print_json(manifest)
        else:
            print(f"Exported {manifest['exported_count']} skills to {args.output_dir}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
