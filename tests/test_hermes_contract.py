"""The Hermes adapter (plugin.yaml + __init__.py) against Hermes' real loader rules.

The rules below were read from the Hermes Agent source on 2026-12-09, not by running Hermes:
  hermes_cli/plugins.py           PluginContext.register_skill(name, path, description="", frontmatter=None)
                                  raises ValueError unless name matches [a-zA-Z0-9_-]+ (no ':'),
                                  FileNotFoundError if the path is missing; skills surface as '<plugin>:<name>'
  agent/skill_utils.py            _NAMESPACE_RE = ^[a-zA-Z0-9_-]+$
  hermes_cli/plugins_manifest.py  plugin.yaml must be a mapping; _KNOWN_MANIFEST_FIELDS (unknown ones only warn)
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMESPACE_RE = re.compile(r"^[a-zA-Z0-9_-]+$")
KNOWN_MANIFEST_FIELDS = {
    "name", "version", "description", "author", "requires_env", "provides_tools", "provides_hooks",
    "kind", "hooks", "label", "optional_env", "platforms", "external_dependencies",
    "pip_dependencies", "provides_browser_providers", "provides_web_providers",
    "manifest_version", "api_version", "requires_plugins", "python_dependencies", "config_schema",
    "license", "homepage", "tags", "capabilities", "emits", "listens", "hermes", "depends",
    "requires_hermes", "python_runtime", "provides_locales",
}


def load_adapter():
    spec = importlib.util.spec_from_file_location("dmp_hermes_adapter", ROOT / "__init__.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeHermesCtx:
    """register_skill with the same validation as Hermes' PluginContext."""

    def __init__(self, plugin_name):
        self.plugin_name, self.skills = plugin_name, {}

    def register_skill(self, name, path, description="", frontmatter=None):
        if ":" in name:
            raise ValueError(f"Skill name '{name}' must not contain ':'")
        if not name or not NAMESPACE_RE.match(name):
            raise ValueError(f"Invalid skill name '{name}'")
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(path)
        qualified = f"{self.plugin_name}:{name}"
        if qualified in self.skills:
            raise ValueError(f"Plugin skill '{qualified}' is already registered")
        self.skills[qualified] = {"path": path, "description": description, "frontmatter": dict(frontmatter or {})}


class OldHermesCtx(FakeHermesCtx):
    """A build whose register_skill only takes (name, path)."""

    def register_skill(self, name, path):
        return super().register_skill(name, path)


class TestHermesContract(unittest.TestCase):
    def manifest(self):
        text = (ROOT / "plugin.yaml").read_text(encoding="utf-8")
        try:
            import yaml
            return yaml.safe_load(text)
        except ImportError:
            return {m.group(1): m.group(2).strip() for m in re.finditer(r"^([a-z_]+):\s*(.*)$", text, re.M)}

    def test_manifest_is_a_mapping_with_only_known_fields(self):
        data = self.manifest()
        self.assertIsInstance(data, dict)
        self.assertEqual(sorted(set(data) - KNOWN_MANIFEST_FIELDS), [])
        self.assertEqual(data["name"], "digital-marketing-pro")

    def test_every_skill_registers_under_the_plugin_namespace(self):
        adapter = load_adapter()
        ctx = FakeHermesCtx("digital-marketing-pro")
        adapter.register(ctx)
        dirs = [d for d in (ROOT / "skills").iterdir() if (d / "SKILL.md").exists()]
        self.assertEqual(len(ctx.skills), len(dirs))
        self.assertTrue(all(k.startswith("digital-marketing-pro:") for k in ctx.skills))

    def test_descriptions_and_frontmatter_reach_hermes(self):
        ctx = FakeHermesCtx("digital-marketing-pro")
        load_adapter().register(ctx)
        entry = ctx.skills["digital-marketing-pro:ab-test-plan"]
        self.assertTrue(entry["description"].startswith("Plan an A/B test"))
        self.assertEqual(entry["frontmatter"].get("name"), "ab-test-plan") if entry["frontmatter"] else None

    def test_no_escaped_quotes_or_chopped_endings_in_any_description(self):
        adapter = load_adapter()
        for skill in adapter._walk_skills():
            self.assertNotIn('\\"', skill["description"], skill["dir_name"])
            self.assertEqual(skill["description"], skill["description"].strip())

    def test_stdlib_reader_matches_pyyaml_on_every_skill(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        adapter = load_adapter()
        for skill in adapter._walk_skills():
            text = skill["skill_md_path"].read_text(encoding="utf-8")
            block = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S).group(1)
            expected = " ".join(str(yaml.safe_load(block)["description"]).split())
            self.assertEqual(" ".join(adapter._scalar(block, "description").split()), expected, skill["dir_name"])

    def test_older_register_skill_signature_still_works(self):
        ctx = OldHermesCtx("digital-marketing-pro")
        load_adapter().register(ctx)
        self.assertGreater(len(ctx.skills), 100)

    def test_scalar_reader_handles_block_and_quoted_forms(self):
        adapter = load_adapter()
        self.assertEqual(adapter._scalar('description: "a \\"b\\" c"', "description"), 'a "b" c')
        self.assertEqual(adapter._scalar("description: 'it''s'", "description"), "it's")
        self.assertEqual(adapter._scalar("description: >-\n  one\n  two\nother: x", "description"), "one two")
        self.assertEqual(adapter._scalar("description: plain text\nname: x", "description"), "plain text")


if __name__ == "__main__":
    unittest.main()
