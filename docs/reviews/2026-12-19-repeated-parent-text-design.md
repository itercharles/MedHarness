# Design: `verify dhf` warns when a sentence repeats the parent's (#541)

Status: accepted by the owner, 2026-12-19 (all three decisions as recommended); implemented.

## The problem

An SRS can restate its SYS, or a SYS its CRS, almost word for word. Such a sentence adds
nothing a tier lower: the requirement it claims to refine is the one above it. The design
prompt and the design review already ask, sentence by sentence, whether a requirement
*adds* to its parent or *repeats* it. Nothing mechanical checks, though, and items written
before that question existed, or that got past the reviewer, still repeat.

## What ContourLab's DHF shows

Measured on ContourLab-dev, 2026-12-19:
- **Scope:** 166 links between an item and its parent (CRS→UC, SYS→CRS, SRS→SYS, SWDD→SRS), and 2,042 sentences of eight words or more on the child side.
- **Measure:** each child sentence is compared with every sentence of its parent, as the share of the same words in the same order (`difflib.SequenceMatcher` on lower-case words).

**Comparing whole items misses the case the issue cites.**
- Before ContourLab's CR-053 split it, SRS-010 had 21 sentences. One of them repeated SYS-006 at 0.88.
- Scored as a whole, the item matched SYS-006 at 0.20, well below any useful threshold.
- So the check compares sentences, not items.

**At the sentence level there is a clear gap:**

| Score | Sentences | Items | What they are |
|---|---|---|---|
| ≥ 0.90 | 4 | 2 | SRS-015 restates SYS-008 in three sentences, with "system" changed to "client software" and "identify" to "summarize". SRS-009 restates one sentence of SYS-005. |
| 0.85–0.90 | 0 today | — | The pre-fix SRS-010 sentence (0.88) fell here. |
| 0.75–0.85 | 2 | 2 | SRS-044 and SWDD-006. Each shares a list of terms with its parent but says more. |
| < 0.75 | the rest | | Shared vocabulary only. |

A threshold of 0.85 catches all three known restatements, and nothing else in the DHF.

## Proposal

**The check**
- For every link a `required_traceability` rule in `global.yaml` declares upstream (item → parent), split the `content` of both items into sentences.
- A child sentence of eight words or more that scores 0.85 or higher against any sentence of the parent *repeats* it.
- Titles are left out: a child's title naming the same capability as its parent's is expected.
- Test points are also left out: they are a separate question for the prompt, and no data was measured for them.
- The links come from the config, not from type names, so a project with its own chain gets the check on its own links.
- **Implementation:** `difflib` from the standard library. No new dependency.
- **Cost:** ContourLab's 2,042 sentences are scored in under a second.

**The finding**
- There is one warning per item and parent, of a new kind, `repeats`:

      SRS-015: 3 sentences repeat SYS-008 almost word for word, starting "The client software shall allow a repository RTSTRUCT object to be compared…"
      Fix: say in SRS-015 what the software adds to SYS-008, or remove the sentences: medharness --dhf DHF item update SRS-015 --data '{"content": "…"}'

- `docs/ai-workflow.md`, where it describes what `verify dhf` reports, says why: a requirement that adds nothing to its parent can go. Since #542, an SWDD can implement a SYS directly, so an SRS that only repeats its SYS can be removed rather than reworded.

**Where it shows up**
- **`verify dhf`:** a warning that never blocks, even under `--strict`, like `blind` and `follow-up`.
  - A score is a heuristic. Blocking on it would push a team to reword a sentence until it scores 0.84, not to fix it.
  - ContourLab runs `--strict` in CI, so a blocking check would fail their pipeline on two existing items the day they upgraded.
- **`build plan`:**
  - The whole-DHF finding joins the advisory kinds, so the fix pass is not sent to reword old items the CR never touched.
  - On the items *this run* changed, a repeating sentence is a fix-pass error: the model is sent back to say what the item adds, or to drop it.
  - This is how a missing `verification_criteria` is already judged.
  - The design review marks *repeats* as Needs Revision. It already asks the same question, but SRS-015 and SRS-009 got past it; the check catches what the review misses, before the review runs.

## Alternatives considered

- **Compare whole items.** This misses the cited case (0.20) and every restatement inside a long item.
- **Block under `--strict`.** That makes a similarity score a release gate, and breaks ContourLab's CI on upgrade.
- **A configurable threshold.** Nothing needs it yet. One measured constant, documented, can become a key when a project shows it needs another value.
- **Embeddings or a model.** These would catch paraphrase as well as copying, but `verify` runs locally, offline and deterministically. Paraphrase is the design review's job.

## Records

- **A new SRS:** "verify dhf warns on a sentence that repeats its parent's".
  - Rated medium, as SRS-077 (the unknown-key warning) is: it never blocks, so it cannot let unverified content through.
  - Test points: a repeating sentence warns, and names the item, parent and count; a reworded sentence (< 0.85), and a sentence shorter than eight words, do not warn; `--strict` still passes; `build plan` sends the model back for an item it changed, but not for an old item.
- **No validation case:** the SRS is medium, not high.
- **CHANGELOG:** under Added.
- **ContourLab:** told when it ships. They get two warnings (SRS-015, SRS-009) and no failure.

## Decisions for the owner

1. **Sentence-level comparison at 0.85, sentences of eight words or more, `content` only.** Recommended over comparing whole items.
2. **`verify dhf` warns and never blocks, even under `--strict`.**
3. **`build plan` treats a repeat as an error only on the items its own run changed.** Recommended; the alternative is a warning there too.
