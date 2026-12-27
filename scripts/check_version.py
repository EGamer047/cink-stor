import ast
import json
import os
from pathlib import Path

tree = ast.parse(Path("app/main.py").read_text(encoding="utf8"))
versions = [keyword.value.value for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "FastAPI"
            for keyword in node.keywords if keyword.arg == "version"
            and isinstance(keyword.value, ast.Constant)]
expected = os.environ["RELEASE_TAG"].removeprefix("v")
frontend = json.loads(Path("frontend/package.json").read_text(encoding="utf8"))["version"]
notes = json.loads(Path("app/release_notes.json").read_text(encoding="utf8"))
if versions != [expected] or frontend != expected or not any(note["version"] == expected for note in notes):
    raise SystemExit("Release tag must match the application version.")
