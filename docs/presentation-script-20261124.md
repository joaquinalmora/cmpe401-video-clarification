# Three-minute talk script

Slides: [Finding the moment](../output/pdf/finding-the-moment-presentation-20261124.pdf) ([source](presentation/finding-the-moment-20261124.tex)). Paper: [Overleaf project](https://www.overleaf.com/project/6b06003134d533e229601a6f). The October talk and its script are kept in [`studio-presentation-script-20261027.md`](studio-presentation-script-20261027.md).

| Slide | Time | Topic |
| --- | --- | --- |
| 1 | 0:00–0:10 | Title |
| 2 | 0:10–0:25 | Search, play, correct |
| 3 | 0:25–0:50 | Choose again or search again |
| 4 | 0:50–1:25 | Can CLIP find the evidence? |
| 5 | 1:25–2:00 | A video-language model does better |
| 6 | 2:00–2:30 | Where it still fails |
| 7 | 2:30–2:55 | Takeaways |

## Narration (390 words, about 2:47 at a normal pace)

**1.** Finding a video is easy. Finding the moment inside it is harder, and that is what my project is about.

**2.** I built a local video-search tool. You describe a moment, watch what it found, and reply earlier, later, overlaps or unsure. Every decision is recorded and replays without loading a model.

**3.** A reply raises a question: should the system choose again from what it already found, or search again? On a fixed set of 140 search intents, one reply nearly doubled correct results, from 43 to 83. Searching again only when nothing fit tied that. Always searching was worse: it rescued five results but broke nine.

**4.** That made me ask about the search model itself. It uses CLIP, which looks at one frame at a time. NExT-GQA asks questions like "why did the boy fall", and labels where the evidence is. I trained small heads on CLIP features and tested them once on 200 held-out questions. Adding the frames gave essentially nothing: plus 0.008 in overlap, with a confidence interval that crosses zero. The heads had learned when evidence usually happens, not what it looks like.

**5.** So I tested modern video-language models that see frames in order with their timestamps. I chose settings on validation data, froze them, and scored once on 200 new test questions. Time-R1 reached 0.32 mean overlap and answered 79.5 percent correctly, but only 28.5 percent were both right and grounded. That beats my best CLIP head by 0.10 and a fixed guess by 0.15, and both comparisons were fixed before testing and hold up statistically. On 200 more test questions, it held.

**6.** It still fails in clear ways. Of its 159 correct answers, 102 did not point at the evidence, the exact gap NExT-GQA was built to expose. Its spans are about twice as long as the real evidence, and temporal questions are harder for every method. Along the way, a bug compressed every video's timeline 24-fold; a logged check caught it on development data, before any test.

**7.** So: feedback helps when the right moment was already found. CLIP frame features showed no measurable evidence signal, and a model that sees time did much better. I tried that model inside the search loop, but on videos the old model was trained on, so the next step is a fair test on new videos. Thank you.
