# For quality and regulatory

What MedHarness does for you, and what it leaves to you.

Every software change leaves its design-control record in the same review as the code. Before the change can merge, ordinary code, not an AI, checks that the two agree: the requirements, design, risk and test records say what the code now does. When they do not, the change is blocked and the check says what is missing. At release, the evidence is generated from those records instead of assembled by hand.

## The records it produces

`build release` writes one folder per version; `build approvals` adds the signed approval sheet. The activity is the IEC 62304 category each record supports.

| Record | File | Supports |
|---|---|---|
| Specifications: customer and software requirements, architecture, design, risk, risk controls | `specifications/` | Software requirements; architecture and detailed design |
| Plans kept in the DHF | `plans/` | The activity each plan describes |
| Traceability reports, one per configured chain (for example requirement to test, risk to control) | `traceability/` | Traceability of risk control measures; verification |
| Test evidence: the test results the release was judged on, and the verdict: passed or refused, with every error | `test-results/`, `evidence-summary.json`, and `RELEASE-REFUSED.txt` when it was refused | Verification |
| Change request specification and release baseline (included CRs, commit, tool version, release notes) | `specifications/`, `release-baseline.json` | Change control; configuration management |
| Software bill of materials, and the same in CycloneDX format | `software-bom.json`, `sbom.cdx.json` | SOUP (§8.1.2); configuration management |
| Known anomalies, each with the reason it ships open | `release-baseline.json` | Problem resolution (§9.7) |
| Hash manifest of every file in the folder | `evidence-manifest.json` | Configuration management |
| Signed approval sheet: each document, its hashes, every signature over it | `approval-sheet.html` | Change control; configuration management |

A release is refused when an included change is not completed and verified, or when an open defect has no rationale. A refused release still writes its evidence so you can read why.

## What it does not do, and what stays with you

- It is not a quality management system: no CAPA, training, suppliers or complaints.
- It does not judge whether a clinical or risk conclusion is right. It makes the judgment visible and open to challenge.
- It does not decide that a reason is true. "Reviewed, no change needed" passes when the reason says something, so the reviewer reads the reasons that matter.
- It cannot see a link nobody wrote. Two related items with no link look unrelated, so what it catches depends on your traceability links. `verify dhf` lists the places it has nothing to follow.
- A passing test is taken at its word. Whether it still checks the requirement is for a person.
- During development, approval is the review of the pull request, under your own rules. No check reads who approved it.
- At release, signatures are a person's. The tool checks that each signature is valid, from the owning role, over the current content; it does not sign for anyone.

[How far to trust the checks](trust.md) lists what it stopped in testing and what it did not.

## How the tool itself is validated

[validation.md](validation.md) states the tool's intended use, rates the risk of each command, and links its own requirements to the tests that verify them. Every release runs that suite and attaches the evidence. To show your copy behaves the same in your environment, run `medharness build validation`; see [validating your installation](adopting.md#validating-your-installation).

## Text for your software change SOP

Replace what is in brackets.

> Every software change in [the repository] is opened as a change request (CR) in the design history file, and its work is done on a branch named for that CR. The change updates the affected requirements, design, risk and test records in the same pull request as the code. The automated checks [named in the CI workflow] must pass before merge, and [the branch protection rule] prevents merging otherwise. A reviewer other than the author, [role], reviews the pull request and approves it; that approval is the approval of the change. At release, the release evidence is generated from the design history file, and each document is signed by the role that owns it, with the release itself signed by [the role that approves releases]. Open defects ship only with a recorded rationale. Records are kept [where and for how long].
