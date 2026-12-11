"""Unit tests for omni_skills indexer, router, CLI, and MCP server."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from omni_skills.indexer import build_index, parse_frontmatter
from omni_skills.mcp_server import handle_request
from omni_skills.router import export_bundle, get_skill_content, route_task, search_skills


class TestOmniSkills(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.user_root = self.root / "config" / "skills"
        self.plugin_root = self.root / "config" / "plugins"

        self._write_skill(
            self.user_root / "hunt-idor" / "SKILL.md",
            "hunt-idor",
            "Hunt IDOR vulnerabilities in REST and GraphQL APIs.",
            "# Hunt IDOR\nTest object-level authorization.",
        )
        self._write_skill(
            self.plugin_root / "my-sec" / "skills" / "hunt-idor" / "SKILL.md",
            "hunt-idor",
            "Duplicate lower-priority IDOR skill.",
            "# Duplicate",
        )
        self._write_skill(
            self.user_root / "better-colors" / "SKILL.md",
            "better-colors",
            "Build accessible color palettes and check WCAG contrast.",
            "# Better Colors\nUse OKLCH.",
        )

        self.index_path = self.root / "index.json"
        self.index = build_index(roots=[self.user_root, self.plugin_root], output_path=self.index_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    @staticmethod
    def _write_skill(path: Path, name: str, desc: str, body: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"---\nname: {name}\ndescription: {desc}\n---\n\n{body}\n", encoding="utf-8")

    def test_parse_frontmatter(self) -> None:
        meta, body = parse_frontmatter("---\nname: demo\ndescription: \"hello world\"\n---\nBody")
        self.assertEqual(meta["name"], "demo")
        self.assertEqual(meta["description"], "hello world")
        self.assertEqual(body, "Body")

    def test_deduplication_keeps_higher_priority(self) -> None:
        stats = self.index["stats"]
        self.assertEqual(stats["total_files_scanned"], 3)
        self.assertEqual(stats["unique_skills"], 2)
        self.assertEqual(stats["duplicates_collapsed"], 1)

    def test_search_and_route(self) -> None:
        res = search_skills(self.index, "idor api")
        self.assertEqual(res[0]["name"], "hunt-idor")
        self.assertEqual(res[0]["domain"], "security-pentest")

        routed = route_task(self.index, "Check WCAG color contrast")
        self.assertEqual(routed["recommended_domain"], "ui-ux-design")
        self.assertEqual(routed["matches"][0]["name"], "better-colors")

    def test_get_skill_and_export_bundle(self) -> None:
        loaded = get_skill_content(self.index, "hunt-idor")
        self.assertIsNotNone(loaded)
        self.assertIn("object-level authorization", loaded["content"])

        bundle_dir = self.root / "bundle"
        manifest = export_bundle(self.index, bundle_dir)
        self.assertEqual(manifest["exported_count"], 2)
        self.assertTrue((bundle_dir / "security-pentest" / "hunt-idor" / "SKILL.md").exists())

    def test_mcp_server_protocol(self) -> None:
        init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, self.index)
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "omni-skills-router")

        list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, self.index)
        tool_names = {t["name"] for t in list_resp["result"]["tools"]}
        self.assertEqual(
            tool_names,
            {"omni_search_skills", "omni_get_skill", "omni_route_task", "omni_list_domains"},
        )

        call_resp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "omni_route_task", "arguments": {"task": "idor"}},
            },
            self.index,
        )
        payload = json.loads(call_resp["result"]["content"][0]["text"])
        self.assertEqual(payload["recommended_domain"], "security-pentest")


if __name__ == "__main__":
    unittest.main()
