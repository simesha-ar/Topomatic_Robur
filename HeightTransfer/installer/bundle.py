"""Inline the entry point's local imports for Robur's single-script loader."""
import re
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "src"
LOCAL_IMPORT = re.compile(r"^from (ht_robur\.\w+\.\w+) import (\w+)$", re.MULTILINE)


def build_script(source=SOURCE):
    entry = (source / "height_transfer.py").read_text(encoding="utf-8-sig")

    def inline(match):
        module, name = match.groups()
        path = source.joinpath(*module.split(".")).with_suffix(".py")
        text = path.read_text(encoding="utf-8-sig")
        start = text.index("class " + name + "(")
        separator = "" if entry.startswith("\n\n\n", match.end()) else "\n\n"
        return text[start:].rstrip() + separator

    script, count = LOCAL_IMPORT.subn(inline, entry)
    if not count or "from ht_robur." in script:
        raise ValueError("Invalid ht_robur imports")
    compile(script, "height_transfer.py", "exec")
    return script
