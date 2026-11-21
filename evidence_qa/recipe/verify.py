"""Check graph direction, simultaneous steps, absent prerequisites and evidence times."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    graph = {
        "steps": {"0": "START", "1": "Cut", "2": "Add", "3": "Stir", "4": "END"},
        "edges": [[0, 1], [1, 2], [2, 3], [3, 4]],
    }
    (root / "graph.json").write_text(json.dumps(graph))

    def check(steps, wanted):
        (root / "steps.json").write_text(json.dumps(steps))
        output = subprocess.check_output(
            [
                sys.executable,
                "-B",
                str(HERE / "order.py"),
                str(root / "graph.json"),
                str(root / "steps.json"),
            ],
            text=True,
        )
        found = json.loads(output)
        assert [(f["step_id"], f["start_s"], f["end_s"]) for f in found] == wanted

    check([[2, 5, 7], [1, 10, 12], [3, 14, 16]], [(2, 5, 7)])
    check([[1, 1, 4], [2, 3, 4], [3, 5, 6]], [])
    check([[2, 2, 4], [3, 2, 6]], [])
    check([[1, 1, 2], [2, 3, 4], [1, 5, 6], [3, 7, 9]], [])
    print("Four public CLI examples passed.")
