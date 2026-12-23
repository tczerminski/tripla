"""What the tests know of the page as a file: where it is, how it is built, what it holds."""

import ast
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOHN = Path("data") / "john"
PAGE = ROOT / "index.html"


def build_page(root):
    """Writes the data of root/data/john into root/index.html, with the page's own script."""
    script = ROOT / "tools" / "build_data.py"
    # A script that works on import would write into the real page, so it is not imported.
    functions = [
        node.name
        for node in ast.parse(script.read_text(encoding="utf-8")).body
        if isinstance(node, ast.FunctionDef)
    ]
    assert "main" in functions, "tools/build_data.py has no main(root)"
    from build_data import main

    main(root)


def split_page(page=PAGE):
    """The page as (text before its data, the data, text after)."""
    text = page.read_bytes().decode("utf-8")
    starts = [m.end() for m in re.finditer(r"\bconst J\s*=\s*", text)]
    assert len(starts) == 1, f"{page.name} has {len(starts)} blocks 'const J=' with John's data"
    data, end = json.JSONDecoder().raw_decode(text, starts[0])
    return text[: starts[0]], data, text[end:]


def gospel():
    """The committed chapters, by number."""
    folder = ROOT / JOHN
    return {
        n: json.loads((folder / f"{n:02}.json").read_text(encoding="utf-8"))["verses"]
        for n in range(1, 22)
    }


def written(translation):
    """A translation of the JSON files in the page's notation: words=numbers/..."""
    if translation is None:
        return None
    return "/".join(
        f"{s['text']}={','.join(map(str, s['greek']))}" for s in translation["words"]
    )


def page_of(commit, folder):
    """The page as it was at a commit, as a file in this folder."""
    page = Path(folder) / f"{commit}.html"
    shown = subprocess.run(
        ["git", "show", f"{commit}:{PAGE.name}"], cwd=ROOT, capture_output=True, check=False
    )
    assert shown.returncode == 0, f"the history has no {commit}: {shown.stderr.decode()}"
    page.write_bytes(shown.stdout)
    return page
