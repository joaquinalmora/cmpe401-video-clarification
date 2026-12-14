# Finding the moment

[Slides](../output/pdf/finding-the-moment-presentation-20261124.pdf) · [Slide source](presentation/finding-the-moment-20261124.tex) · [Paper](../output/pdf/finding-the-moment.pdf)

## Narration

### 1. Finding the moment · 0:00–0:15

A model answered 159 video questions correctly. Only 57 of those answers pointed to enough evidence. I wanted to know if the model could also show where the answer came from.

### 2. Find the second flash · 0:15–0:40

I built a search tool that accepts one correction. This demo uses a generated clip and preset predictions. I want the second flash. The player takes me to the first one. I click Later. None of the original results fit, so the tool searches the last six seconds and finds the second flash.

### 3. When does a second search help? · 0:40–1:05

When does it help to search again? I tested this on 70 training videos with two intended moments each. I simulated replies from the labels. Filtering the original list raised correct results from 43 to 83. Searching again every time fixed five mistakes but turned nine correct results into misses. Sometimes a new prediction outranks a good one.

### 4. What do frames add? · 1:05–1:36

Next I asked whether the model could find the evidence for an answer. I trained two small networks. Both saw the question, timing and an answer CLIP picked using the video. One also got individual frame features. I measured how much the predicted and labeled intervals overlapped, divided by the total time covered by either one. Adding the frame features gave no clear improvement.

### 5. Answering and grounding · 1:36–2:04

On 200 new questions, the video-language model Time-R1 beat both the best CLIP network and a fixed guess on average overlap. It answered nearly 80 percent correctly. To count as grounded, at least half the predicted interval also had to fall inside a labeled interval. Only 28 and a half percent passed both checks.

### 6. Fine-tuning · 2:04–2:31

Time-R1 often picked too long a clip. I fine-tuned it on labeled examples and compared both versions on another 200 questions. The median prediction shrank from seven seconds to under five, close to the labels. Grounded accuracy rose from 27 to 44 and a half percent.

### 7. Back to search · 2:31–2:55

Back in the search tool, the base Time-R1 system found 50 moments on validation videos, compared with 35 for Moment-DETR. Most of that lead was there before the simulated reply. That makes the first result worth improving. How well could real users correct it?

---

I used OpenAI ChatGPT and Codex, Anthropic Claude and Grammarly to review and edit my writing. Codex also checked the reported results and helped prepare the slides and narration. The [project guide](../README.md) links the experiments and the generated demo.
