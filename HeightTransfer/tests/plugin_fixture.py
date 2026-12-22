"""Load the production classes without importing the Robur and CLR assemblies."""
import ast
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from installer.bundle import build_script
finally:
    sys.path.pop(0)


def load_plugin():
    path = Path(__file__).resolve().parents[1] / "src" / "height_transfer.py"
    tree = ast.parse(build_script())
    tree.body = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    namespace = dict(PyModule=object, cmd=lambda name: lambda action: action,
                     unicode=str, xrange=range)
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace["HeightTransferModule"]


HeightTransferModule = load_plugin()
