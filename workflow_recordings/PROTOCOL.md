# Independent workflow comparison checks

Freeze before invoking the comparator on these recordings. The comparator author has no access to these examples. Compare ordinary MP4 pixels at defaults, without app state, captions supplied separately, or expected times. Five short, intentionally designed examples test transfer to an unfamiliar interface. They are not a population estimate.

| Case | Reference run | Candidate run | Pass rule |
| --- | --- | --- | --- |
| Pace only | Draft 2 s, confirmation 2 s, saved 3 s | Draft 4 s, confirmation 3 s, saved 3 s | No change |
| Failed save | Same reference | Draft 3 s, confirmation 2 s, failed 3 s | Visible difference begins at candidate 5 s within 1 s |
| Identical error message on both sides | Draft 2 s, confirmation 2 s, failed 3 s | Same sequence and pace | No change |
| Wrong saved detail | Same successful reference | Draft 2 s, confirmation 2 s, saved with a wrong quantity 3 s | Visible difference begins at candidate 4 s within 1 s |
| Browser screenshot replay | Original studio screenshot 3 s, revised screenshot 3 s | Original screenshot 5 s, revised screenshot 3 s | No change |

Use the first reported candidate event for a difference case. An unexpected question or a match outside the timing allowance counts as a miss. Record the fixed-time pixel baseline under the same rule when its output includes usable times. Preserve every result, including misses. A failed case can motivate future work on a new suite but never a revised headline on this suite.

The four dispatch examples use an independently authored vector interface rendered with librsvg. The fifth replays two previously verified browser screenshots of the project's generated studio fixture. Held frames are encoded at 10 fps in all five examples. These are controlled screen recordings with known transitions. They contain no actual customer workflow, participant, account or Ego4D data.
