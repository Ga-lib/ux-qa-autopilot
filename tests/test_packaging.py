"""Checks that the skill and plugin files are valid and point at files that exist."""
import json
import re

from conftest import ROOT

SKILL_DIR = ROOT / "skills" / "ux-qa-autopilot"


def test_skill_has_valid_frontmatter():
    text = (SKILL_DIR / "SKILL.md").read_text()
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, "SKILL.md must start with a --- frontmatter block"
    fields = dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    assert fields["name"].strip() == "ux-qa-autopilot"
    description = fields["description"].strip()
    assert 50 < len(description) <= 1024, "description must be present and at most 1024 characters"


def test_files_mentioned_in_skill_exist():
    text = (SKILL_DIR / "SKILL.md").read_text()
    mentioned = set(re.findall(r"\b((?:scripts|references|assets)/[\w.-]+\.\w+)", text))
    assert mentioned, "expected SKILL.md to mention its scripts and references"
    missing = sorted(p for p in mentioned if not (SKILL_DIR / p).exists())
    assert not missing, f"SKILL.md mentions files that don't exist: {missing}"


def test_marketplace_manifest_points_at_the_skill():
    manifest = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    plugin = next(p for p in manifest["plugins"] if p["name"] == "ux-qa-autopilot")
    for skill_path in plugin["skills"]:
        assert (ROOT / skill_path / "SKILL.md").exists(), skill_path
