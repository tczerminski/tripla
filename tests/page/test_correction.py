"""A teacher's correction, from the file of labels to the page."""

import json
import shutil
import subprocess
import sys

from backbone_player import fitting, play
from exercises import Check, seeded
from pages import JOHN, PAGE, ROOT

NOTE = "Is it what God wants, or what follows from the gift?"


def chapters(root):
    return {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((root / JOHN).glob("??.json"))
    }


def test_a_kind_and_a_note_of_a_teacher_reach_the_exercise(reader, tmp_path):
    ignored = shutil.ignore_patterns("__pycache__")
    shutil.copytree(ROOT / JOHN, tmp_path / JOHN)
    shutil.copytree(ROOT / "tools", tmp_path / "tools", ignore=ignored)
    shutil.copy(PAGE, tmp_path)
    before = chapters(tmp_path)

    # ἵνα in 3:16 is a purpose there, and only that.
    labels = tmp_path / JOHN / "backbone" / "03.tsv"
    text = labels.read_text(encoding="utf-8")
    row = "\n16\t14\tpurpose\t\n"
    assert text.count(row) == 1
    changed = text.replace(row, f"\n16\t14\tpurpose/result\t{NOTE}\n")
    labels.write_text(changed, encoding="utf-8")
    for script in ("john/build.py", "build_data.py"):
        command = [sys.executable, str(tmp_path / "tools" / script)]
        subprocess.run(command, check=True, capture_output=True, timeout=100)

    # Nothing else has changed, in this chapter or another.
    after = chapters(tmp_path)
    [clause] = [
        c for s in before["03.json"]["sentences"] for c in s["clauses"] if c.get("link") == [16, 14]
    ]
    clause.update(kinds=["purpose", "result"], note=NOTE)
    assert after == before

    own = fitting(after["03.json"])
    r = reader(script=seeded(1)).open("#3", page=tmp_path / "index.html")
    # Every sentence of the chapter, with the last of its kinds: the player knows what each of
    # them is in the files, and finds it so in the page.
    log = play(Check(r), own, -(-len(own) // 5), last=True)
    came = {it["id"]: it for one in log for it in one["came"]}
    assert set(came) == set(own)
    for i, it in came.items():
        kinds = [clause["label"] for clause in it["glance"]["clauses"]]
        assert kinds == [clause.label for clause in own[i].clauses]
    [_, link] = came["3:16:1"]["links"]
    assert link["chosen"] == "result"
    assert "You chose result. Others read it as purpose." in link["open"]["text"]
    assert NOTE in link["open"]["text"]
    others = [v for i, it in came.items() if i != "3:16:1" for v in (*it["links"], it["glance"])]
    assert not any(NOTE in view["text"] for view in others)
