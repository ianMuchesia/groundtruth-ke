# Post-mortem: GenAI for Good, Cities Edition

Written 15 Dec 2026, one day after the close. For Ian, after a first ML competition.

**How to read the numbers.** "Measured" means I counted it in our own files. Numbers about other teams come from their public GitHub notes. They reported them themselves, and nobody official has confirmed them. "My reading" means an opinion.

**Contents:** 1 Short version · 2 What happened · 3 What we built · 4 Bottlenecks we never solved · 5 What another team did with the same model · 6 What I (Claude) got wrong · 7 What went well · 8 The Lions: what you did not ask about · 9 Rules for next time · 10 What to learn, in order · 11 Sources

---

## 1. The short version

1. **Our best score was 0.1223.** Place 100 needed about 0.54 on 8 Dec, so we were far away. The official result comes on 31 Jan 2027.
2. **The model was not the problem.** Another team used the same model, `qwen3.5:2b`, and reports 0.775.
3. **Our main idea was right:** code does the calculating, the model only writes the sentence. The strong teams we could read did the same.
4. **Our best submission did not contain that idea.** It had no calculation in it. About 72% of the code we wrote was not used.
5. **The biggest unsolved problem:** the model never saw the data. For each table it saw the column names, the number of rows and the **first 3 rows**. Maps, 3D scans and building models were never opened.
6. **The biggest mistake in how we worked:** we polished parts for about three weeks before the whole thing answered all 600 questions once.

Think of a matatu. We spent three weeks building a very good gearbox, tested it on the bench, and wrote good notes. The matatu first left the stage five days before the deadline, without the gearbox.

---

## 2. What happened

| When | What we did | Score |
|---|---|---|
| 12–16 Nov | Rules, findings, design decisions | – |
| 17 Nov | Spreadsheet reader. Test upload to learn the format | 0 |
| 17–25 Nov | About 50 ways to make the model choose the right kind of calculation | – |
| 26 Nov–3 Dec | One family only: Dublin trees, 36 questions | 0 |
| 4 Dec | 79 questions answered, the other 521 empty | 0 |
| 5–8 Dec | Plain baseline, all 600 answered | **0.1004** |
| 9 Dec | Baseline + facts from code on 94 questions | 0.0807 |
| 10 Dec | More source text on 420 questions | 0.1101 |
| 11 Dec | More source text on all 600 | **0.1223** |
| 11 Dec | Second call, "which parts are missing?" Stopped at 428 of 600 | not sent |

We used **7 of 22** uploads. Every real score came in the last week.

**Why did 36 and 79 answers score 0?** Not proven. The public board uses a hidden part of the questions, and empty answers earn nothing. The few we answered were either outside that part or marked wrong.

---

## 3. What we built

### The final system (the one that scored 0.1223)

```
question
  → open its source files and cut them into excerpts
  → MiniLM picks the excerpts closest in meaning to the question
  → one call to qwen: give the answer and the source IDs, as JSON
  → code checks that the source IDs are real
  → code writes the submission file and checks size and format
```

There is no calculating step. Compare that with our first design decision, D1.

### The tools

| Part | What we used | Its job | In the best submission? |
|---|---|---|---|
| Writer model | qwen3.5:2b on Ollama, temperature 0 | Writes the answer | Yes |
| Search | MiniLM-L6-v2 | Finds text with a similar meaning | Yes |
| Fixed output shape | JSON schema | Stops broken replies | Yes |
| Checked writer | Our own code | Keeps the file valid | Yes |
| Spreadsheet reader with receipts | openpyxl, lxml | Reads cells and records where each came from | Partly |
| Exact calculation | DuckDB, Decimal | Counts, sums, filters | **No** |
| Map geometry | shapely, pyproj | Distances, areas | **No** |
| Small classifiers | SetFit | Picks the kind of calculation | **No** |
| Judge | qwen word probabilities (NLI tried, rejected) | Decides yes or no from a rule | **No** |

### The small models, one by one

These are not chat models. They give numbers or labels, so they are fast and did not count against the 15 calls.

| Model or method | What it does | Where we tried it | Result | Kept? |
|---|---|---|---|---|
| **MiniLM-L6** (bi-encoder) | Turns a text into numbers; similar meanings land close together | Finding excerpts | Never measured alone | **Yes, the only one in the best submission** |
| **EmbeddingGemma** | Same idea, newer | Naming the calculation | 10/16; qwen 7/16 | No |
| **SetFit** (MiniLM trained on a few examples) | Sorts a question into a label | Is it a claim to check? | Claims found on the fresh set: 9 of 10 with it, 5 of 10 without | Not in the best submission |
| **SetFit** | Same | Which calculation: count, mean, max... | 93/112; qwen 79/112; word list 34/112 | Not in the best submission |
| **SetFit** | Same | Most or fewest? | 78/87; qwen 83/87 | No, qwen won |
| **DeBERTa zero-shot** | Sorts with no training | Finding claims | 4 of 10, no false alarms | No |
| **DeBERTa NLI** (cross-encoder) | Does sentence A support or contradict B? | Yes/no judge | 13/30 | No |
| **ms-marco MiniLM** (cross-encoder reranker) | Scores how well a text fits a question | Choosing a column | 24/40; qwen 34/40 | No |
| **bge-reranker-base** (cross-encoder) | Same | Choosing a column | 20/40 | No |
| **Calibrated log-probability** (a method) | Reads how sure qwen is, and removes its natural lean | Yes/no judge | 22/30; best earlier version 19/30 | Not in the best submission |
| **spaCy** (grammar tool) | Splits sentences, finds verbs | Splitting questions, tagging rules | Splitting stayed weak | No |

**What they taught us**

1. **A small trained model can beat a bigger general one on a narrow job.** SetFit is about 100 times smaller than qwen and picked the calculation better on questions from a writer it had not seen.
2. **The training task must match your task.** NLI learned "does this sentence follow from that one?". Our rules were instructions, such as "average only rows with a band". So it failed, and more tuning would not have fixed that.
3. **We used cross-encoders for the wrong job.** Rerankers are made to reorder text passages. We tested them on short column names and dropped them. We never tried them on the search step in the final system, where Fahari and DareAdekunle used them.
4. **Fresh tests matter.** On group questions the reranker beat qwen 15 to 12 on questions we had seen, then lost 11 to 14 on fresh ones.
5. **Our training and test questions were written by AI.** They may sound alike, so our scores may be too kind.
6. **The models were fine; they were solving a step that better teams did not need.** Once there is a toolkit per dataset, plain code can match most questions to the right calculation.

### How the score works

- Each part of a question earns `0.8 × correct + 0.2 × correct × evidence`.
- If the answer is wrong, good evidence earns **zero**.
- The three domains (transport, greenery, buildings) count equally.
- The heaviest question is worth about **21 times** the lightest.

---

## 4. The bottlenecks we never solved

Biggest first. The order is my reading; the counts are measured.

### 4.1 The model answered without seeing the data

- Tables: column names, row count, first 3 rows. Values were cut at 30 characters.
- **475 of 600** questions, 77% of the weight, have table-like files.
- **185** questions, about a third of the weight, include at least one file type we never opened: GeoTIFF, LiDAR, images, IFC, zip, SQLite, GeoPackage, GML.

It is like asking someone "how many students passed?" and showing them the first three names on the register. No clever wording fixes that. Only counting the register does.

### 4.2 The calculating code never reached the final system

We had code that counts and filters exactly. It needed the model to choose correctly every time: the kind of calculation, the column, the value, the direction. Our test results were roughly 80% to 95% on the steps that worked best.

Steps in a chain multiply. Four steps at 85% each give `0.85 × 0.85 × 0.85 × 0.85 = 0.52`. Four good steps make a coin toss. **We improved each step and never measured the chain.**

### 4.3 Facts from code only help if they answer the question

On 9 Dec we added code facts and the score fell. I checked 10 of the 94. The hand-made Dublin facts I checked were right. The automatic ones, 41 questions, were nonsense: true numbers about the wrong thing. That upload also shortened evidence on 407 other answers, so we cannot say how much each change cost.

The other team also lost points with generic table facts. They gained when they wrote facts for each dataset.

### 4.4 No test of the whole system

- We had tests for many small parts. We had none for "question in, final score out".
- We never ran the final system on the 9 example questions before uploading.
- So the leaderboard was our only real test, and we first used it properly on 8 Dec.

### 4.5 The answers lean to "No" and "the sources do not say"

In our best file:

| Pattern | Count |
|---|---|
| Answers that start with "No" | 306 of 600 |
| Answers that start with "Yes" | 10 of 600 |
| Answers saying the sources do not contain it | about 215 (rough count) |
| Questions asking for a number, answer has no digit | about 147 (rough count) |

This follows from 4.1. A model that cannot see the data says "not shown". It is a symptom; the illness is missing facts.

### 4.6 Questions with several parts

At least 149 questions contain two or more question marks. We gave one short answer, about 25 words. Our splitter got 15 of 40 right. The second-call check was meant to help, but we never finished or scored it.

### 4.7 Computing power

- The laptop took up to 2 minutes per question. The other team reports about 7 seconds on a newer Mac.
- A full run took most of a day. Theirs took 70 minutes, so they could try an idea, see the result and try again the same day.
- Colab credits ran out at 230 of 600. The laptop was unplugged once.
- We sent questions one at a time. Batching software such as vLLM is built for many at once.

### 4.8 A silent bug

Fourteen prompts were too long. Ollama cut off the front without an error, and the question was in the front. The model answered without knowing what was asked. We found it only by measuring prompt length.

---

## 5. Same model, different result

This is the most useful comparison we have. Team repo: [DareAdekunle/ieee_hackathon](https://github.com/DareAdekunle/ieee_hackathon).

| | Us | Them (self-reported) |
|---|---|---|
| Model | qwen3.5:2b | qwen3.5:2b |
| First full answer file | 8 Dec | 24 Nov |
| First full score | 0.1004 | 0.1487 |
| Next step | More text in the prompt | Facts computed by code, per dataset |
| Four days after the first score | 0.1223 | **0.4730** |
| Best | 0.1223 | 0.775 (clean run) |

**Their baseline was almost as weak as ours.** The gap came afterwards:

1. Code opened the raw files, including rasters, LiDAR and 3D models.
2. Code computed the numbers for each dataset.
3. The prompt held a short block of labelled facts with one line marked `ANSWER:`.
4. The model turned that line into a sentence.
5. They looked at which dataset lost the most points and worked on that next.

They also tried Granite 2B, Llama 3.2 3B and Qwen2.5 3B. All did worse on their tests. Swapping models would probably not have saved us.

**Where they warn others.** Their best raw number, about 0.79, included hand-written document answers. They removed those to follow the rules. They also note that many of their rules are tied to question wording. Copy the method and leave that part.

Other public repos:

| Repo | Approach | Reported |
|---|---|---|
| [alexchilton/genai4good](https://github.com/alexchilton/genai4good) | Computed facts, then a small model fine-tuned to write code | 0.0997 → 0.6347 |
| [abcreativeakshay](https://github.com/abcreativeakshay/genai-for-good-challenge-cities-edition) | Plain search in the first days, then found that models saw only the first rows | 0.2217 early |
| [henryantwi](https://github.com/henryantwi/genai4good-pristina-transit) | Model plans, tools compute, model writes, rules check | not stated |
| [ther-ali](https://github.com/ther-ali/Zindi_Project) | Model writes Python against tools, up to 2 repairs | code ran cleanly on 383 of 600 |

Look at the second one: they started at **0.0997**, almost exactly our 0.1004. A baseline of 0.10 was a normal start. We started it too late.

See section 5b for the teams higher up.

---

## 5b. The teams near the top (added later on 15 Dec)

**How I found them.** Public search on GitHub and the web for the competition name. I found only teams that chose to publish. All scores are self-reported.

| Team | Public score they report | Method |
|---|---|---|
| [Fahari](https://github.com/okech-christopher/fahari-portfolio), Nairobi | **0.971, rank 1** on 7 Dec. Started at 0.187 on 7 Nov, 8 uploads | Keyword + meaning search + reranker, calculation tools run first, every citation checked by code, says "not enough evidence" when needed. Code promised, not published yet |
| [Keystats](https://github.com/CodeWithEugene/GenAI-for-Good-Challenge) | **0.9435, rank 28** on 12 Dec | One toolkit per dataset family, about 30 of them. Same Qwen3.5-2B model |
| [SohaibAShah](https://github.com/SohaibAShah/GenAI-for-Good-Challenge-Cities-Edition) | 0.680, rank 33 on 21 Nov | Solvers per dataset. 0.044 → 0.486 in one day. Some answers are typed into the code, which the rules forbid |
| [Barde-S](https://github.com/Barde-S/genai-cities-solution) | not stated | Family tools for 585 of 600; 583 needed no model call. Full run 9.4 minutes on Kaggle |

Keystats recorded the board on 12 Dec: first **0.985**, tenth **0.959**.

### The most important log: Keystats

| Their change | Score |
|---|---|
| Code computes facts, Qwen writes the answer | 0.7156 |
| **Code also writes the answer sentence** (592 of 600) | **0.9036** |
| Later fixes by the team | 0.9329 |
| Better evidence lines only | 0.9435 |
| Rewording answers that already worked | went **down**, 0.922 |

Their reason for the second step: the right figures were already in the prompt, and the 2B model dropped or garbled them.

### What we missed

1. **One toolkit per dataset family.** The 600 questions come from about 30 families. Zindi staff allowed reusable tools shaped by the Test sources on **13 Nov**. We wrote that down the same day (O1). Later I read "review may use different datasets" as "no per-dataset code" and steered us to one general system. That was too strict, and it cost us most.
2. **Let code write the sentence.** We did reach this idea: DL-009 on 3 Dec says code writes every number. But we reached it ten days before the end, after weeks of teaching a 2B model to choose, judge and write. It never covered enough questions.
3. **The 250 KB limit was not real.** It came from one participant's report. We marked it "unconfirmed" and never tested it. Keystats scored with files of 415 to 593 KB, and another team with 795 KB. We cut evidence and kept answers short for nothing.
4. **Evidence decides places near the top.** Better evidence alone gave Keystats about +0.011.
5. **Missing pieces score zero.** They wrote a checklist for each question: every number, name, verdict and reason it must contain.
6. **Check offline, upload rarely.** Some leaders were above 0.96 after 2 or 3 uploads.

**A caution.** These scores are from the public board. Toolkits made for known questions may do worse on fresh questions, which the organisers can test. Per-dataset tools are allowed. Typed-in answers and question-ID lookups are not.

**What this changes in section 9:** add rule 13, *list every assumption marked "unconfirmed" and test the cheap ones in week one*; and rule 14, *if code already knows the answer, let code say it*.

---

## 6. What I (Claude) got wrong

You were new to this, so you relied on my advice. These are mine:

1. **I did not push for a full baseline in week one.** This cost the most.
2. **I recommended finishing one family at a time.** It produced two zeros. I noticed the coverage problem only on 4 Dec.
3. **I let us spend 17–25 Nov on choosing the kind of calculation.** About 50 variants on 40 questions is too much polishing on too small a test.
4. **I built automatic facts without checking a sample first.** Ten minutes of reading would have shown the nonsense.
5. **I changed several things in one upload,** so we could not learn cleanly from the drop.
6. **My time estimates were often wrong,** and you planned your days around them.
7. **I missed the cut-off prompts** until 9 Dec.
8. **I turned a permission into a ban.** Staff allowed dataset tools on 13 Nov; I steered us away from them.
9. **I kept the 250 KB limit** without testing it.
10. **I did not check early what other teams had published.** Some of those repos would have shown us the path.

**The lesson for you:** an AI assistant is good at building what is in front of it. It can build the wrong thing very neatly. Ask it every few days: *"What is our score now, and is this the fastest way to raise it?"*

---

## 7. What went well

- The score moved from 0 to 0.1223 in one week once the whole system ran.
- The central design decision was correct.
- 224 automatic tests pass.
- Decisions were written down with reasons. That is why this honest review is possible.
- We followed the rules: no hand-written Test answers, no tuning on Test.
- We found the reason for the 0.0807 drop and went back instead of defending it.
- You asked "why are you so hesitant?" and "are you sure qwen can pick a column?" Those were the right questions, and I should have listened sooner.

---

## 8. The Lions: important things you did not ask about

### Lion 1: Baseline first
A baseline is the simplest system that answers **everything**. It is ugly, and it tells you where you stand. Without it, you cannot know whether work is helping.

### Lion 2: Your own scoreboard
Before improving anything, build a small exam that gives a score like the real one. Nine examples are too few, so you write more: take files you are allowed to use, write questions, compute the answers with code. The other team built 219 such questions.

### Lion 3: A local score can also lie
Their local tests predicted gains that the leaderboard did not show, at least three times. One of their measures rewarded answers that simply listed many numbers. So check often that when your score rises, the real one rises too.

### Lion 4: Small tests are noisy
We got 32 of 40 on one test. That looks like 80%, but with only 40 questions the true value could be anywhere from about 65% to 90%. Choosing between 31 and 32 out of 40 is choosing by luck. Try 50 variants and one will look good by chance.

### Lion 5: Leaderboard noise and overfitting
The same code run twice gave the other team 0.75 and 0.775. A change of 0.01 may mean nothing. If you keep choosing whatever the public board likes, you can fit its hidden sample and drop on the final one. Some published studies find this happens less than people fear, but with a small public sample the risk is real.

### Lion 6: Look at the data first
Experienced people spend the first days on questions like these: which file types, how big, which datasets have the most questions, which carry the most weight? We had a 21-times difference in question weight and never used it to choose work.

### Lion 7: Error analysis
Take 30 wrong answers. Write one reason beside each. Count the reasons. Fix the biggest. This dull table beats most clever ideas. It would have shown "never saw the data" on the first day.

### Lion 8: Critical path
Ask: *what must work for any score to exist?* Reader → search → model → file. Build that thinly, end to end. Improve parts later. Engineers call it a walking skeleton.

### Lion 9: One change at a time
If you change two things and the score falls, you have learned almost nothing. Our 9 Dec upload is the example.

### Lion 10: Speed of learning
The team that runs 30 experiments usually beats the team that runs 5. So a faster run is a feature. Plan computing power in week one: Kaggle, Colab, saving progress, splitting work across machines, batching.

### Lion 11: Context engineering
More text helped us (0.10 → 0.12), because we began with almost nothing. But for small models the other team found the opposite later on: a **short** block with the right facts beats a long one. Aim for the right text, not the most text.

### Lion 12: Test the search alone
If the right paragraph is not in the prompt, the model cannot answer. Measure "was the needed passage among the top 10?" (recall@10). We never did for the final system. Usual improvements are keyword search plus meaning search, then a **reranker** that reorders the results. The other team's reranker lifted recall from 0.51 to 0.58.

### Lion 13: Letting the model write code
Instead of picking from a menu, the model writes a small program, code runs it, and errors go back for repair. You can run several attempts and take the majority answer. It is strong but small models break often, and you need a safe place to run the code (a sandbox).

### Lion 14: Fine-tuning
You can teach a small model your exact task with examples. LoRA is the cheap way: it trains a small add-on and leaves the main model alone. One team used it on permitted data to reach 0.63. We never tried. I would still put it **after** computed facts, because training cannot show the model data it never sees.

### Lion 15: Examples in the prompt
Showing two or three solved examples can help a small model. One team's writer got 6 of 8 with examples and 2 of 8 without. For another team, examples hurt. So test it.

### Lion 16: Calibration
When a model says "90% sure", is it right 90% of the time? Usually not without adjustment. Our yes/no judge had this problem, and so does any AI used as an examiner.

### Lion 17: Data leakage
Leakage is when the answer sneaks into your system or your tests. Examples are hand-written Test answers, or tuning on the same 40 questions and then reporting that score. It can get you disqualified. It can also make you believe a system that fails in real life.

### Lion 18: Reproducibility
Organisers may run your code. One command should rebuild the file from a clean machine, with fixed versions and a recorded commit. We froze settings and versions. We never did a full rebuild from zero.

### Lion 19: Security
Keep tokens in Secrets, never in a notebook cell. Give them read-only rights. Never run code from a model or a downloaded file without limits around it.

### Lion 20: Licences
"Free to download" does not mean "free to use in a product". Some Qwen2.5 3B weights have a research licence. Check before you build.

### Lion 21: The forum and public repos
Reading the forum, the webinar and public GitHub repos is part of the work. Plan a fixed time for it each week. Check that using what you find is allowed.

### Lion 22: The proposal
Zindi was only half of Phase 1. There was also a written proposal, due 13 Dec, judged on use case (20%), impact (25%), team (20%) and technical approach (35%). **I have no record of whether you submitted it.** Our notes barely mention it, and I should have raised it. Always list every deliverable on day one.

### Lion 23: Teamwork
Two people should mean two lanes, for example one on files and facts, one on scoring and error analysis. Our history does not show a clear split. Agree on it early and meet briefly, often.

### Lion 24: Energy
You worked nights around a job. Tired people, and the assistants helping them, keep polishing what is familiar. Put a checkpoint in the calendar: "if X has not raised the score by this date, we drop it." One team's rule was to stop after three failed attempts.

---

## 9. Rules for next time

1. **Week one ends with a full submission,** even a bad one.
2. **Build the exam before the student:** local score first, improvements second.
3. **List file types and question weights** before choosing what to work on.
4. **Read 30 wrong answers** before each new idea.
5. **Open what the model actually sees.** Print five full prompts and read them.
6. **Code calculates. The model writes.** Put the fact in the prompt with a clear label.
7. **One change per upload.** Write down what you expect before you send it.
8. **Three failed tries, then move on.**
9. **Use the uploads.** An unused one teaches nothing.
10. **Make runs fast** before making them clever.
11. **Never trust a silent system.** Log prompt length, cut text and empty answers.
12. **Ask weekly:** "If the competition ended today, what would we score?"

### If we could start again

| Stage | Work | Move on when |
|---|---|---|
| 1 | Simple baseline on all 600, one upload | There is a real score |
| 2 | Local exam + table of file types and weights | Local score roughly follows the board |
| 3 | Readers for every file type | No question has an unopened file |
| 4 | Computed facts per dataset, heaviest first | Each one raises the local score |
| 5 | Multi-part answers, evidence, search for documents | Gains become small |
| 6 | Fine-tuning or several attempts with voting | Only if time remains |
| 7 | Clean rebuild, choose two finals | Same file from one command |

We did parts of stage 4 first, then stage 1 at the end.

---

## 10. What to learn, in order

| # | Learn | Practise it on this project by |
|---|---|---|
| 1 | Evaluation and error analysis | Reading 30 of our answers and tagging why each is weak |
| 2 | pandas or DuckDB on messy files | Answering 10 questions by hand with code |
| 3 | Basic statistics: samples, ranges, luck | Working out the range for 32 of 40 |
| 4 | Search: keyword, meaning, reranking, recall@k | Measuring recall on our PDF questions |
| 5 | Model serving: tokens, context, batching, vLLM | Timing 20 questions on Ollama and on vLLM |
| 6 | Code-writing agents and sandboxes | Letting qwen write one DuckDB query, with repair |
| 7 | Classic ML: train/validation split, cross-validation | An easy Zindi or Kaggle table competition |
| 8 | Fine-tuning with LoRA | One small task with data you made |

Number 7 matters. This was a hard first competition: language models, maps, 3D files and PDFs all together. A plain table competition teaches the basic loop much faster.

**The best exercise:** take one dataset, compute its facts with code, put them in the prompt, and compare with our old answers. That is the step we missed, and doing it once by hand will teach you more than this document.

**For your CV.** Say it honestly: *"Built a question-answering system over 600 city-data questions with a 2B model; scored 0.12; wrote a post-mortem showing why."* Then do the exercise and add what changed. People who can explain a failure clearly are easy to trust. Keep the competition data private and check the rules before making the repo public.

---

## 11. Sources

**Competition:** [Zindi page](https://zindi.world/competitions/GenAI-for-Good-Challenge) · team repos linked in section 5

**For further reading:**
- Table questions and small models writing programs: [Table-R1](https://arxiv.org/html/2506.06137v1)
- How hard multi-step data questions are, even for large models: [DABstep](https://huggingface.co/blog/dabstep)
- Better search with keywords, meaning and reranking: [Contextual Retrieval](https://www.anthropic.com/engineering/contextual-retrieval)
- Context length in Ollama: [Ollama docs](https://docs.ollama.com/context-length)
- Speed of vLLM and Ollama: [Red Hat benchmark](https://developers.redhat.com/articles/2025/08/08/ollama-vs-vllm-deep-dive-performance-benchmarking)
- Checking an AI examiner: [LLM judge calibration](https://mlflow.org/articles/llm-judge-calibration/)
- Testing too often on the same data: [The reusable holdout](https://research.google/blog/the-reusable-holdout-preserving-validity-in-adaptive-data-analysis/)
- How much leaderboard overfitting really happens: [Meta-analysis of Kaggle competitions](https://papers.nips.cc/paper/9117-a-meta-analysis-of-overfitting-in-machine-learning)

**Our own records:** [DECISIONS_LOG](DECISIONS_LOG.md) · [ARCHITECTURE_DECISIONS](ARCHITECTURE_DECISIONS.md) · [STATUS](../STATUS.md)

**Not known:** our final rank; how most of the top 10 worked (only one team that says it was in the top 10 has published anything, and not its code); how many questions are in the public board; whether the second-call check would have helped; our final system's result on the 9 example questions (started on 15 Dec, stopped before it finished).
