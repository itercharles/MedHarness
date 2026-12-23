# For quality and regulatory

What MedHarness does for you, and what it leaves to you.

Every software change leaves its design-control record in the same review as the code. Before the change can merge, ordinary code, not an AI, checks that the two agree: the requirements, design, risk and test records say what the code now does. When they do not, the change is blocked and the check says what is missing. At release, the evidence is generated from those records instead of assembled by hand.

## The records it produces

`build release` writes a release into one folder (`--out-dir`), with a `README.md` at its root that says what each file is, from the same table as below; `build approvals` adds the signed approval sheet. The last column names the development activity each record supports. It is a listing of what is recorded, not a claim that the record satisfies a standard's clause: that judgment stays with you.

<!-- BEGIN GENERATED: records — python scripts/generate_interface.py -->
| File | What it is | Development activity it records |
|---|---|---|
| `specifications/` | Specifications: customer and software requirements, architecture, design, risk, risk controls, and the change request specification. A CR's `ai_runs` record what `build plan` or `build code` drafted, with what model; work done by an agent outside those commands leaves no `ai_runs` | Software requirements; architecture and detailed design; change control |
| `plans/` | Plans kept in the DHF | The activity each plan describes |
| `traceability/` | Traceability reports, one per configured chain (for example requirement to test, risk to control) | Traceability of risk control measures; verification |
| `test-results/` | The test results the release was judged on | Verification |
| `evidence-summary.json` | The verdict, passed or refused, with every error and warning and the result of each check: the DHF, the tests, and the SOUP vulnerability scan | Verification; management of SOUP |
| `RELEASE-REFUSED.txt` | Present only when the release was refused: every error | Verification |
| `release-baseline.json` | Release baseline: included change requests, commit, tool version, release notes, and the known anomalies, each with the reason it ships open | Change control; configuration management; problem resolution |
| `software-bom.json` | Software bill of materials: the SOUP register and the dependency files' packages | Management of SOUP; configuration management |
| `sbom.cdx.json` | The same components in CycloneDX format | Management of SOUP; configuration management |
| `evidence-manifest.json` | Hash of every other file in the folder | Configuration management |
| `approval-sheet.*` | Signed approval sheet, added by `build approvals`: each document, its hashes, every signature over it | Change control; configuration management |
<!-- END GENERATED: records -->

A release is refused when an included change is not completed and verified, when an open defect has no rationale, or when a SOUP item has a known vulnerability it does not accept. A refused release still writes its evidence so you can read why.

## What it does not do, and what stays with you

- It is not a quality management system: no CAPA, training, suppliers or complaints.
- It does not judge whether a clinical or risk conclusion is right. It makes the judgment visible and open to challenge.
- It does not decide that a reason is true. "Reviewed, no change needed" passes when the reason says something, so the reviewer reads the reasons that matter.
- It cannot see a link nobody wrote. Two related items with no link look unrelated, so what it catches depends on your traceability links. `verify dhf` lists the places it has nothing to follow.
- It cannot tell which commit a test result came from: a JUnit file names none. It checks that the tree it judged is the commit it names, and the recipe runs the tests and `build release` in one job on one checkout. Built in GitHub Actions, the bundle names that run, so the run's record is the evidence, and the manifest's hash of the results links the two. The signed release manifest records the hash of the bundle, so the signatures cover the evidence too.
- A passing test is taken at its word. Whether it still checks the requirement is for a person.
- The `ai_runs` list records what MedHarness's own `build plan` and `build code` drafted. An agent that drafts from `--prompt` in its own session is not in it, so it does not show that no AI was involved. Who reviewed the content is the pull request approval, and at release the signature.
- During development, approval is the review of the pull request, under your own rules. No check reads who approved it.
- At release, signatures are a person's. The tool checks that each signature is valid, from the owning role, over the current content; it does not sign for anyone.

[How far to trust the checks](trust.md) lists what it stopped in testing and what it did not.

## How the tool itself is validated

[validation.md](validation.md) states the tool's intended use, rates the risk of each command, and links its own requirements to the tests that verify them. Every release runs that suite and attaches the evidence. To show your copy behaves the same in your environment, run `medharness build validation`; see [validating your installation](adopting.md#validating-your-installation).

## Text for your software change SOP

Replace what is in brackets.

> Every software change in [the repository] is opened as a change request (CR) in the design history file, and its work is done on a branch named for that CR. The change updates the affected requirements, design, risk and test records in the same pull request as the code. The automated checks [named in the CI workflow] must pass before merge, and [the branch protection rule] prevents merging otherwise. A reviewer other than the author, [role], reviews the pull request and approves it; that approval is the approval of the change. At release, the release evidence is generated from the design history file, and each document is signed by the role that owns it, with the release itself signed by [the role that approves releases]. Open defects ship only with a recorded rationale. Records are kept [where and for how long].
