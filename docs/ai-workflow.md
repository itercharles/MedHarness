# The AI-assisted CR workflow

How a change request becomes a design and then code: with the coding agent you already use, or unattended in CI. Every step is a separate command, so you can run it by hand or wire it into CI.

## With the coding agent you already use

`build plan --prompt` and `build code --prompt` print the stage (its steps and this CR's DHF context, exactly what the CI agent is given) for an agent that is already running, and start nothing. `build plan --prompt` then asks the agent to have the design reviewed by a fresh subagent running `build plan --review --prompt`, the review a model run gives its own design. `init` writes the section below into `AGENTS.md`, which most coding agents read, and a `CLAUDE.md` that imports it. A project that predates it adds the section by hand:

```markdown

## Design History File

This repository keeps its Design History File in `DHF/`, checked by MedHarness.
A change to what the product does is not finished until its DHF is.

- **Start a change:** `medharness item create --type CR --data '{"title": "…", "description": "…"}'`,
  then `medharness item transition CR-NNN design`.
- **Name it:** work on a branch `develop/CR-NNN` and start the pull request title with `CR-NNN:`.
- **Design it:** run `medharness build plan --cr CR-NNN --prompt` and do what it says. Then show the user
  the design and wait for their approval before any code is written.
- **Build it:** once the design is approved, `medharness item transition CR-NNN develop`; then run
  `medharness build code --cr CR-NNN --prompt` and do what it says.
- **Check it**, and fix what they report:
  - `medharness verify dhf`
  - `medharness verify impact --cr CR-NNN --code-path src/`
  - `medharness verify tests --cr CR-NNN --junit <results>`
- **Close it:** `medharness item transition CR-NNN completed`.

Go through `medharness item` for every DHF question and change, inside a CR or not:

- **Read** with `medharness item list --type <TYPE>` and `medharness item get <ID>`;
  `get` includes every ID the item links to.
- **Write** with `medharness item create|update|transition`, never by editing the
  files under `DHF/`: these check the schema before writing, allocate IDs, enforce
  the lifecycle, and change only the fields you pass.
- After any change, run `medharness verify dhf`.

Work locally. Do not push, open an issue or a pull request, or start a workflow unless you are asked to use CI.
```

Then ask your agent to "open a CR for the PDF export and update the DHF". It creates the CR, runs `build plan --cr CR-015 --prompt`, and does what it says.

## The stages

**`build plan --cr CR-001`** is the design. It triages the CR, works out what the change touches and what it leaves alone, writes the items that need to change, and records the analysis on the CR: `impact_analysis`, `implementation_notes` (the CR's summary, a few sentences), `affected_items`, `reviewed_items`, `affected_risk_items`, and `triage_result` when it rejects. The plan for the code goes in `docs/reviews/CR-001-Implementation-Plan.md`, outside the DHF: it is working material for `build code`, reviewed with the design, and the code and its pull request carry it once built. Before it finishes it checks that record, and fails the run, after one fix pass, when it is incomplete or names an item the DHF does not have. A finding `verify dhf` only warns about, such as another CR's open follow-up, does not fail it; uncovered items are the exception, since closing them is the design's work. A second model then reviews the design and writes `docs/reviews/CR-001-Design-Review.md`; a Needs Revision verdict sends it back for a fix. Under `--prompt` the running agent hands the review to a subagent with `build plan --review --prompt`. A CR that triage rejects stops there: no design, `outcome: rejected`, exit 1, the reason in `errors`.

**`build code --cr CR-001`** follows `docs/reviews/CR-001-Implementation-Plan.md` (it refuses a CR without one, naming `build plan`), adds to the CR's summary how the build differed from the plan, if it did, writes the code, tags tests with `@links:<ITEM_ID>`, and runs a review loop. `artifacts.files_changed` lists the code changed on the branch; `MEDHARNESS_CODE_PATHS` (e.g. `src/,lib/`) narrows it.

Each run that changes something adds one entry to the CR's `ai_runs`: the stage, the date, the model, and the items (`plan`) or files (`code`) it changed, with the pull request number under `--pr`. The change request specification lists them. An agent that drafts from `--prompt` in its own session is not recorded, so the list says what MedHarness drafted, not that no AI was involved. A CR type that does not declare `ai_runs` still runs; the run warns that it was not recorded.

Neither moves the CR's state. Move it with `medharness item transition`, by hand or from your workflow; `cr.yaml` says which moves exist and what each requires. The CR type must declare the six fields above: a project that drops one gets an error from `verify dhf`, and the stages refuse before any model runs.

The details of what `build plan` checks, and the warnings it gives (a created item that reads like an existing one, an item that grew by more than 40 lines, test points left unchanged), are in its prompt and in [interface.md](interface.md).

### The impact record

`build plan` writes this; a person writing it by hand uses the same shape. `verify impact` checks it against the branch.

```yaml
impact_analysis:
  assumptions: ["how an ambiguity in the CR was resolved"]
  anchors:      # where the change lands; each changed or in reviewed_items
    - {id: SRS-001, evidence: "tests/test_dose.py links SRS-001"}
  unchanged:    # one per reviewed_items entry, unless a design item covers it
    - {id: SYS-001, reason: "the system requirement already allows the factor"}
    - {id: SWDD-002, covers: [SRS-002, SRS-003], reason: "the export does not read the factor"}
  created:      # one per item the CR created
    - {id: SRS-014, reason: "no existing requirement covers export"}
  dimensions:   # all nine, once each
    - {dimension: requirements, verdict: required, reason: "SRS-001 now scales by the factor", items: [SRS-001]}
    # product, architecture, risk, soup, test, regulatory, security, usability
```

A design item that did not change may name in `covers` the requirements it implements that its reason also holds for. They stay in `reviewed_items`; only the sentence is shared. `covers` on another type of item, on a design the branch changed, or naming an item the design does not implement fails. The command `verify impact` prints never fills it in.

A verdict is `required`, `not_required` or `follow_up`. A `follow_up` stays in view: `verify dhf` warns, never blocking, about each one of a completed CR that no CR takes up, and a CR takes one up by naming it on the same dimension, `follows_up: [CR-064]`, which `verify impact` checks names a real follow-up. A changed item of a type with a dimension (CRS and UC: product; SYS and SRS: requirements; SYSARCH: architecture; RISK and RCM: risk; SOUP: soup) must be listed under a `required` dimension. Every reason and piece of evidence needs at least three words, and a placeholder such as `TODO` is refused.

## Closing a CR

Before the merge, on the branch:

```bash
medharness --dhf DHF verify impact --cr CR-001 --code-path src/
medharness --dhf DHF verify tests --cr CR-001 --junit test-results
medharness --dhf DHF verify dhf --strict
```

The [`change-check` job](ci.md#setting-up-ci) of the CI recipe runs the first two for any branch named for its CR. Run `verify tests --cr` again on `main`, where the tests re-run against whatever else landed.

`verify impact --cr` also warns, never blocking, about items that changed together with this CR's items or code files in past CRs and that it neither changes nor reviews: `SRS-014: changed with SRS-010 in 3 of 4 past CRs (CR-050, CR-061, CR-067); CR-072 neither changes nor reviews it`. A pair counts when it changed together in at least two past CRs that were at least half of those that changed the item or file. Past CRs are read from the base branch's first-parent history, by the CR ID in each commit subject (which a squash merge of a PR titled with its CR gives); commits naming no CR, and CRs that changed more than 60 code files or 30 items, are left out. An item that an error of the same run already asks about, or that the CR lists in `affected_risk_items`, is not named. SOUP items are neither named nor counted: they change with a version pin, which `verify soup` checks against the dependency manifests. A shallow clone gets one warning that history was not read. `build plan` reports the same warnings, and asks the model to examine each.

It warns in the same way when a requirement changes under one that has risk controls, and the CR names none of those controls or their risks. A control linked to the software requirement that carries it out (`implements: [SYS-004, SRS-012]`) needs no such hint: changing that SRS without naming the control fails.

`verify dhf` also warns, never blocking, when a sentence of an item repeats one of its parent's almost word for word (`WARN [repeats]`): an SRS that restates its SYS adds nothing a tier lower. Say what the item adds, or remove the sentence; an SRS that only repeats its SYS can go, since an SWDD can implement the SYS directly. A sentence of eight words or more counts when at least 85% of its words match a parent sentence's, in order. `build plan` sends the model back for a repeat in an item it wrote, and leaves those in items it did not touch to the warning.

`verify tests --cr` judges only the items this CR touched, so the CR is not charged the DHF's other gaps. It requires the CR to carry what its type requires of the move to `completed`, whatever state it is in, so it can block the merge while the CR is still in `develop`, and it fails a CR whose state cannot move to `completed` (one left in `design`), naming the `item transition` it still needs, so that the close-out on `main` does not fail after the merge. Those are, by default, `implementation_notes` (non-empty), `affected_items` and `affected_risk_items` (explicit lists, `[]` allowed); `item transition CR-001 completed` refuses on the same criteria. Every requirement in `affected_items` needs a `verification_method`, and one declaring `Test` needs passing JUnit evidence for each declared test point; one verified only by Inspection, Analysis or Demonstration needs no test, but fails if a test linked to it fails.

Approval is not their question. During development it is the review of the pull request, under your team's rules. At release the documents are signed and [`verify approval --release`](ci.md#signing-a-release) checks that.

## Wiring it into GitHub Actions

MedHarness does not interpret GitHub events; the workflow's own `if:` does. A sketch, with branches named `design/CR-NNN` and `develop/CR-NNN`:

```yaml
on:
  issues:
    types: [labeled]
  workflow_dispatch:
    inputs:
      cr:    { description: "CR ID, e.g. CR-012", required: true }
      stage: { type: choice, options: [plan, code], required: true }
  pull_request_review:
    types: [submitted]

permissions:
  contents: write
  pull-requests: write
  issues: read

jobs:
  intake:           # labelling an issue `cr` opens a CR from it and drafts the design
    if: github.event_name == 'issues' && github.event.label.name == 'cr'
    runs-on: ubuntu-latest
    env:
      GH_TOKEN: ${{ github.token }}
      ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
      TITLE: ${{ github.event.issue.title }}
      BODY: ${{ github.event.issue.body }}
      ISSUE: ${{ github.event.issue.number }}
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - run: pip install medharness && npm install -g @anthropic-ai/claude-code
      - run: |          # the issue text reaches the shell through env only, never ${{ }}
          DATA=$(jq -n --arg t "$TITLE" --arg d "$BODY" '{title: $t, description: $d}')
          CR=$(medharness item create --type CR --data "$DATA" | jq -r .id)
          medharness build plan --cr "$CR"
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git checkout -b "design/$CR" && git add -A && git commit -m "design/$CR"
          git push origin "design/$CR"
          gh pr create --head "design/$CR" --title "$CR: $TITLE" --body "Closes #$ISSUE"

  start:            # a person starts a stage by hand; there is no PR yet
    if: github.event_name == 'workflow_dispatch'
    runs-on: ubuntu-latest
    env:
      GH_TOKEN: ${{ github.token }}
      ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
      BRANCH: ${{ inputs.stage == 'plan' && 'design' || 'develop' }}/${{ inputs.cr }}
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - run: pip install medharness && npm install -g @anthropic-ai/claude-code
      - if: inputs.stage == 'plan'
        run: medharness build plan --cr "${{ inputs.cr }}"
      - if: inputs.stage == 'code'
        run: medharness build code --cr "${{ inputs.cr }}" --check "pnpm typecheck" --check "pnpm test"
      - run: |          # without --pr the files changed and nothing was committed
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git checkout -b "$BRANCH" && git add -A && git commit -m "$BRANCH"
          git push origin "$BRANCH"
          gh pr create --head "$BRANCH" --title "$BRANCH" --body "Opened by the CR workflow."

  revise:           # a reviewer asked for changes on a stage's pull request
    if: >-
      github.event_name == 'pull_request_review' && github.event.review.state == 'changes_requested'
      && contains(fromJSON('["OWNER", "MEMBER", "COLLABORATOR"]'), github.event.review.author_association)
    runs-on: ubuntu-latest
    env:
      GH_TOKEN: ${{ github.token }}
      ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
      BRANCH: ${{ github.event.pull_request.head.ref }}
      PR: ${{ github.event.pull_request.number }}
    steps:
      - uses: actions/checkout@v4
        with: { ref: "${{ github.event.pull_request.head.ref }}", fetch-depth: 0 }
      - run: pip install medharness && npm install -g @anthropic-ai/claude-code
      - run: |          # --pr: revise from the reviews, then commit and push to the PR
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          case "${BRANCH%%/*}" in
            design)  medharness build plan --cr "${BRANCH#*/}" --pr "$PR" ;;
            develop) medharness build code --cr "${BRANCH#*/}" --pr "$PR" --check "pnpm typecheck" --check "pnpm test" ;;
          esac
```

- **Let the workflow open pull requests.** Turn on **Settings → Actions → General → Allow GitHub Actions to create and approve pull requests**; without it `gh pr create` is refused, whatever `permissions` says.
- **The stages run the `claude` command**, which the sketch installs and gives a repository secret, `ANTHROPIC_API_KEY`. With another provider ([architecture](architecture.md) says how to choose one) leave the install out and pass that provider's key.
- **Check out full history** (`fetch-depth: 0`) wherever a job runs `build plan|code`: they compare the branch with where it left its base, and a shallow clone cannot reach it. The base is the PR's target branch with `--pr`, otherwise `origin`'s HEAD, else `origin/main`, or the local `main` when the repository has no remote; `--since-ref REF` overrides it. During a merge of the base that is not committed yet, what it brings in is not counted as the branch's change.
- **Make `build code` pass your tests.** `--check CMD` (repeatable) names commands the code must pass. MedHarness runs them itself when the model is done and sends a failure back for a fix (two attempts); if one still fails the run exits non-zero and `--pr` pushes nothing. The job needs the project's toolchain installed. Without `--check`, nothing enforces the commands.
- **An issue is the agent's instructions.** `intake` turns an issue's title and body into the CR, so label only issues whose text you would hand to an agent with a shell. PRs opened with `github.token` start no workflows: give `gh pr create` another token if the PR's own checks should run.
- **`--pr` is CI; without it, local.** Without `--pr` the stages change files and commit nothing. With `--pr N` they revise when a reviewer has asked for changes on the PR's current commit, then commit and push to its branch; the job needs git's user configured and a token that can push. The agent never commits: if it does anyway, its commits are undone, the changes kept, and the answer carries an `agent_commits_undone` warning.
- `artifacts.items_changed` and `files_changed` are the whole branch against its base, not what one run added. `build plan` records `items_changed` as the CR's `affected_items`.

Read [ai-security.md](ai-security.md) before giving model credentials to a runner.
