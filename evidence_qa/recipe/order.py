"""Find step starts that precede an observed prerequisite in a complete recording."""

import argparse
import json
from pathlib import Path


def violations(graph, steps):
    first_start = {}
    for step, start, end in sorted(steps, key=lambda item: (item[1], item[0])):
        if not 0 <= start < end:
            raise ValueError(f"Invalid interval for step {step}: {start}..{end}")
        first_start.setdefault(step, start)
    expected = {int(step): [] for step in graph["steps"]}
    for before, after in graph["edges"]:
        expected[after].append(before)
    findings = []
    for step, start, end in sorted(steps, key=lambda item: (item[1], item[0])):
        late = [
            p for p in expected[step] if p in first_start and first_start[p] > start
        ]
        if late:
            findings.append(
                dict(
                    step_id=step,
                    start_s=start,
                    end_s=end,
                    late_prerequisites=sorted(late),
                )
            )
    return findings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument(
        "steps", type=Path, help="Rows of [step ID, start seconds, end seconds]"
    )
    args = parser.parse_args()
    print(
        json.dumps(
            violations(
                json.loads(args.graph.read_text()), json.loads(args.steps.read_text())
            )
        )
    )
