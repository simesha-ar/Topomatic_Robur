"""Verify the bundled plugin and run PowerShell only against isolated targets."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from plugin_fixture import build_script


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"


class BundleTests(unittest.TestCase):
    def test_all_modules_and_manifest_commands_are_included_once(self):
        tree = ast.parse(build_script())
        classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
        expected = []
        for path in SOURCE.rglob("*.py"):
            module = ast.parse(path.read_text(encoding="utf-8"))
            expected.extend(ast.dump(c) for c in module.body if isinstance(c, ast.ClassDef))
        self.assertCountEqual([ast.dump(c) for c in classes], expected)
        commands = [d.args[0].value for c in classes for method in c.body
                    for d in getattr(method, "decorator_list", []) if isinstance(d, ast.Call)]
        manifest = json.loads((SOURCE / "height_transfer.plugin").read_text(encoding="utf-8-sig"))
        self.assertCountEqual(commands, [a["cmd"] for a in manifest["actions"].values()])

    @unittest.skipUnless(os.name == "nt", "Windows PowerShell required")
    def test_powershell_install_update_and_uninstall(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree(SOURCE, root / "src")
            installer = root / "installer"
            installer.mkdir()
            shutil.copy(ROOT / "installer/bundle.ps1", installer)
            targets = (ROOT / "installer/targets.ps1").read_text(encoding="utf-8")
            # Replace discovery entirely. Never enumerate real installations.
            helpers = targets[targets.index("function New-RoburBackup"):]
            (installer / "targets.ps1").write_text("""
function Get-RoburTargets { Get-ChildItem -LiteralPath $env:HT_TEST_ROOT -Directory }
function Assert-RoburClosed($targets) {}
""" + helpers, encoding="utf-8")
            targets_root = root / "targets"
            copies = [targets_root / name for name in ("Robur A", "Robur B")]
            for target in copies:
                (target / "Lib").mkdir(parents=True)
            env = dict(os.environ, ProgramData=temp, HT_TEST_ROOT=str(targets_root))

            def run(name):
                shutil.copy(ROOT / name, root)
                subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy",
                                "RemoteSigned", "-File", str(root / name)],
                               env=env, check=True, stdout=subprocess.PIPE)

            run("install.ps1")
            run("install.ps1")
            for target in copies:
                self.assertEqual((target / "Lib/height_transfer.py").read_bytes(),
                                 build_script().encode("utf-8"))
                self.assertEqual((target / "height_transfer.plugin").read_bytes(),
                                 (SOURCE / "height_transfer.plugin").read_bytes())
            run("uninstall.ps1")
            for target in copies:
                self.assertFalse((target / "Lib/height_transfer.py").exists())
                self.assertFalse((target / "height_transfer.plugin").exists())
