"""Draw the README timeline from the recorded Time-R1 validation episode."""

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/qvh-val-loop-20261210"


def timeline() -> str:
    rows = json.loads((REPORT / "cohort-plan.json").read_text())["rows"]
    video = next(row for row in rows if row["qid"] == 2506)
    replies = json.loads((REPORT / "replies.json").read_text())["episodes"]
    ((key, reply),) = (
        (key, entry)
        for key, entry in replies.items()
        if entry["vid"] == video["vid"] and entry["reply"] == "later"
    )
    episodes = json.loads((REPORT / "episodes.json").read_text())
    first = reply["shown"]
    second = episodes["direction"]["spans"][key]
    target = video["pair"][1]

    def x(seconds):
        return 190 + 630 * seconds / video["duration"]

    def center(span):
        return x(sum(span) / 2)

    def label(span):
        return f"{span[0]:g}–{span[1]:g} s"

    def row(y, name, span, color):
        return f"""
  <text x="32" y="{y - 3}" font-weight="bold">{name}</text>
  <text x="32" y="{y + 23}" fill="{color}">{label(span)}</text>
  <rect x="190" y="{y - 5}" width="630" height="10" rx="5" fill="#dce3ea"/>
  <rect x="{x(span[0]):g}" y="{y - 13}" width="{x(span[1]) - x(span[0]):g}" height="26" rx="4" fill="{color}"/>"""

    ticks = "".join(
        f'\n    <text x="{x(t):g}" y="318">{t} s</text>'
        for t in range(0, video["duration"] + 1, 30)
    )
    start, end = map(x, target)
    a, b = center(first), center(second)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="344" viewBox="0 0 860 344"
     font-family="Arial, Helvetica, sans-serif" font-size="21" fill="#172538">
  <rect width="860" height="344" fill="white"/>
  <text x="32" y="48" font-size="26" font-weight="bold">“{escape(video["query"])}”</text>
  <path d="M32 70H828" stroke="#c9d3dd"/>
  <text x="{center(target):g}" y="102" text-anchor="middle" fill="#075f55" font-weight="bold">Target {label(target)}</text>
  <rect x="{start:g}" y="114" width="{end - start:g}" height="173" fill="#d2f3e9"/>
  <path d="M{start:g} 114V287 M{end:g} 114V287" stroke="#248072" stroke-width="2" stroke-dasharray="5 4"/>
{row(143, "First result", first, "#ac410b")}
  <text x="{(a + start) / 2:g}" y="195" text-anchor="middle" font-size="19"><tspan font-weight="bold">“{reply["reply"].capitalize()}”</tspan> (simulated)</text>
  <path d="M{a:g} 164V199q0 12 12 12H{b - 12:g}q12 0 12 12V233" fill="none" stroke="#34485d" stroke-width="3"/>
  <path d="M{b:g} 239l-8 -13h16Z" fill="#34485d"/>
{row(260, "New result", second, "#076b5c")}
  <g text-anchor="middle" font-size="18" fill="#47596d">{ticks}
  </g>
</svg>
"""


if __name__ == "__main__":
    output = ROOT / "assets/qvh-2506.svg"
    output.parent.mkdir(exist_ok=True)
    output.write_text(timeline())
