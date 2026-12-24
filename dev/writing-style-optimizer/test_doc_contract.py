from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "writing-style-optimizer"
SKILL_MD = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
FRONT = SKILL_MD.split("---", 2)[1]

TOC_HEADINGS = ("## 目录", "## Table of Contents")


def github_slug(heading: str) -> str:
    """Match github-slugger anchor rules (lowercased, punctuation dropped, spaces -> '-')."""
    s = heading.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


class WritingStyleOptimizerDocContractTest(unittest.TestCase):
    def test_frontmatter_follows_agent_skills(self) -> None:
        top_fields = re.findall(r"^([\w-]+):", FRONT, re.MULTILINE)
        self.assertEqual(top_fields, ["name", "description", "allowed-tools", "metadata"])
        meta_block = FRONT.split("\nmetadata:\n", 1)[1].strip("\n").splitlines()
        self.assertTrue(meta_block, "metadata block must not be empty")
        for line in meta_block:
            self.assertRegex(
                line,
                r'^  [\w-]+: "[^"]*"$',
                f"metadata values must be flat quoted strings, got: {line!r}",
            )

    def test_version_matches_skill_log(self) -> None:
        m = re.search(r'^  version: "(\d+\.\d+\.\d+)"$', FRONT, re.MULTILINE)
        self.assertIsNotNone(m, "metadata.version must be a quoted semver string")
        version = m.group(1)
        log = SKILL_MD.split("## Skill Log", 1)[1]
        first = re.search(
            r"^- \d{4}-\d{2}-\d{2} \(v(\d+\.\d+\.\d+)\):", log, re.MULTILINE
        )
        self.assertIsNotNone(first, "Skill Log must start with a dated version entry")
        self.assertEqual(first.group(1), version)

    def test_references_and_scripts_listed_in_skill_md(self) -> None:
        listed_refs = set(re.findall(r"`references/([\w.-]+)`", SKILL_MD))
        on_disk_refs = {p.name for p in (SKILL_DIR / "references").glob("*.md")}
        self.assertEqual(listed_refs, on_disk_refs)

        listed_scripts = set(re.findall(r"`scripts/([\w.-]+)`", SKILL_MD))
        on_disk_scripts = {p.name for p in (SKILL_DIR / "scripts").glob("*.py")}
        self.assertEqual(listed_scripts, on_disk_scripts)

    def test_long_references_have_working_toc(self) -> None:
        for path in sorted((SKILL_DIR / "references").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            if len(text.splitlines()) <= 100:
                continue
            marker = next((h for h in TOC_HEADINGS if f"\n{h}\n" in text), None)
            self.assertIsNotNone(
                marker, f"{path.name} (>100 lines) is missing a recognized TOC heading"
            )
            toc_body = text.split(f"\n{marker}\n", 1)[1].split("\n## ", 1)[0]
            toc_anchors = re.findall(r"\]\(#([^)]+)\)", toc_body)
            self.assertTrue(toc_anchors, f"{path.name} TOC has no anchor links")

            all_headings = re.findall(r"^#{2,3} (.+)$", text, re.MULTILINE)
            h2_headings = re.findall(r"^## (.+)$", text, re.MULTILINE)
            toc_title = marker.removeprefix("## ")
            all_slugs = {github_slug(h) for h in all_headings if h != toc_title}
            h2_slugs = {github_slug(h) for h in h2_headings if h != toc_title}

            # Every TOC link must resolve to an existing heading, and every H2 must be listed.
            self.assertTrue(
                set(toc_anchors).issubset(all_slugs),
                f"{path.name}: broken TOC anchors {set(toc_anchors) - all_slugs}",
            )
            self.assertTrue(
                h2_slugs.issubset(set(toc_anchors)),
                f"{path.name}: H2 headings missing from TOC {h2_slugs - set(toc_anchors)}",
            )


if __name__ == "__main__":
    unittest.main()
