# Changelog

All notable changes to MedHarness are documented in this file.

MedHarness follows [Semantic Versioning](https://semver.org/):
- **MAJOR** — breaking changes to CLI, templates, scaffold output, or public API
- **MINOR** — backward-compatible new features
- **PATCH** — bug fixes, doc corrections, non-behavioral internal changes

---

## [Unreleased]

### Changed
- `verify impact` prints one FAIL line per design item that changed code reaches, naming every unsettled item it leads to, and one per folder for files no module owns, naming every file. It printed one per item and one per file. What fails is the same; `errors` holds fewer, longer entries, each still starting with a file path (SRS-010, SRS-011, #714).
- `Tests/` is exempt from needing a module by default, like `tests/`: a change to the tests of a C# project asked for a change request. A project whose `Tests/` holds product code gives it to a MODULE, or sets `unowned_paths`.

### Added
- `verify dhf` warns about a MODULE `paths` entry that matches no file, such as a folder without its `/`, a `\`, a `./` or another letter case. Changes to the code it was meant for passed `verify impact` without a word (SRS-076).
- `verify tests` says so when a results file holds no test case, as with the formats of xUnit.net and NUnit; it only listed every requirement as uncovered.

- `build release` warns when a file a module owns changed since the previous release and reaches an item no CR in the release lists, as after a fix made straight on the main branch. It warned of items only (SRS-083). The release job of the CI recipe needs `fetch-depth: 0` for it.

### Fixed
- `verify impact` follows three changes it passed over: a file that became a symbolic link, a file whose name holds `"` or `\`, and a submodule at another commit in a module's folder, also with `ignore = all` in `.gitmodules` (SRS-010).
- An item file with an unresolved merge conflict is called that, not a YAML error.
- `verify approval --release` of a release issued earlier says to check it on its own commit. It said to rebuild it, which `build release` refuses.

## [0.114.2] — 2026-12-26

The same tool as 0.114.1, with a new introduction. No command or check changed.

### Changed
- The README, its clip and the package description say what MedHarness is for: bringing the design records of a change up to the speed of AI-written code, safely (#724, #726, #728).
- The charter's first promise is that the records keep up with the code. That a change can be trusted is the condition for it (#730).
- The demo project, `examples/pump-demo.sh`, has a branch with a change whose records are drafted and complete (#726).

### Fixed
- The README's links to the documentation work on the PyPI page (#732).

## [0.114.1] — 2026-12-25

0.114.0 was tagged and never published: a test of ours failed on the release run (#722). This is the same tool.

New warnings for what a change request can leave out without noticing, above all the risk controls that changed code reaches. None of them blocks. One thing that worked before is now refused: `item approve --release` does not sign while the release's manifest is out of date.

### Added
- `verify impact` warns when changed code reaches a requirement with a risk control, directly or through a requirement above it, and the CR names none of those controls or their risks (SRS-113, #712).
- `verify impact` warns when nothing was compared (no `--cr`, and the branch is level with its base), when the branch is named for another CR than `--cr`, and when several dimensions give the same reason word for word (#710).
- `verify dhf` warns about an item with no title, SOUP items and releases apart (#710).

### Changed
- The release's traceability reports carry their own names, show the test points each test covers, and say which items a requirement without a test of its own is verified through. The change request document names the risks and controls a change touches (#719).
- `item approve --release` refuses to sign while the manifest is out of date, and names the command to rerun. Such a signature never counted (#710).

## [0.113.0] — 2026-12-24

The warnings about what changed together in past change requests are gone, and an uncommitted merge of the base no longer counts as the branch's own change.

### Removed
- `verify impact` and `build plan` no longer warn about items that changed together in past CRs. In five CRs of the project it was tried in, no such warning led to a change (SRS-090, #706).

### Fixed
- While a merge of the base branch is not committed yet, the checks no longer count what it brought in as the branch's own change (SRS-092, #704).

## [0.112.0] — 2026-12-24

A warning about what changed together in past change requests no longer repeats what an error of the same run asks, or names a risk the change request already lists.

### Changed
- `verify impact` and `build plan` no longer name an item as changed together in past CRs when an error of the same run already asks to change or review it (SRS-090, #699).

### Fixed
- `verify impact` no longer says of a risk listed in the CR's `affected_risk_items` that the CR neither changes nor reviews it (SRS-090, #701).

## [0.111.0] — 2026-12-24

One reason on an unchanged design can cover the requirements it implements, and a past change request that changed more than 30 items no longer adds to what changed together.

### Added
- An `unchanged` entry of a CR's `impact_analysis` for a design item the branch did not change may name in `covers` the requirements that design implements and its reason also holds for. Each stays in `reviewed_items` (SRS-107, #684).

### Changed
- `verify impact` leaves a past CR that changed more than 30 items out of what changed together, as it does one that changed more than 60 code files (SRS-090, #696).

### Fixed
- `verify dhf` says of a design path that matches no file that it matches none, also when no module owns the place it points at (#694).

## [0.110.0] — 2026-12-24

A check says when a branch takes something out of its reach: a role struck from an issued release's manifest, a design narrowed, moved or deleted, a design path that matches no file. Specifications print a project's own fields of every format.

### Fixed
- `verify impact` no longer offers to exempt an unowned file that sits beside files a module owns: it names that module (SRS-095, #688).
- `verify approval --release` judges an issued release by the roles in its manifest only when the branch did not change that manifest, and `verify approval` warns of such a change. A role struck from the manifest of an issued release used to go unnoticed (SRS-103, #690).
- `verify impact` warns about an item the changed code reached before the branch narrowed a design's `paths`, moved the design or deleted it (SRS-106, #690).
- `verify dhf` warns about a design path that matches no file when it is a folder without its `/`, a pattern, or wrong only in letter case, and about a design that lists `paths` and links to no module (SRS-076, #690).
- Specifications print a project's own fields of format `number`, `date`, `datetime`, `markdown`, `url`, `item_reference` and `list`, which they left out, and a number that is 0 (SRS-100, #690).

## [0.109.1] — 2026-12-24

A design that lists only files of another module is still asked about when its own module changes.

### Fixed
- An SWDD that lists in `paths` only files of another module still describes the whole of its own. In 0.109.0 it dropped out silently when a file that another SWDD of its module names changed (SRS-010, #685).

## [0.109.0] — 2026-12-24

A changed file reaches the design that describes it in whatever module that design sits, and `verify impact` points at a design whose text names a changed file. Release documents name what they link to, and a signature made without proven presence says so. The CI recipes work as written.

### Added
- `verify impact` warns when a changed SWDD that lists `paths` names none of the files changed in its module: a file two designs share may be listed in only one (SRS-104, #672).

- An SWDD may list in `paths` a file of another module that it describes: a change to the file then reaches that SWDD and what it implements. `verify dhf` warns only about an entry no module owns, or that does not exist (SRS-010, SRS-076, #677).
- `verify impact` warns when an SWDD's text names a changed file and the SWDD is neither changed nor reviewed (SRS-105, #677).

### Changed
- A signature made with an ordinary key, not only one marked `no_touch_required`, is reported as made without proven presence. The approval sheet used to say "touch required" of such a key. It stays valid (SRS-064, #675).
- Specifications print the title of each linked item, and the files a design describes. They no longer say `Status: Draft`, which they said of a signed release too (SRS-100, #670).

### Fixed
- Files under `tests/` and `test/` need no owning MODULE by default: the first change that added a test used to fail `verify impact`. A MODULE that owns its tests still has them checked (#679).
- The CI pages name the GitHub setting and the permissions the recipes need, install the `claude` command the AI stages run, and say to preview a release before tagging it (#680).
- The design prompt no longer forbids the plan and review it asks for in `docs/reviews/` (#681).
- A mistake in `global.yaml`, a doc type or `approvers.yaml` is said in one line per file, naming the fields, instead of a validation dump; an item file that cannot be read is reported once, not three times. `docs/ci.md` shows what `approvers.yaml` looks like (#674).
- `build approvals` names the folder it searched and says to unpack the evidence there (#671).

## [0.108.0] — 2026-12-23

A changed file asks only about the designs that describe it. A signed release cannot be published with its evidence unchecked, and an issued one stays valid when the rule on who signs changes. Naming the target release on a change request no longer blocks the next release.

### Added
- An SWDD may list in `paths` the files of its module it describes. A changed file then reaches the SWDDs that name it and those that name none, instead of every SWDD of the module; a file none names still reaches them all. `verify dhf` warns about an entry outside the module or one that no longer exists (SRS-010, SRS-076, #664).
- `verify impact` warns, when a branch changes an SWDD and none of its module's files yet, which items the code will reach (SRS-101, #664).
- `verify dhf` warns about a risk control that names a requirement beside another requirement's parent (SRS-102, #665).
- The release manifest records the roles each document needs, and an issued release is judged by those, so that a changed rule no longer reopens it (SRS-103, #666).

### Changed
- `build approvals` refuses when `--out-dir` holds no `evidence-manifest.json` and the release signs one; it used to write the sheet and warn (SRS-087, #663).
- `verify impact` asks about an item once, naming the changed files that reach it, instead of once per file (#664).

### Fixed
- A CR that names its `target_release` no longer makes `verify dhf`, and every later release, fail with a traceability cycle: records about a change are no part of the design graph. `verify impact --cr` no longer asks a CR to list a release recorded on its branch (SRS-038, #669).

## [0.107.0] — 2026-12-23

The documents of a release hold your project's record, all of it, and no longer describe MedHarness. A first release no longer crashes on the impact record `verify impact` prints.

### Changed
- A specification says only what the DHF holds, and all of it. The customer requirement and architecture specifications no longer describe MedHarness itself; every field of an item is printed, among them `verification_criteria`, a module's `safety_class`, `segregation_rationale` and `paths`, and the fields a project adds; and what nobody recorded is not printed as an empty table or a zero. The empty signature block of the change request specification is gone: signatures are in the approval sheet. A template of your own in `DHF/documents/specs/` is used as before (SRS-100, #660).

### Fixed
- `build release` no longer crashes on a change request whose impact dimension lists no `items`, as in the update `verify impact` prints and in the tutorial (#659).
- `verify tests` says how many other errors there are when it fails with every requirement covered, and the fix for an unevaluated risk names the values each field takes (#661).

## [0.106.0] — 2026-12-23

A first run says what matters: the warnings every new project gets take a line each kind, not each item. `build validation` no longer fails at random on git's background maintenance.

### Changed
- `verify dhf` names the items of the same warning on one line when three or more are placeholders or have no `verification_criteria`. The JSON answer and the errors keep one per item (SRS-098, #651).
- `item transitions` also says on stderr where the item can move, and what each move still needs (#654).

### Fixed
- `verify dhf` no longer says that an item still holding placeholder text repeats its parent (#651).
- `verify impact` no longer warns that test points did not change on a requirement that has none and is tested through its children (SRS-099, #653).
- A refused `item transition` names only what that move still needs, not criteria of a move to the same state from another one (#654).
- `build validation` no longer fails at random when git repacks a case's project while it is copied (#656).
- The validation report's page header is no longer a template variable, and specifications print a verification method as text, not as a list (#652).
- `docs/importing.md` names every warning to expect, and the release examples write to `artifacts/`, which the `.gitignore` from `init` leaves out (#655).
- The README's demo clip shows what the check prints now, and `scripts/make_demo_clip.py` can draw it again (#649).

## [0.105.0] — 2026-12-23

Risks that are not evaluated are named, and a vulnerability OSV lists under several IDs is one finding. If you accepted one under each of its IDs, one is now enough.

### Added
- `verify dhf` warns about a risk whose hazard, effect, severity, probability or acceptability is blank, and names the fields. It never blocks, even under `--strict`; it becomes an error in the next major version. The severity and probability scales are defined in `docs/configuration.md` (SRS-096, #630).
- `build release` warns about files that were already in `--out-dir` and that it did not write; its manifest still covers them (SRS-097, #634).

### Changed
- `verify soup` and `build release` report a vulnerability once when OSV lists it under several IDs, with all of them and the version that fixes it. Accepting any one of its IDs accepts it (#626).

### Fixed
- `evidence-manifest.json` no longer lists itself, with a wrong hash, when `build release` runs again into the same folder (#634).
- The SBOM lists every vulnerability accepted with `ids`, not only those accepted with `id` (#645).
- The test summary attached to a release is named after the release and gives its version; in 0.102.0 to 0.104.0 both were Ubuntu's (#643).

## [0.104.0] — 2026-12-23

A first change is told everything at once. If you copied the CI recipe, copy the changed condition of its last `change-check` step.

### Changed
- `verify impact --cr` says everything it finds at once: an unreviewed parent and a risk control left out are reported even when the CR has no `impact_analysis` yet (#625).
- After its findings it prints one `item update` command that names every item the CR leaves out and keeps what the CR already records. The reasons and verdicts are `TODO`, which the check refuses, so pasting it unread does not pass (#625).

### Fixed
- `verify impact`: a changed file no MODULE owns is told about `unowned_paths`; the fixes for `affected_risk_items` no longer undo each other; the `Fix:` commands quote a DHF path with spaces (#625).
- The CI recipe no longer runs `verify tests --cr` on a `design/CR-NNN` pull request, where it always failed because a CR in `design` cannot close. If you copied the recipe, copy the changed `if:` too (#628).

## [0.103.0] — 2026-12-23

Fixes what a new project met first. If a manifest gives only version ranges, run `build soup` after upgrading: those packages now need a SOUP item.

### Changed
- In a repository with no remote, `verify impact`, `verify approval`, `build plan` and `build code` compare the branch with the local `main` (or `master`) instead of failing on `origin/main` (SRS-092, #635).

### Fixed
- `build soup`, `verify soup` and `build release` no longer leave out a Python dependency that has no exact version: it is registered with its range as written, or `*`, named in the new `warnings` of `build soup`, and listed in the SBOM without a `purl`. `requirements.txt` files included with `-r` are read. A version you record on the SOUP item is kept (SRS-069, #633).
- The requirements traceability report no longer shows every item as an orphan when a project has no use cases: its chains start at the first item type the project uses (SRS-093, #627).
- The change request specification prints each CR's impact analysis; it said "Impact assessment pending." for every CR (SRS-094, #629).
- `verify tests` says so when no test result names an item, and points at the usual cause, medharness missing from the environment that runs pytest. The README no longer suggests `pipx` (#632).
- The tutorial assesses the risk control of the requirement it changes (#631).

## [0.102.0] — 2026-12-23

A risk control can link to the software requirement that carries it out, and a change that passes over the risk controls above it is warned about.

### Added
- **A risk control may link to the software requirement that carries it out**, beside the system requirement it must still link to: `implements: [SYS-004, SRS-012]`. `verify impact` then fails a change to that SRS that leaves out the control or its risk; before, the link was refused and such a change passed (#621).
- **`verify impact` and `build plan` warn when a CR passes over the risk controls above its change:** a requirement changed under one that has risk controls, and the CR names none of those controls or their risks. It never blocks (SRS-091, #621).

### Changed
- The README opens with a demo that runs: `examples/pump-demo.sh` builds a made-up infusion pump whose change leaves a risk out, and a clip shows the check finding it.

### Fixed
- `verify impact` without `--cr` says what the branch changed, the DHF, code a module owns, or both: its summary said the DHF when only code had changed (#622).
- `verify tests` counts its uncovered test points in the summary: it said every requirement was covered while failing on one (#619).

## [0.101.3] — 2026-12-19

`build plan` stops failing a design on another CR's open follow-up. No action needed.

### Fixed
- `build plan` no longer fails a design on what `verify dhf` only warns about. The open
  follow-up of a finished CR failed every new CR's design, and the fix pass could not clear
  it; another CR's unfinished record and an unknown config key did the same. The fix pass now
  takes what blocks `verify dhf`, and uncovered items (#616).

## [0.101.2] — 2026-12-19

Commands read the DHF about ten times faster, with the same output. No action needed.

### Fixed
- Commands read the DHF about ten times faster: items are parsed with libyaml when it is
  installed, and each file's content is parsed once per process. Every lookup used to
  re-read the whole DHF with the pure-Python parser, so `verify dhf` and `build release`
  slowed with every completed CR. On a DHF of 56 CRs, `verify dhf` went from 14.5 s to
  1.3 s and `build release` from 92 s to 9 s, with the same output (#613).

## [0.101.1] — 2026-12-19

Three fixes, no action needed. The history hints stop naming SOUP items, which were the
noise ContourLab found in real use (#610).

### Fixed
- `build plan` on a branch whose diff it cannot read reports the diff error alone. It
  also used to run the checks that need the diff on an empty list, and reported the items
  the run had created as "not changed", sending the fix pass after a correct record (#604).
- `docs/agents.md`, `docs/ai-security.md`, `docs/architecture.md` and `build code --help`
  say that `build code` follows the implementation plan file, not `implementation_notes`,
  as it has since #547 (#606).
- The history hints of `verify impact --cr` and `build plan` no longer name SOUP items, nor
  start from them. A SOUP item changes with a version pin, so its past co-changes were pin
  bumps, and every CR that touched a file a bump edits was told to review it (#610).

## [0.101.0] — 2026-12-19

Three changes to the AI stages and the gates. Nothing that passed fails: the two new
checks are warnings that never block, even under `--strict`. One change needs action:
a CR designed on an earlier release but not yet built has no plan file, so `build code`
refuses it until `build plan` is run on it again (#547).

### Added
- `verify impact --cr` names items that changed together with this CR's items or code
  files in past CRs and that it neither changes nor reviews, for example
  `SRS-014: changed with SRS-010 in 3 of 4 past CRs (CR-050, CR-061, CR-067)`. Past CRs
  are read from the base branch's first-parent history by the CR ID in each commit
  subject; a pair counts at two or more CRs that are half or more of the source's; sweeps
  of more than 60 code files are left out. It never blocks. `build plan` reports the same
  warnings and its prompt asks the model to examine each. Replayed on ContourLab's 48
  CRs, about 7 in 10 hints named an item the CR did change or review (#555). Design:
  `docs/reviews/2026-12-19-history-hints-design.md`.
- `verify dhf` warns when a sentence of an item repeats one of its parent's almost word
  for word (`WARN [repeats]`), naming the item, the parent and how many sentences: an
  SRS that restates its SYS adds nothing a tier lower. A sentence of eight words or more
  counts when it scores 0.85 or more against a parent sentence, on the links the upstream
  `required_traceability` rules declare. The warning never blocks, even under `--strict`.
  `build plan` sends the model back for a repeat in an item its run wrote, and leaves one
  in an untouched item to the warning (#541). Design:
  `docs/reviews/2026-12-19-repeated-parent-text-design.md`.

### Changed
- The build plan leaves the DHF. `build plan` writes it to
  `docs/reviews/<CR>-Implementation-Plan.md`, beside the design review, and
  `implementation_notes` becomes the CR's summary: a few sentences on what it changes and
  why, rendered under "Summary" in the CR specification. `build code` follows the plan
  file and refuses a CR without one, naming `build plan`; when the build differs from the
  plan it says how in the summary. The design and code reviews read the plan file. The
  plan was 40–67% of each recent ContourLab CR file, working material the code and its
  pull request carry once built (#547). Existing CRs keep their notes; a CR designed
  before this release gets its plan file from `build plan`. Design:
  `docs/reviews/2026-12-19-implementation-plan-out-of-the-dhf-design.md`.

## [0.100.0] — 2026-12-17

The first release since 1.0 was postponed (2026-12-17) until outreach starts: the fixes
collected for after 1.0, and two changes to what the gate passes, both more lenient. A test
tags the requirement it verifies, and a CRS or SYS with no test points of its own is
covered through its children (#540). A SYS the software adds nothing to needs no SRS: its
SWDD implements it directly (#542).

Stricter than 0.99.12, so a project that passed may need to act:
- `build release` refuses a known vulnerability no SOUP item accepts (#551).
- A project that signs releases needs the quality lead's signature on the CR
  specification (#553), and a signature covers the evidence bundle, so a rerun of
  `build release` is signed again (#550).
- A lifecycle with no initial state, or a `doc_types` key in `global.yaml`, is a config
  error (#577, #576), and `verify impact` refuses a `follows_up` that names no follow-up
  to take up (#572).

### Fixed
- `verify soup` names each lockfile of an ecosystem it does not read (`Cargo.lock`,
  `go.sum`, `Gemfile.lock`…) when no `--dependency-file` or `soup-sources.yaml` names the
  sources: a Rust or Go project scanned nothing and only said "0 scanned" (#580).
- A type whose own lifecycle has no transition from `null` is refused when the config
  loads. Editing an item of it in a stable state wrote `status: null`, and the item had
  no move left (#577).
- A `doc_types` key in `global.yaml` is reported as a config error naming the file and
  where item types belong (`config/doc_types/*.yaml`), not a raw `TypeError` traceback
  (#576).
- `--dhf` is read in the case the filesystem stores it. On a case-insensitive filesystem
  `--dhf dhf` for a committed `DHF/` opened the DHF but built git pathspecs no tracked
  file matched, so `verify impact` reported every item as created (#583). A DHF below
  the top of its repository is now covered by a test.
- `build plan --review --prompt` prints the Neighbourhood section its review prompt names
  even when the CR changes no other DHF item, saying there is nothing to judge; the
  reviewer of a documentation-only CR had rebuilt it by hand (ContourLab CR-068, #574).
- `build plan` reads no verdict from a design review file that holds more than one, and
  warns that the reviewer writes the file afresh each round. It took the last verdict in
  the file, so a review written newest round first read as Needs Revision once approved
  (ContourLab CR-066, #571).
- When a project signs releases and its release type's lifecycle names no state
  `released`, `item transition` refuses every move of a REL, as `verify approval`
  already failed the branch. A REL could be moved into the renamed state unsigned (#549).
  SRS-080 T7.
- The `large_edit` warning of `build plan` and `verify impact` no longer judges records
  that grow by design: change requests, SOUP items and releases. A SOUP item that
  accepted 18 vulnerabilities warned that it "gained 56 lines" and might have taken on a
  second behaviour (ContourLab CR-055, #545).
- A `not_listed_in` criterion may name the listing items by `role` instead of by
  `type` code, and the default `cr.yaml` now keeps a released CR closed with
  `role: release`. A project whose release type has another code could reopen a
  CR that one of its releases lists (#554).
- Item text in an HTML or PDF specification reads as written: a `<` outside code that
  does not open the templates' own markup is escaped. `<min>` in a requirement vanished
  as an unknown tag, and `<script>` ran in the reader's browser (#554).
- `document_specifications` in `global.yaml` is merged per type code. Naming the
  specification of a project's own type replaced the key and dropped the twelve
  default specifications (#554).
- The plan and code prompts and `build release` find the module, requirements, risks
  and released CRs through the link fields each type declares, not by the default
  field names. A project that renamed `module`, `implements`, `mitigates` or
  `included_items` lost them silently; a renamed `included_items` let a released CR
  be collected into the next release (#554).
- `build code` stops before starting the model if the DHF preflight cannot read
  the project, and reports the underlying read error (#579).

### Added
- `verify dhf` warns, never blocking, about each `follow_up` dimension of a completed CR
  that no CR takes up. A CR takes one up by naming it on the same dimension
  (`follows_up: [CR-064]`), and `verify impact` refuses a `follows_up` that names no such
  follow-up. ContourLab's CR-064 handed its plans' intended use to a later change that
  never came (#572). SRS-088.
- The release manifest records `evidence_hash`, the hash of the bundle's
  `evidence-manifest.json`, so the release role's signature covers the test results,
  traceability, evidence summary, baseline and SBOMs, not only the specifications.
  `build approvals` checks the bundle in `--out-dir` against it, refusing one that
  differs, and the sheet shows it (audit A-06, #550). SRS-086 T1, SRS-087.
- Built in GitHub Actions, the evidence bundle names the run (`ci_run` in
  `evidence-summary.json` and `evidence-manifest.json`, and its README), tying the test
  results to the run that produced them (audit A-19, #552). SRS-086 T2-T3.
- `build release` runs the scan of `verify soup`: a known vulnerability no SOUP item
  accepts refuses the release, and `evidence-summary.json` records the scan beside the
  other checks, so the evaluation of known vulnerabilities at release is in the release
  record, not only in CI logs. An unreachable osv.dev is recorded, not fatal (audit
  A-08, #551). SRS-085. The test suite no longer reaches osv.dev.
- An `accepted_vulns` entry may accept several vulnerability IDs under one rationale
  (`ids: [...]`). Each ID is still named, so a newly published vulnerability keeps
  blocking; a package with 190 assessed IDs needed 190 entries (ContourLab CR-044,
  #546). SRS-051 T7.
- `build plan`'s triage rejects a CR that is not a product change: a setting,
  deployment, secret, data or usage problem, which the notes name with where to fix
  it. For an error report the design checks configuration and deployment wiring
  (secret and variable names) before planning code, and keeps `impact_analysis` short
  when no DHF item changes (ContourLab CR-063, #539).
- When the design review still says Needs Revision after its last round, the author
  records what was fixed after it under `## Author's resolution` at the end of the
  review file. `build plan` ignores that section when it reads the verdict, and its
  `review_not_approved` warning says where to write it (ContourLab CR-053, #543).
- `item delete ID` removes an item that no other item links to and no release holds,
  and refuses the rest, naming what links to it or the release that holds it. A
  committed item's ID is never reused. A project changing its DHF only through
  `medharness` had to `git rm` an item folded into another (ContourLab CR-054, #544).
  SRS-084.

### Changed
- A SYS the software adds nothing to needs no SRS: an SWDD may implement the SYS
  directly. The default SWDD rule reads `SWDD implements → SRS or SYS`, through the new
  upstream-rule key `or_target_type`; `verify dhf` counts a SYS its design implements as
  covered at the SYS → SRS step; the traceability report traces it to its design. The SRS
  description, the design prompt and the review say to write an SRS only when the
  software adds a control, a message or a failure over its SYS (ContourLab CR-043, #542).
  Such a SYS is the lowest requirement and keeps its own test points. A project's own
  `swdd.yaml` with `target_types: [SRS]` keeps the old rule.
- `verify tests` covers a CRS or SYS that declares no test points and has no test of
  its own through its children: it is covered when every child requirement that needs a
  test is covered, with each test point it declares, and otherwise fails naming the child
  that blocks it (`SYS-004: covered through its children, but SRS-009 has no passing
  test`). A test tags the requirement it verifies, not the ones above it; each tier kept
  its own copy of the same tests (ContourLab CR-043, #540). A parent with test points is
  tested directly, as before. The traceability report gives such a parent its children's
  status. SRS-005 (`--cr`) and SRS-024 (the whole DHF) specify it. Design: `docs/reviews/2026-12-17-coverage-through-children-and-omitted-srs-design.md`.
- `build plan` tells the designer to write a use case in the actor's voice: each step
  is what the user does or is told, with protocols and causes left to the SYS and SRS.
  The design review judges each UC step the CR adds or changes on that. ContourLab's
  use cases read as system requirements ("System uploads the RTSTRUCT via STOW-RS") and
  the review passed them (CR-067, #573).
- `item approve --release` shows a signer signing a document again only the items that
  changed since their own last signature, read from the manifest they signed in the
  branch's history; with that manifest in no commit it shows the whole change report
  as before (#548).
- The CR specification is signed by the quality lead by default (`approval_roles: CR:
  [quality-lead]`), so a release records who accepted the closure of its change
  requests (audit A-21, #553). A project that signs releases needs one more signature.
- `dhfkit`'s tests no longer import `medharness`, and the package-boundary guard
  covers them (#554).

## [0.99.12] — 2026-12-11

### Fixed
- A failing `verify` check's `summary`, the last line it prints, now starts with
  `Failed:`. `verify tests --cr` failed on a requirement with no
  `verification_method` while its summary still said "2/2 requirement(s) it changed are
  covered by passing tests.", and a log cut to that line read as a pass (ContourLab
  CR-058). `passed` and the exit code were already right. SRS-005 T5.

## [0.99.11] — 2026-12-11

### Fixed
- A test-name tag that lists several IDs or test points, comma-separated as the
  `medharness.links` and `medharness.testing` properties are
  (`@links:SYS-004,SRS-012 @testing:T1,T2`), now counts for each. Everything after the
  first comma was dropped without a word, leaving the rest uncovered (found on ContourLab
  CR-054). SRS-006 T8.

## [0.99.10] — 2026-12-09

### Fixed
- **`verify soup` reads every page osv.dev returns and sends at most 1000 queries per batch.** A vulnerability on a later page, or a package past the thousandth, went unchecked and the gate passed. An answer with the wrong number of results is an outage that `--on-unreachable` decides, never clean (SRS-051, SRS-052, SRS-054).
- **A failing test fails the requirement it links, whatever method that requirement declares.** One verified by Inspection, Analysis or Demonstration with a failing linked test went unjudged; it now fails `verify tests` and `verify tests --cr`, naming the test (SRS-027 T4, T5; SRS-006).
- **Go purls follow the purl spec:** `pkg:golang/github.com/pkg/errors`, not the module path encoded as one name.

### Documentation
- The project is the DHF's parent folder, which may sit below the top of the Git repository; the paths commands use and print are relative to it.
- ADR-004 (signed approvals) is accepted.

## [0.99.9] — 2026-12-09

A review of the whole repository: defect fixes only, no new features.

### Fixed
- **A DHF below the repository top was judged on mismatched paths.** `git diff` named files from the repository top while the rest named them from the project, so `verify approval` accepted a key added to `approvers.yaml` without approval, `verify impact` saw one file under two names, and the diff `build code` shows mixed both. Diffs now name files from the project.
- **Types are found by role, not by code.** A project that replaced a default type (CR, REL, SOUP, DEF, RISK, MODULE…) had its completed CRs, unfinished CRs, SOUP scan, open defects and `build plan`/`build code` context silently skipped, and `build release` and `build soup` failed with "Unknown document type". `omit_doc_types` now also drops the omitted type's document specification.
- **`item transition` writes only the status.** It wrote the derived `type` field into the file, turned single links into lists, could be blocked by an unrelated broken link, and a move out of a stable state landed in the initial state with its approval cleared (SRS-062 T5).
- **`verify tests --cr` refuses an item that is not a change request** instead of passing with nothing to judge (SRS-003 T3); an uncovered requirement is reported once and named.
- **`verify soup`:** a 429 or an answer that is not JSON is an outage that `--on-unreachable` decides, not a refusal (SRS-052); a dropped connection no longer crashes it.
- **`verify impact` and `build plan`** fail with a message, not a traceback, on an impact dimension whose `items` holds a mapping.
- **Fix commands print the DHF path as given**, not its folder name.
- **`build plan`/`build code` stop on a DHF they cannot read** instead of starting the model; the agent runs in the repository root, not the caller's directory.
- **PR feedback is read past the first page**, and a session to resume is taken only from members of the repository or its workflow.
- **The review prompts list files the run created** (untracked), and AGENTS.md from `init` names the move to `develop`.
- **A JUnit file that is not XML** is refused with exit 2, naming it, instead of a traceback.
- **A pre-release sorts below its release** in `changes.md`; `init` escapes the project name; scoped npm purls encode `@`; a SOUP item named only by its title merges with its manifest entry in the SBOM.
- **Dead config removed:** a property's `default`, which nothing applied, and a risk specification block that could never render.
- **Guards that could not fail now can:** the dhfkit → medharness import boundary, "verify never reaches GitHub", dead commands and options in text, doc anchors, generated blocks in for-quality.md; tests that passed whatever the code did now pin the exit code and the error.
- **Docs:** stale commands, counts, defaults and links corrected against the code.

## [0.99.8] — 2026-12-08

### Fixed
- **`verify tests --cr` fails a CR that cannot be completed from the state it is in.** It checked that the CR carried what the move to `completed` requires, but not that its state could make the move, so a CR left in `design` passed before the merge and the close-out on `main` failed after it ("Transition to 'completed' is not allowed from state 'design'"), with no close-out PR. It happened twice on ContourLab (CR-040, CR-048). The check now names the state and the fix (`item transition CR-NNN develop`); a CR in `develop` or `completed` is not refused for its state. SRS-002 gains T9. The guard that checks every command a source names no longer cuts a trailing `n` off a word (`transition` read as `transitio`). A defect patch: the 1.0 count does not restart.

## [0.99.7] — 2026-12-06

### Fixed
- **Each requirement is checked against its parent, sentence by sentence and test point by test point.** On ContourLab CR-043, the first functional CR on 0.99.5, SRS-044 restated most of SYS-021, and the three tiers carried the same panel checks as test points. Neither the design prompt's reread nor the review's requirement-level question caught it. The design prompt now has the agent read each parent with `item get` and name, for each sentence and test point it wrote, the parent's sentence or test point that already says it or what it adds, and delete the first kind. It also says what each tier carries: a CRS the user's need, the SYS the observable behaviour, once, an SRS only what the software adds. The design review asks a fifth question, Repetition: it records every new sentence and test point as *adds* or *repeats* in a table in the review, and any *repeats* means Needs Revision. The owner counts it as a finding; the 1.0 count restarts here.

## [0.99.6] — 2026-12-06

### Fixed
- **The design review reads the DHF through `medharness`.** The review prompt listed the changed items with `git diff --name-only` and then said "Read each changed item in full" without saying how, so on ContourLab CR-042 the reviewing subagent ran `git diff` on an item's YAML, which their permission check refused and their rule against reading the DHF directly forbids. The prompt now uses `git diff --name-only` only to name the changed items and reads each one with `medharness item get`. A wording defect, so the 1.0 count does not restart.

## [0.99.5] — 2026-12-04

### Added
- **A design drafted from `--prompt` is reviewed by another agent.** Under `build plan --prompt` the running agent wrote the design and MedHarness exited, so nothing reviewed it: the design review, with its requirement-level and neighbourhood questions, ran only when MedHarness started the model itself. `build plan --cr CR-NNN --review --prompt` prints that review, with the neighbourhood of the items the branch changed, and `build plan --prompt` now ends by asking the agent to hand the design to a fresh subagent running it and to fix what it finds, at most three rounds. The user still asks once. `--review` without `--prompt` is refused (exit 2). The owner approved it during the freeze; the 1.0 count restarts here.

## [0.99.4] — 2026-12-04

### Fixed
- **A requirement does not repeat its parent.** On the first ContourLab CR designed with 0.99.3 (CR-041), SRS-043 restated most of SYS-020: the ROI summary, the deltas, the untouched workspace, the cases that cannot be compared. The design prompt now says each thing once, at its own level: an SRS adds what the software does beyond its SYS (the control, the message, a failure only the software meets). It also has the agent reread each requirement for sentences its parent or an earlier sentence already says before validating, which matters under `--prompt`, where no design review runs. The design review flags a requirement that repeats its parent.

## [0.99.3] — 2026-12-03

### Fixed
- **`build plan` writes requirements at the level of what is observed.** Requirements came out as design specifications: ContourLab's SRS-039 spent 51 lines on duplicating a structure, with the palette rule, the naming scheme and the copy's point arrays, all already in its SWDD, and the same rules restated in its verification criteria. SYS-003 grew a clause with every CR. The design prompt now asks for the behaviour and the constraints that matter in three to five sentences, test points for the cases worth checking, one sentence of verification criteria, one capability per SYS, and no rewriting of sentences a CR does not change; it shows a rewritten SRS-039 as the example. `build plan`'s design review flags a requirement that carries design detail. Prompt text only: the owner checks the result on the next ContourLab CR.

## [0.99.2] — 2026-12-03

### Fixed
- **DHF text is written as plain text.** `item update` and `item create` wrote a changed or new multi-line value as one double-quoted string with `\n` escapes, and folded long lines at column 80, so adding one line to a use case showed as the whole field rewritten. A value is now plain text or, when it is multi-line or needs quoting, a `|` block, never a quoted string with escapes; no value is folded: an added line is one added line in the diff (SRS-057 T8). A field already stored quoted or folded is rewritten plain the first time it is edited. Found by the owner reviewing ContourLab CR-037.

## [0.99.1] — 2026-12-02

### Fixed
- **`build release` no longer reports a CR as a change no CR lists.** A CR or defect report new or edited since the previous release was warned of as an unlisted change, even a CR included in the release. They are records of the process; only the items CRs change are judged (SRS-083). Found by ContourLab cutting v0.5.1.

## [0.99.0] — 2026-12-02

Found by a mock IEC 62304 audit of ContourLab v0.5.0, the first fully signed release ([report](docs/reviews/2026-12-02-v0.5.0-mock-audit.md)). From this version only defects are fixed until 1.0.

### Added
- **`build release` names a change its CRs do not account for.** An item changed since the previous release that is listed by a CR outside the release, while that CR is neither `completed`, `rejected` nor `cancelled`, fails the release, naming the CR, its state and the items. An item changed that no CR lists is a warning; so is, on the first release, an unfinished CR whose items the release carries (SRS-083).
- **The signed manifest names the commit the release was built from** (`commit` in `manifest.yaml`), so the signatures identify the code, and the approval sheet shows it (SRS-049 T3). A manifest written before this version has no commit: rerun `build release --write` while the REL is a draft.
- **The approval sheet names the approvers list's root of trust:** its first version is a stated root of trust, added in the commit it names, as ADR-004 says the evidence does.

### Fixed
- **`build validation` reports `passed` again.** Ten points of high-risk requirements (SRS-047 T6–T7, SRS-080, SRS-081) had no validation case, so an installation could never be shown validated. Each now has one, and a guard fails the build when a high-risk point has none.
- **`evidence-summary.json` carries every warning of its checks.** The warnings of `verify dhf` and `verify tests` were counted in `checks` but left out of `warnings`, and out of `build release`'s own answer.
- **Paths in `evidence-summary.json` are inside the bundle** when `--out-dir` is a relative path; they named the CI's working directory.
- **The bundle's index no longer says every CR lists its AI runs.** Only `build plan` and `build code` record `ai_runs`.

## [0.98.1] — 2026-12-01

### Fixed
- **Plans are rendered like the specifications.** They were written with no stylesheet: no page header or footer, and the header lines showed as text at the top. They now go through the same renderer as the specifications.
- **The manifest ties each rendered plan to its hash.** Each `PLAN` entry carries `file` and `file_hash`, as each specification document does, so the rendered plan an auditor reads is pinned by `manifest.yaml`.

## [0.98.0] — 2026-12-01

Found by ContourLab reviewing its first signed release.

### Added
- **A release's signatures cover the project's plans.** The manifest lists the plans in `documents/plans/` as the document `PLAN`, one entry per plan with the hash of its source, and `changes.md` shows what changed in them. `verify approval --release` requires a signature over `PLAN` from the roles `approval_roles` gives it, by default `quality-lead`, and fails when a plan is edited, added or removed after the manifest was written. A manifest written before this version no longer matches its DHF: rerun `build release --write`.
- **The risk report shows how each control is verified.** In a traceability report, a chain with no verification of its own (RISK → RCM) is verified through the requirements its last item links to (`RCM.implements`): the row names them under "Verified through" and takes their status, and the coverage lists them with their tests.

### Fixed
- **Traceability reports carry the project's name and the release's version** in their page header and footer, as the specifications have since 0.97.3.

## [0.97.3] — 2026-12-01

### Fixed
- **Printed documents carry the project's name and the release's version.** Every page header of a specification, plan and approval sheet read "MedHarness Documentation" and every footer "Version 1.0", whatever the project and release. The header is now `project_name` and the footer the version the document ships in. A project that keeps its own `styles/default.css` places them with `element(page-header)` and `element(page-footer)`.

## [0.97.2] — 2026-12-01

### Fixed
- **`verify approval` on a log with no approvals says so plainly.** It passed with the summary "0 valid approval record(s) in the log", which reads like a failure. It now says "no approval recorded yet, and none is needed" when it passes, and "no valid approval in the log" when it fails.

## [0.97.1] — 2026-12-01

### Fixed
- **Renaming the REL's `released` state no longer switches the signature gate off unannounced.** The gate keys on the state name `released`, so a project whose REL lifecycle issues releases in a state of another name passed every signature check. `verify approval` now fails, naming the type, when a release type's lifecycle never reaches `released`.

## [0.97.0] — 2026-11-30

### Added
- **A REL reaches `released` only once its release is signed**, when the project keeps `DHF/config/approvers.yaml`. `item transition REL-… released` refuses until `verify approval --release` would pass, and names each missing signature. `verify approval` fails a branch on which a REL reached `released` unsigned, including by editing its file. RELs released before the branch are not judged again, so releases made before signing was turned on, and signers who later leave the list, do not fail every pull request.

## [0.96.0] — 2026-11-30

Found by rehearsing a signed release end to end on a copy of a real project.

### Fixed
- **Rerunning `build release --write` for a version rewrites that release instead of recording a second one.** This is how a late fix is handled in a release being signed (docs/ci.md). Before, the rerun recorded a new REL item for the same version with no CRs, because the first REL already claimed them, and the change report lost which CR changed each item. Now the draft REL of that version is rewritten, with its CRs. Once that REL has moved past draft, the version is refused: release the change as a new version.
- **A release bundle no longer carries test results from an earlier run into the same `--out-dir`.** The manifest hashed them as this release's evidence.
- **The release role is shown how each document stands before it signs the release:** which documents are signed and by whom, which are not yet signed, and which need no signature. It used to see one line.
- **`verify approval --release` no longer reports "11 of 11 signature(s) in place" when items were edited after the manifest was written.** It now says no signature covers what ships.
- **Declining `item approve` says "Not signed: nothing was recorded."** instead of "Aborted!".
- **`build release --write` says what comes next when the project signs releases:** commit the release, then each signer runs `item approve --release`.

## [0.95.4] — 2026-11-30

### Fixed
- **A failed model call in `build plan` or `build code` is an error you can see.** When the stage's model call failed (not logged in, rate limited, the CLI missing), what the tool said sat in `warnings` while `errors` was empty, and stderr read "ERROR DHF cascade generated" with no cause. It is now the error, with a Fix; stderr says "not generated" and prints it. Both commands now print their warnings to stderr too.
- **A refused `item transition` names the states the item can move to**: "Transition to 'develop' is not allowed from state 'new'; it can move to: design, rejected, cancelled."
- **A placeholder warning's Fix updates every field it names**, not only the first: `--data '{"title": "<the real text>", "content": "<the real text>"}'`.
- **`init` inside an existing repository** no longer tells you to run `git init`.

## [0.95.3] — 2026-11-30

### Fixed
- **Every `verify` command ends on its verdict.** `verify tests` with no `--junit` ended on "Test coverage gaps found.", the wrong cause; `verify dhf` and `verify soup` ended on a fixed phrase, and a failing `verify impact` on its last finding. Each now prints its summary as the last line of stderr and exits 1 on failure.
- **`verify approval --help` no longer says it does nothing without `approvers.yaml`.** It fails, as the paragraph above it says.

## [0.95.2] — 2026-11-30

### Fixed
- **`verify soup` says what to do about a SOUP item it could not check.** An item with no `ecosystem` no longer suggests `ecosystem: PyPI`, which is wrong for a Docker image or a NuGet package: it says osv.dev was not asked, and to set the ecosystem if the item is a package. An item no manifest resolves now names `soup-sources.yaml`, where a source no parser reads (a container image, a NuGet package) is declared.

## [0.95.1] — 2026-11-30

0.95.0 was tagged but never published: its release run failed. This release carries all of 0.95.0, below, and the fix.

### Fixed
- **The validation set no longer reads the CI event of the pipeline running it.** On a release tag, `GITHUB_REF_TYPE=tag` reached the cases' own `build release` runs, so `build validation`, or the test suite, run in a tag-triggered job failed three cases. Each case now runs without the host's event, and the one case about tag events passes its own.

## [0.95.0] — 2026-11-30 (not published)

What a release bundle can prove, and how an auditor reads it: audit findings M3, M4 and M6 of the mock audit (`docs/reviews/2026-11-30-m3-m6-audit-findings-design.md`).

### Added
- **`build plan` and `build code` record themselves on the CR.** Each run that changed something appends one entry to the CR's `ai_runs`: the stage, the UTC date, every model its steps used, the items (`plan`) or files (`code`) it changed, and the pull request number with `--pr`. A `--prompt` run, a run triage rejected, one whose first model call failed and one that changed nothing add none. The change request specification lists the entries. A CR type that does not declare `ai_runs` does not fail the run: it warns `CR-001: the run was not recorded in ai_runs: ...`. An agent drafting from `--prompt` in its own session is not recorded, and the docs say so. SRS-079.
- **The bundle has a `README.md`** naming the release, the commit, the verdict (a refused bundle points to `RELEASE-REFUSED.txt`) and the tool version, with one row per file or folder: what it is and the development activity it records, with no clause numbers. The manifest hashes it. The rows come from one table (`medharness/services/bundle_index.py`) that also generates the record table in `docs/for-quality.md`; SRS-048 gains T7 and T8.
- **`release-baseline.json` records `tree_clean`**: whether the working tree's content was the commit's. It is null, with a warning, when there is no git commit to compare with.
- **`build release` warns on a tag event** (`GITHUB_REF_TYPE=tag`) when `HEAD` is not the commit the tag points at.
- SRS-078, with five test points and a validation case each; the validation set now exercises 203 high-risk points.

### Changed
- **`build release --write` fails when the evidence would not be of the commit it names**: a tracked file modified, staged or deleted, or an untracked file under the DHF folder, leaves out `--out-dir` and `--junit`. No REL item is recorded and the bundle is still written. Without `--write` it is a warning.
- **The CI recipe's release job checks out the tag, not `main`**, runs the tests and `build release` there, and opens the REL pull request from a branch made at the tag. On `main` past the tag, the evidence was of `main`'s tip.

## [0.94.1] — 2026-11-30

Two defects a dry-run mock audit of ContourLab's release bundle found (`docs/reviews/2026-11-30-g7-audit-pack.md`, M1 and M2).

### Fixed
- **A refused release's evidence bundle says it was refused.** `evidence-summary.json` carried `gate_passed`, the `verify dhf` result alone, so a release refused for missing test evidence still read `true` there, although `for-quality.md` calls that file the pass/fail summary. It now records the release's verdict: `passed`, every `errors` and `warnings` line, and the `verify dhf` and `verify tests` results under `checks`. A refused bundle also gets `RELEASE-REFUSED.txt` listing the errors, and a rerun that passes removes it. `gate` and `gate_passed` are gone; `evidence-manifest.json` carries `version` and `passed` instead of `gate_passed`.
- **The bundle names no path of the machine that built it.** `evidence-summary.json` held the absolute `--out-dir` and every file under it; paths are now relative to the bundle, and `dhf_root` is the DHF folder's name.
- SRS-048 gains T5 and T6, each with a validation case; the validation set now exercises 196 high-risk points.

## [0.94.0] — 2026-11-30

What a caller may rely on is now written down, and two things check it. Nothing a caller reads changes, except one new warning.

### Added
- **`verify dhf` warns on a configuration key MedHarness does not read**, in `global.yaml` and `doc_types/*.yaml`, at the top and inside a property, a traceability matrix, a required-traceability rule or a lifecycle state: `DHF/config/global.yaml: unknown key 'foo', which MedHarness does not read`. A renamed or misspelt key is no longer ignored in silence. It never blocks, even under `--strict`.
- **A configuration reference** in [`docs/configuration.md`](docs/configuration.md#reference), generated from the models: every key of `global.yaml`, `doc_types/*.yaml`, `approvers.yaml` and `soup-sources.yaml`, and the lifecycle check types.
- **`docs/public-surface.json`**, generated: the commands and their options, every report's fields, the configuration keys, the subject words and the required parts of the defaults. The release preflight compares it with the previous release's (`scripts/check_breaking.py`): from 1.0 a break fails a minor or a patch.

### Changed
- **The Stability section of `docs/interface.md`** states what is stable (commands, exit codes, envelope and report fields, the subject of a message, the configuration format, the item format, the defaults), what is not, and the rules from 1.0: breaking changes only in a major, a new check warns until the next major.

### Removed
- `relations` from the shipped `sysarch.yaml`: nothing read it.

## [0.93.1] — 2026-11-30

### Fixed
- `verify impact` says "the branch does not change it" when a CR lists one unchanged item, and "them" for several. Reported by ContourLab.

## [0.93.0] — 2026-11-30

Every `build` report and `init` answers the way `verify` does: `passed` and `summary`, and errors as strings. `build soup` uses the same three words as `verify soup`. Breaking for anything that reads these reports.

### Changed
- **Every report has `passed` and `summary`.** `build plan`, `build code`, `build soup`, `build release`, `build approvals`, `build validation` and `init` add `passed`, which always agrees with the exit code, and `summary`, one line that is never empty. `build plan` and `build code` already had `summary`; they add `passed`, true for `outcome` `ok` and `corrected`. `outcome` and `result` stay. Where a report prints a summary line on stderr, `summary` is that line.
- **`build plan` and `build code` answer `errors` and `warnings` as strings**, `<subject>: <sentence>`, as `verify` does. `errors` was a list of `{field, issue, fix}` and `warnings` of `{code, message}`; `field` and `code` were internal check names. The `RunError` and `RunWarning` shapes are gone. Each error's Fix is on stderr (`    Fix: ...`) and in the pull-request comment, which no longer shows the internal names. Code that filtered warnings by `code` matches a phrase of the message instead.
- **Every command's errors and warnings follow the `<subject>: <sentence>` rule**, not only `verify`'s. `build release` no longer prefixes the findings it reruns with `DHF:` or `Tests:`; each already names its subject. `build soup`, `build release` and `build validation` messages are reworded to lead with what to fix (`SOUP-003: the version could not be updated: …`, `<path>: the BOM manifest could not be parsed: …`, `SRS-009: T2 failed: …`). The words added to the subject list are `build code`, `build plan`, `check`, `dhf`, `git`, `github`, `pr`, `review`, `scope`, `session`, `step` and `validation`.
- **`build soup` names the three facts as `verify soup` does.** `items_created` is `created`, `to_update` is `updated` (the items whose version it set, each with `old_version` and `new_version`) and `orphans` is `not_shipped`. stderr reads "N created, N updated, N not shipped". `build soup` still never removes an item: one that is not shipped may be linked from risk and control items and from released documents, so removing it is a change request.
- **`verify soup` wording:** a version that differs reads `SOUP-003: records 1.2, ships 1.3` (was "manifests resolve") and an item no manifest resolves reads `SOUP-003: not shipped: no manifest resolves it`. The word "orphan" is gone from every answer, `docs/soup.md` and SRS-068.

## [0.92.0] — 2026-11-29

Every error and warning of a `verify` command starts with the thing to fix. Breaking for anything that matched the old prefixes.

### Changed
- **One rule for the start of a `verify` message:** `<subject>: <sentence>`. The subject is an item ID, a file path, `release VERSION`, or one word for what was checked: `approvals`, `branch`, `chains`, `code`, `config`, `coverage`, `diff`, `items`, `junit`, `links`, `osv`, `schema` or `soup`. Internal codes no longer lead what people read: `dhf_branch: … CR-001 does not list them` is now `CR-001: the branch changes …, which it does not list in affected_items`; `impact.SRS-001: SRS-001 depends on …` is now `SRS-001: depends on …`; `SYS->SRS: 1 uncovered` is now `coverage: 1 SYS has no SRS (SYS-003)`. The subject is stable; the sentence is prose and may change. `docs/interface.md` states the rule. Design: `docs/reviews/2026-11-29-i21-error-format-design.md`.
- A guard runs every `verify` command and checks each message against the rule, and every validation case checks the verify answers it reads.
- The seeded-omission check confirms which check fired by a phrase of its finding rather than an internal code.
- Eleven SRS items that quoted old messages now quote the new ones.

## [0.91.0] — 2026-11-29

### Added
- `docs/for-quality.md`: a page for quality and regulatory staff. It covers the records a release produces and the IEC 62304 activity each supports, what the tool does not do and which judgments stay with people, how the tool itself is validated, and a paragraph to adapt for a software change SOP. Linked from the README and `docs/adopting.md`.

## [0.90.0] — 2026-11-29

A passing check never means "nothing was checked" without saying so. Breaking for `verify approval` without an approvers list.

### Changed
- **`verify approval` with no `approvers.yaml` fails**, naming the missing list. It passed with "nothing checked", so a check whose purpose is to show a person signed was green when no one could have. A project that does not sign releases does not run it: approval during development is the pull request's review.
- `verify soup` with no SOUP items, `verify tests --cr` for a CR that changed no requirement needing a test, and `verify dhf` on a DHF with no items still pass, now with a warning that nothing was checked. `verify soup` whose items have no ecosystem says "0 of N SOUP item(s) scanned".
- `docs/interface.md` states the rule. Design: `docs/reviews/2026-11-29-i11-nothing-checked-design.md`.

## [0.89.0] — 2026-11-29

`verify dhf` names what the checks cannot see in your project.

### Added
- **`WARN [blind]` in `verify dhf`**, each with a Fix: code is not checked (no MODULE declares `paths`, or the project has no module type); a module owns files but no design item links to it; items of a chain type linked to nothing; a type with links outside every traceability chain; `impact_depth: 0`. They never block, even under `--strict`. A fresh `init` prints one: code is not checked. Before, both "no module paths" and `impact_depth: 0` turned checks off without a word. Design: `docs/reviews/2026-11-29-r2-blind-spots-design.md`.
- `docs/trust.md`: "What the checks cannot see in your project".
- SRS-076 records it; `build validation` covers 193 points.

### Changed
- A contract test still asserted that `verify impact` without `--cr` fails, which stopped being true in 0.88.0; it now checks that `--cr` is optional.

## [0.88.0] — 2026-11-29

Every pull request that changes the DHF names its change request. Breaking for a CI that ran PRs without one.

### Changed
- **`verify impact` without `--cr`** decides whether the branch needs a CR. It fails when the branch changes a DHF item other than a CR or REL (a SOUP item counts) or a file a MODULE's `paths` owns, naming them; it passes otherwise. With `--cr` nothing changes. Design: `docs/reviews/2026-11-29-n1-pr-names-its-cr-design.md`.
- **The CI recipe's `change-check` checks every pull request.** A branch that names no CR runs `verify impact` without `--cr`, where before it was skipped, so a PR from `fix-typo` could rewrite a requirement unchecked. A branch that names one must also carry the CR ID in the PR title, as a whole word: a squash merge commits the title to `main`, and that is how history says which CR a commit belongs to. `docs/ci.md` recommends squash merges.
- The `AGENTS.md` that `init` writes tells the agent to work on `develop/CR-NNN` and start the PR title with `CR-NNN:`.
- SRS-075 records the rule; the seeded-omission set stops 12 of 15; `build validation` covers 186 points.

## [0.87.0] — 2026-11-29

### Added
- `docs/importing.md`: requirements from a spreadsheet, imported with a 15-line script over `item create`, parents linked by title, then `verify dhf`. `tests/integration/test_the_import_example_runs.py` runs the doc's CSV and script as written. Linked from `docs/adopting.md`.

## [0.86.0] — 2026-11-29

Install it the way you like, and the tutorial shows what you will actually see.

### Changed
- The PyPI description says what the tool is: "Change-control gate for AI-written medical-device software (IEC 62304)".
- The README's Quick start names `pipx install medharness`, and `uvx medharness` to run it without installing; both checked against the published package.
- `docs/tutorial.md` shows the `test_points_unchanged` warning that every run prints, and says it does not block.
- `verify tests` with no JUnit evidence ends its Fix with the command to rerun.

## [0.85.0] — 2026-11-29

A ten-minute tutorial, and `verify tests` says how to fix what it refuses.

### Added
- `docs/tutorial.md`: change one requirement, watch `verify impact` refuse it, and fix what it names until it passes. No AI, no CI. `tests/integration/test_the_tutorial_runs.py` runs its commands as written. Linked from the README's Quick start and `docs/adopting.md`.

### Changed
- `verify tests --cr`: the Fix for a CR field fits the field. A link field (`affected_risk_items`) shows an ID list and says `[]` when none are affected; a text field asks for three words or more. It said "prose" for every field, and prose in a link field is refused.
- `verify tests` with no JUnit evidence says how to produce it (`pytest --junit-xml=...`) and how a test links to a requirement (`dhf_links`, `medharness.links` or `@links:ID`); so does the `--junit` help.
- `verify tests --junit DIR` with no XML under it names the path, instead of saying "pass --junit".

## [0.84.0] — 2026-11-29

A CR's notes have to say something before it closes, and `verify tests --cr` says how to fix what it refuses. Breaking for notes that did not.

### Changed
- A new lifecycle `check_type`, `field_written`: the field is prose that is neither a placeholder nor shorter than three words. The CR's `implementation_notes` (into `develop` and into `completed`) and the DEF's `description`, `steps_to_reproduce` and `resolution` use it. `implementation_notes: "x"` passed `verify tests --cr`, `verify dhf` and `item transition` before.
- `verify tests` prints a Fix line under each finding about the CR, a link to a missing item, an undeclared test point or a missing `verification_method`. With `--cr`, the CR's missing fields were in the JSON but never on stderr when its requirements had rows.
- `verify dhf` says a completed CR's field "is missing or says nothing", and `verify tests --cr` names the CR in that finding.
- `docs/configuration.md` lists the four criterion check types.

## [0.83.0] — 2026-11-29

The impact record has to agree with the branch and say something. Breaking for a record that did not.

### Changed
- **`verify impact` and `build plan` judge what the impact record says, not only its shape.** A changed item whose type belongs to a dimension (CRS and UC: product; SYS and SRS: requirements; SYSARCH: architecture; RISK and RCM: risk; SOUP: soup) fails the run unless that dimension says `required` and lists it. An assumption, evidence or reason that matches `placeholder_patterns` or has fewer than three words fails too. A record of nine `not_required` verdicts and `TODO` reasons passed before.
- The Fix line for a malformed `impact_analysis` carries a complete example and the nine dimension names. `docs/ai-workflow.md` shows the shape.
- The seeded-omission set has two more rows, both stopped: 11 of 14. `build validation` covers 180 points.
- A design note, `docs/reviews/2026-11-21-impact-record-design.md`.

## [0.82.0] — 2026-11-20

The interface cleaned up while nobody depends on it yet, input the tool ignored now refused, and a page on how far to trust the checks. Breaking.

### Added
- `docs/trust.md`, and a README section: what the checks guarantee, which seeded omissions they stop (a table generated from the seeded-omission set), and what the reviewer still reads in every change request.

### Changed
- `docs/soup.md`, `docs/configuration.md`, `docs/adopting.md`, `docs/ai-workflow.md` and `docs/ci.md` are shorter and in the order a reader does things; what only an agent needs is left to the code and `interface.md`. Their commands, examples and linked anchors are unchanged.
- The adoption table lists the CI recipe's `change-check` job as its own step.
- A roadmap review, `docs/reviews/2026-11-19-positioning-gaps-plan.md`: positioning, gaps and ordered tasks.
- `item update` refuses `type`, `doc_type`, `file_path` and `timestamp`, as it refuses a changed `id`. Before, they were written into the item, and `file_path` wrote a copy of it into the current directory.
- `item create` refuses an `id` in `--data`: IDs are assigned. It was silently dropped.
- `item list --type` with an unknown code (case-sensitive) exits 1 and lists the valid codes. It answered with an empty list.
- `item transition`, with or without a state, on an item whose type has no lifecycle says so (`SRS has no lifecycle`) instead of "state 'None'" or an empty list.
- `init` refuses `--dhf`, which it used to ignore.
- **Breaking:** `item transition ID` without a state, which only queried, is now `item transitions ID`; `item transition ID STATE` requires its state. The query answers `{id, status, transitions}`, where it answered `item_id` and `current_status`.
- **Breaking:** `build release --version VERSION` is now `build release --release VERSION`, the name every command that takes a release already used. `--version` is the tool's own flag only.
- **Breaking:** `verify soup --offline-mode [fail|warn]` is now `--on-unreachable [fail|warn]`, same values and default.
- **Breaking:** `item list --brief` answers `{id, type, title, status, all_linked_ids}`: `links` is now `all_linked_ids`, and `status` is added.
- `verify tests --help` says when `--junit` can be left out (`--cr`, when no item in the CR needs a test).
- **Breaking:** `build release` lists the files it wrote under `files`, not `artifacts`, so the key means one thing: in `build plan` and `build code`, `artifacts` is still what the run changed.
- **Breaking:** `build plan` and `build code` no longer report `steps[].started_at`, `steps[].elapsed_ms`, `errors[].code` (it was `field` lower-cased) or `warnings[].details`. A failed model call's `claude_step_failed` warning now carries the tool's output in its `message`.

### Fixed
- `verify tests` no longer prints each warning twice on stderr when it has no JUnit evidence.

## [0.81.0] — 2026-11-13

What a new user ran into setting up a project, fixed.

### Added
- The CI recipe has a `change-check` job: on a pull request from a branch ending in a CR's ID (`develop/CR-012`) it runs `verify impact` and `verify tests --cr`, so the merge is blocked on the CR's evidence, not only on the DHF's shape. Other branches are skipped. `dhf-validate` now runs on every pull request, not only those touching `DHF/`.

### Changed
- `item create`, `item update` and `item transition` answer with the item as `item get` shows it. `create` now includes `file_path`; `transition` no longer carries a stray `uid`.
- `item create` no longer writes `type` into the item's file: it is the ID's prefix, and `item get` derives it.
- A refused `item transition` names what is unmet and the field to fill: `CR-001 cannot move to 'develop': Implementation notes written (implementation_notes).` It named only an internal criterion ID.
- `init`'s next steps say the `verify tests` line needs JUnit from your tests first, and link the CI recipe by URL, since `docs/ci.md` is not in the project.

### Fixed
- The pytest plugin no longer makes pytest warn on every test under the default `junit_family`: it adds the `medharness.*` properties itself instead of through `record_property`.

## [0.80.1] — 2026-11-13

### Changed
- The README now says what MedHarness is for before it says how it works: the IEC 62304 evidence problem, an example of what `verify impact` stops, what a release produces, and who it is and is not for. It states the Python version it needs.
- The iteration log moved from `docs/charter.md` to `docs/reviews/charter-iterations.md`, so the charter holds the problem, the promises and the non-goals.

## [0.80.0] — 2026-11-13

Two names that meant more than one thing, made one thing each. Breaking.

### Changed
- `--manifest` is `--dependency-file` on `build soup`, `verify soup` and `build release`. "Manifest" also names `DHF/releases/VERSION/manifest.yaml`, which `item approve --release` and `verify approval --release` read, so one word named two kinds of file. The `build soup` report's `manifests_parsed` is `dependency_files` to match. `type: manifest` in `soup-sources.yaml` and the `dhfkit:manifest_source` SBOM property keep their names.
- An item's ID is `id` everywhere it is reported; `uid` was left over from before items had one. `build release` answers `rel_id` (was `rel_uid`), the `build soup` report's `to_update` and `orphans` entries carry `id` (was `uid`), `item get` answers `all_linked_ids` (was `all_linked_uids`), and `dhf_soup` in `software-bom.json` lists each SOUP item under `id` (was `uid`). A project that reads `software-bom.json` reads the new key from releases built with 0.80.0; the files of earlier releases keep `uid`.

## [0.79.0] — 2026-11-13

Two more fields that restated something else, removed; one help text brought in line with what the command does. Breaking.

### Removed
- `stage` from the `build plan` and `build code` reports. It was `generate_dhf` or `develop` for every run of the command, under names the commands do not use.
- `narrative` from `design_review` and `code_review`. It was `cycles` written out as sentences, and nothing read it.

### Changed
- `verify dhf --strict` is described as what it does: it fails on coverage gaps, placeholder title or content, and a completed CR that lacks a field its type requires of one. The help named only coverage.

## [0.78.0] — 2026-11-12

Counts that nothing read, removed. Breaking.

### Removed
- `soup_count` from the `build release` report. Only the stderr summary read it; the count is still in the release baseline file and the release notes.
- `documents` and `signatures` from the `build approvals` report. Only the stderr summary read them; the sheet lists every document and signature. `cr_ids` stays in the `build release` report: with no `--cr` it is the only answer to which CRs the release took.

## [0.77.0] — 2026-11-12

### Changed
- `verify tests --cr CR-NNN` also fails a CR that lacks what its type requires of the move to `completed` (by default `affected_items`, `implementation_notes` and `affected_risk_items`), whatever state the CR is in. Splitting `verify completion` in 0.75.0 left that check to `verify dhf`, which reads only CRs already `completed`, so a CR still in `develop` could be merged without its record and was refused only afterwards, at `item transition CR-NNN completed`. A project that ran `verify completion` on the branch before the merge gets the same check back by running `verify tests --cr`.
- `build release` takes that check from `verify tests --cr` too, so a hand-written `completed` still cannot ship; its errors read `CR-NNN: the CR lacks `field` (criterion)`.
- SRS-002 gains T7, so `build validation` runs 176 test points.

## [0.76.0] — 2026-11-09

Two more fields that restated another, removed. Breaking.

### Removed
- `outcome` from the `build release` and `build approvals` reports. It was `errors` restated (`completed_with_errors` exactly when `errors` is not empty), and both commands already exit `1` on `errors`. `build soup` lost its `outcome` the same way in 0.73.0.
- `matched_count` from the `build soup` report. Only the stderr summary read it, which now says how many packages were read. `manifests_parsed` and `packages_found` stay: with no dependency manifest found, `build soup` exits 0 and they are the only sign that it read nothing.

## [0.75.1] — 2026-11-09

### Fixed
- `verify dhf` asked every completed CR for the fields closing it requires, including CRs a REL already lists. `build release` runs `verify dhf --strict`, so a project that baselined CRs completed before those fields existed, as `docs/adopting.md` advises, had its release fail on that history. A completed CR is now asked only until a REL lists it, the same set `build release` includes by default.
- The documentation says what `verify impact` reads of `affected_items`, and that `--code-path` is its only code requirement.

## [0.75.0] — 2026-11-09

`verify completion` is split between the two commands that already ask what it asked. It bundled three unrelated checks: whether the CR's fields were recorded (the question `item transition CR-NNN completed` already refuses on), whether its `affected_items` existed (`verify dhf` already reports a link to nothing), and whether the items it changed had passing tests (`verify tests` scoped to one CR's items, which it called). Breaking.

### Removed
- `verify completion`. A caller that ran `verify completion --cr CR-NNN --junit PATH` now runs `verify tests --cr CR-NNN --junit PATH`, and `verify dhf --strict` to hold a completed CR to its fields.
- The `verify completion` report keys `incomplete_cr_fields`, `missing_items`, `verification_gaps`: the findings carry the same facts.

### Added
- `verify tests --cr CR-NNN` judges only the items in that CR's `affected_items`, and holds them as `--strict` does: a requirement with no declared `verification_method` fails, and so does a `Test` one with no passing linked test. A CR that is not in the DHF fails, naming `cr_item`. A CR whose items need no test passes without `--junit`.
- `verify dhf` reports a CR whose status is `completed` while it lacks what its type requires of the move to `completed` (by default `affected_items`, `implementation_notes` and `affected_risk_items`): a warning, and an error under `--strict`. A CR that is not completed is asked for nothing.

### Changed
- `verify tests --cr` is stricter than `verify completion` was in one respect: the test points a scoped item declares must each be covered, and a test that claims a point such an item does not declare is an error. `verify completion` never looked at test points.
- `build release` asks each included CR the same two questions, the criteria of the move to `completed` and `verify tests --cr`, in place of `verify completion`.
- SRS-002 to SRS-006 and SRS-044 of the tool's own DHF describe the new commands; their test points are unchanged, and `build validation` still passes all 175.

## [0.74.0] — 2026-11-09

`verify changes` is folded into `verify impact`. Both compared the working tree with `--since-ref` against the CR's own record, and a caller ran them one after the other with the same arguments. Breaking.

### Removed
- `verify changes`. Its checks are part of `verify impact`: the branch's DHF changes must be exactly the CR's `affected_items`, apart from the CR itself, so an item the CR lists and the branch leaves alone fails, as does one the branch changes and the CR does not list; a CR that lists nothing on a branch that changes no item means `build plan` never ran. `verify impact --code-path PATH` requires a change under PATH, as `verify changes --code-path` did, and without it code is not looked at.
- The `verify changes` report keys `promised_but_unchanged`, `unlisted_changes`, `cr_found`, `dhf_item_changes` and `code_changes`: the findings carry the same facts.

### Changed
- A caller that ran both commands now runs `medharness verify impact --cr CR-NNN [--since-ref REF] [--code-path PATH]`. It passes only when the CR's impact record also holds, which `verify changes` never asked.
- A CR that is not in the DHF fails `verify impact`; `verify changes` passed a branch whose CR it could not find.
- A CR marked rejected is not held to its `affected_items` or to `--code-path`: it has no design, and `verify impact` already fails it if the branch changes anything beyond the CR.
- The CI and release jobs are named for what they check ("Lockfile - uv.lock matches pyproject.toml", "Release 2 of 3 - full test suite on the tagged source") instead of "Check | Lockfile", "Test the tagged source". Nothing requires a check by name, so no setting needed changing.
- SRS-030 to SRS-034 of the tool's own DHF now describe `verify impact`; their test points are unchanged, and `build validation` still passes all 175.

## [0.73.1] — 2026-11-08

### Fixed
- 0.73.0 was tagged but never published: its release run failed `tests/guards/test_no_dead_helpers.py`, because removing the step details left `_model_label` with no caller. The helper is deleted, and 0.73.0's changes ship in this release.

## [0.73.0] — 2026-11-08

What a script cannot use is no longer reported. Each removal below is breaking.

### Removed
- `build plan` and `build code` no longer report `steps[].details`. The document called its keys "vary by step", so no caller could depend on one, and nothing read them back. What a run found is in `warnings` and `errors`; a failed model call's `claude_step_failed` warning now carries the tool's output (`output_excerpt`), the one fact only the step held. Step names that encoded a choice now say it: `prepare_prompt` is `prepare_generation_prompt` or `prepare_revision_prompt`, and the `collect_artifacts` step, which only held what `artifacts` already reports, is gone.
- `build plan` no longer reports `artifacts.design_impact`. The CR's `affected_items` is in the CR; a write that could not be made is now a warning, `affected_items_not_recorded`, in `build plan` and in `build code`, which ignored the failure before.
- `build soup` no longer reports `outcome`, `to_create` or `items_updated`. `outcome` was `errors` restated, and the exit code is `1` when `errors` is not empty. `items_created` names what it wrote, and `to_update` names each item whose version it changed, with the old and new version.

### Fixed
- The `Step.outcome` documentation listed `error`; a failed step reports `failed`.

## [0.72.2] — 2026-11-07

### Fixed
- `verify impact` and `build plan` reported `possible_duplicate` (similarity 1.00) for every new item of a type with no `title` or `content` field, such as SOUP, RISK, RCM, SWDD and MODULE. Two empty texts compared as identical. An item with no text to compare is now skipped.

## [0.72.1] — 2026-11-07

### Changed
- The warning for a requirement verified only by Inspection, Analysis or Demonstration no longer says it "needs a human sign-off record". The DHF has no field or item to hold one, so a project could never clear the warning. It now says what is true, that no test evidence covers the requirement. SRS-027 is reworded to match.

## [0.72.0] — 2026-11-07

The interface and its documents, cut to what a caller or a reader uses. Each removal below is breaking; nothing else changes.

### Removed
- `build plan` and `build code` no longer report `timing`, `inputs`, `progress` or `diagnostics`. `progress` was computed from `steps`, `inputs` echoed the arguments, `timing` fed one stderr line, and the documentation said the keys of `diagnostics` "vary by stage". What the run found is in `outcome`, `summary`, `errors`, `warnings`, `steps`, `artifacts` and the review. The stderr summary still shows the elapsed time.
- `build validation` prints only `result`, `path` and `errors` on stdout. The installed files, dependencies, environment and each test point were a second copy of the report it writes; they are in that file.
- `item approve --statement`: the signed statement is the fixed text, which no one changed.
- `build soup --from-command`: a `command` source in `DHF/config/soup-sources.yaml` does the same.

### Changed
- `docs/interface.md` shrinks from 737 lines to about 340: no option tables (`--help` lists them), one gate table, and the item-file rules and the settings `verify impact` reads move to `configuration.md`. The README no longer lists the commands, a list that had already drifted.
- SRS-073 says what `build validation` prints.

## [0.71.2] — 2026-11-05

Found by a mock audit of a real project's release evidence (ContourLab's CI bundle), checked by hand.

### Fixed
- Every chain of the traceability report read `not_verified`. The shipped `swdd.yaml` set `has_verification: true`, so design items were expected to carry tests, they never do (a design item is verified through the requirement it implements), and a chain takes the status of its last level. In that bundle the requirement levels were `verified` in 35 chains of 36 and the report still said 0 of 36. `swdd.yaml` now sets `has_verification: false`, and a chain reads the status of its deepest verifiable level. A project that keeps its own `swdd.yaml` with `has_verification: true` changes it by hand.

### Changed
- `build release` copies the test results it was given into the bundle (`test-results/`), so the evidence manifest hashes them, and the evidence summary names them there. The manifest covered everything but the test evidence it was judged on, and the summary named the paths of the CI machine.
- `release-baseline.json` carries `commit_sha` and `medharness_version`, and the CycloneDX SBOM's subject carries the release version. The baseline named neither what was built nor what built it.
- SRS-048 gains T3 and T4 for these, and the validation set a case for each: the high-risk requirements now have 175 test points.

## [0.71.1] — 2026-11-05

### Fixed
- `verify approval` no longer lets a branch switch approvals off by deleting `approvers.yaml` and naming a reference nobody can fetch. With the list gone it looked at `--since-ref` to see whether it had existed there, and an unreachable reference read as "never existed", so the gate passed with "not configured". It now also looks at the branch's own history: a list that was ever committed on it and is now missing fails the gate, whatever the reference. A project that never had a list is unaffected, and still passes when the reference cannot be reached. SRS-022 T5 now says so, with a second test and a validation case for it.

### Changed
- `verify tests` warns (and fails under `--strict`) when a passing or failing test claims a test point that its requirement does not declare (`SRS-001: T9 is claimed by 'test_x' but SRS-001 does not declare it`), as it already does for a link to an item the DHF does not have. A test tagged with a point nobody wrote down passed unseen: MedHarness's own test for a malformed approvers list was one. SRS-028 gains T3 and T4 and the validation set a case for each, so the high-risk requirements now have 173 test points. A project whose tests tag undeclared points sees new warnings.
- SRS-022 gains test point T6 (a malformed approvers list is named, not crashed on), which its test already claimed without the requirement declaring it, so the validation set has a case for it (`malformed_list_is_named`).

## [0.71.0] — 2026-10-28

### Added
- MedHarness keeps its own DHF (`DHF/`, SRS only, with a required `risk` rating): 49 requirements for its seven highest-risk gates, `verify completion`, `verify impact`, `verify approval --release`, `verify tests`, `verify changes`, `verify dhf` and `build release`, and 20 for its medium-risk commands, `verify soup`, `item transition`, `item create` / `update`, `verify approval` without `--release`, `build approvals` and `build soup`, each with numbered test points, and its tests trace to them with `dhf_links` and `dhf_testing`. CI's new "Check | Own DHF" job runs the suite and holds every requirement to a passing test with `verify dhf --strict` and `verify tests --strict`. `docs/validation.md` gives the tool's intended use, the risk rating of every command, and what is covered so far.
- `medharness build validation --out-dir DIR [--doc-format html|pdf]` validates the installation it runs from (ADR-005, accepted). It runs the validation set that now ships in the package, `medharness.validation`: cases that run the CLI against a scratch project in a temporary directory, each checking test points of a high-risk requirement of MedHarness's own DHF. It never reads the DHF of `--dhf` and never reaches the network. It writes `validation-report.html` (or `.pdf`) and answers with the same content as JSON: the result (`passed`, `failed` or `incomplete`), the installed files checked against the distribution's RECORD, each dependency beside the version the release was tested with (a difference is a deviation, not a failure), the platform, Python, `git`, `ssh-keygen` and PDF support, a result for every test point, the release and its evidence files, a report hash and blank fields for who performed and reviewed it. It exits 0 only on `passed`: a failed point or a changed installed file fails it; a point whose tool is missing, a point no case exercises yet, an editable install or a build without a release record make it `incomplete`. Its own requirements are SRS-071 to SRS-074, rated medium.
- The release writes `medharness/validation/release.json` into the wheel (`scripts/write_release_record.py`): the version, the tagged commit, the names of the evidence files, the dependency versions of `medharness-<version>-tested-with.txt`, and the text of each high-risk requirement. The build job fails if the wheel does not carry it.
- The validation set covers all 170 test points of the high-risk requirements (SRS-002 to SRS-050) through the CLI: `verify completion`, `verify impact`, `verify approval`, `verify tests`, `verify changes`, `verify dhf` and `build release`, in `medharness/validation/`. On a wheel install of a release, with `git` and `ssh-keygen` present, `build validation` can now report `passed`. The signing fixture of the tests is now `medharness/validation/signing.py`. `ssh-keygen`'s console output while the signing cases run is suppressed.
- `build validation` runs its cases in parallel: `--jobs N` (default: the number of CPUs, at most 8; `--jobs 1` runs them one after another) sets how many run at once, each case in a worker process that finds it by name in the shipped set. All 170 points take about half a minute on four cores instead of a minute and a half, with the same result for every point. A worker that dies fails the cases it did not finish.

### Fixed
- `build validation` no longer prints WeasyPrint's missing-library notice into its JSON. It reads the WeasyPrint version for the report's environment section, and on a machine with WeasyPrint installed but without its native libraries (pango, cairo) the import prints a notice to stdout, so stdout was no longer JSON and `build validation` failed with a parse error for any caller, though the HTML report does not need WeasyPrint at all. The notice now goes to stderr. Found when the suite was run on a machine without those libraries: twelve tests of `build validation` failed on `main`.
- `item list`, and everything else that reads the item store, returns items in ID order, by prefix and then by number (`SRS-999` before `SRS-1000`). It followed the filesystem's directory order, which differs between filesystems, so the same DHF could list in a different order on another machine.

### Changed
- CI and the release's test run use pytest-xdist (`-n auto`, now in the `dev` extra) to run the suite on every core of the runner. The longest job, `Check | Own DHF`, ran the whole suite on one core in about ten minutes.
- A release now runs the full test suite on its tag, from the lockfile, before anything is published, and attaches its evidence to the GitHub Release: the JUnit results, a test summary (commit, Python, runner, pytest result) and `medharness-<version>-tested-with.txt`, a pip constraints file of the exact dependency versions the suite passed with. `docs/adopting.md` shows how to install that validated configuration.

## [0.70.0] — 2026-10-24

### Added
- Release-time signing of documents (ADR-004). `medharness build release --write` now also writes `DHF/releases/<version>/manifest.yaml`, the SHA-256 of every item and, per specification it renders, the items it consists of and a hash over them (not over the rendered file, which is not byte-stable), and pins the approvers list; and `changes.md`, the items added, modified and removed in each document since the release numbered next below it, with the CRs that list them. The REL item is recorded as a draft. `medharness item approve --release VERSION --key PATH` shows the changes to the documents the key's roles own (`approval_roles` in `global.yaml`, plus `release_role` for the release as a whole), asks, and writes one record, `DHF/approvals/release-<version>/<ULID>.yaml`, signed with `ssh-keygen -Y sign` (detached `<ULID>.yaml.sig`); one touch signs everything the signer owns, and `--approvers` approves the approvers list instead. Approvals are not items: the store, `verify dhf` and `item list` never load them, and records named by ULID cannot collide when branches merge. `medharness verify approval` checks every signature against `DHF/config/approvers.yaml`, that files under `DHF/approvals/` are only ever added, and that a change to the approvers list is approved by someone on the list as it was where the branch left the base; it never asks for a signature by itself. With `--release VERSION` it also requires a current signature from the owning role on each document of the manifest and from the release role on the manifest, and fails when an item was edited after the manifest was written. It does nothing until `approvers.yaml` exists, so existing projects are unchanged. Nothing yet requires approvals to merge or release, and no CR transition reads them.
- `verify impact` follows changed code to the items it reaches. MODULE has a `paths` property, the repository paths it owns (a trailing `/` is a directory, anything else a file or glob); each file the branch changed outside the DHF reaches the SWDD items naming that module and the requirements they implement, and each must be changed or in the CR's `reviewed_items`, or the gate fails with a `code.<path>` finding. A changed file no module owns fails too, unless `unowned_paths` in `global.yaml` exempts it (by default `docs/`, `.github/`, Markdown, licences, `.gitignore` and lockfiles). Off until some module declares `paths`, and with `impact_depth: 0`. `build plan` makes the same check. Closes charter gap G1: the seeded omissions "code changed without a requirement" and "outside the declared scope" are now stopped.
- `medharness build approvals --release VERSION --out-dir DIR [--doc-format html|pdf]` writes `approval-sheet.html` (or `.pdf`), the release's approval sheet: the manifest, DHF and approvers list hashes; for each document of the manifest and for the release itself its type, rendered file name and `file_hash`, document hash, and every signature that covers it at its current hash (signer, roles, time, statement, key fingerprint, record ID, verified), with a warning on a signature made without proven presence (`no_touch_required`); and the approvers list the release pins, with its keys' fingerprints. It runs the judgement of `verify approval --release` first (it takes the same `--since-ref`) and, when that fails, writes nothing and exits 1 with the check's errors. The records under `DHF/approvals/` stay the only evidence. It is rendered from the new `approval_sheet.md.j2` specification template through the same HTML and PDF path as the specifications, from data `medharness` assembles; `dhfkit` gains `render_document` and learns nothing about approvals.
- When a project keeps `DHF/config/approvers.yaml`, every specification `build release` renders says on its first page, under the metadata table: "Approval: see the approval sheet of release <version>." Without an approvers list the specifications are unchanged. `render_spec` takes an optional `notice`, one line the templates print there; a project that overrides a specification template in `documents/specs/` adds `{{ notice }}` where it wants the line.

### Changed
- The documents no longer say that approval is not a command. `CLAUDE.md`, `docs/interface.md`, `docs/ai-security.md`, `docs/ai-workflow.md` and `docs/agents.md` now say what ADR-004 decided: during development approval is the review of the pull request, under the team's rules, and no check reads GitHub; at release the documents are signed (`item approve --release`), checked (`verify approval --release`) and shown (`build approvals`). `docs/ai-security.md` lists the approval log, the manifest and change report, and the approval sheet in its audit trail, and calls the model-written design review the model's notes, not a review record. `docs/ci.md` describes the signing flow.

### Fixed
- A CR marked rejected by triage skips the impact checks only while its branch changes nothing but the CR. Before, the mark alone passed `verify impact` and `build plan`'s check, so an agent could reject its own CR and change requirements or code under it. Now a rejected CR whose branch changes anything else fails with a `triage_result` finding and is checked like any other CR.

### Removed
- `build plan` no longer requires, and CR transitions no longer check, an approved `triage_result`: the `design → develop` and `develop → completed` criteria in `cr.yaml` that asked for it are gone, and `build plan` no longer reports a missing approval. The check only read back what the model wrote about its own work. The field remains, written when triage rejects a CR (`verdict: rejected`, the reason in `notes`), and a rejected CR still stops the run. A project that copied `cr.yaml` into its own config keeps its own criteria until it removes them.

## [0.69.5] — 2026-10-21

### Changed
- The process has an explicit stop for the user's approval of the design before any code is written. The Claude Code skill gets a step between checking the design and building it ("show the user the design, do not write code until they approve it; if another session started you, report to it and stop"), the `AGENTS.md` that `init` writes says the same, and the plan prompt now says "do not write the code until the design is approved, by hand or otherwise" and to report to the session that started the agent. Found when a session, handed a brief that listed pre-analyze, create the CR, `build plan --prompt`, implement, test and verify, went from the design straight to writing code: nothing told it to stop, since the stop was only implied by "tell the user it is ready for review", which a delegated session cannot do and which forbade only starting `build code`.
- Checked once against a real agent: given the request "add the Select tool, the button is there but does nothing", it created the CR, ran `build plan --prompt`, wrote the SRS and updated two items, ran `verify dhf`, then stopped with "tell me if you approve this design before I write the code"; no application code was written. The text itself is covered by tests for presence only.

## [0.69.4] — 2026-10-20

### Changed
- The code prompt (`build code --prompt`) shows how a pytest test claims a requirement: the `dhf_links` and `dhf_testing` markers, with an example, beside the existing TypeScript one. It only said that pytest "can set the JUnit properties", and an agent writing Python tests went and read MedHarness's own source to find out how.

## [0.69.3] — 2026-10-20

### Fixed
- The `large_edit` warning of `build plan` and `verify impact` no longer judges the CR itself. Planning writes the CR's `impact_analysis` and `implementation_notes`, a hundred lines or more, so any CR that already existed on the base branch warned that it "gained 149 lines" on every plan. Found running `build plan` and `build code` unattended against a real model for the first time since the AI stages were reworked: plan, design review, code, a code-review fix pass and `--check` all went through, and `verify dhf`, `verify impact`, `verify tests`, `verify completion` and `verify changes` all passed on the result.

## [0.69.2] — 2026-10-20

### Changed
- `build plan --prompt` (and the prompt `build plan` gives its own model) now says at the top that the stage ends at the design, that the user is told it is ready for review, and that the next stage, `build code --cr CR-NNN --prompt`, prints its own instructions once the design is approved. A coding agent that had just designed a CR and was told to go on wrote the code from its own plan and never read the code stage's instructions: the reconcile step (does the code still match `implementation_notes` and the SWDD) has no gate behind it. A skill cannot force this and would drift from the prompt, so the pointer lives in the prompt. Checked once against a real agent: told "approved, next step" after designing, it moved the CR on and ran `build code --prompt` before writing any code. The prompt text itself cannot be tested for effect, only for presence (a test asserts the command and the DHF in use are named before the DHF context).

## [0.69.1] — 2026-10-19

### Changed
- `init` writes one more rule into `AGENTS.md`: an agent works locally and does not push, open an issue or a pull request, or start a workflow unless it is asked to use CI. It matches the commands, which change local files by default and reach a pull request only with `--pr`. Found when a coding agent, told to "follow the project's process", started a CI pipeline (an issue and a milestone) from a chat request. A project that already has `AGENTS.md` adds the line by hand; `docs/agents.md` says why.
- The Claude Code skill (`docs/skills/medharness/SKILL.md`) says the same, and says when a CR's state is moved: when design starts, and, for a move that means "approved", only when the user says so. `docs/agents.md` gains a "Local by default" section.

### Changed
- `docs/agents.md`: the Stop hook runs the project's own `medharness` (`.venv/bin/medharness`) when there is one, and only watches `DHF/items`. It ran whatever `medharness` came first on `PATH`; a stale one (0.26.2 on a real machine) could not read a current DHF and held a Claude Code turn with "Unknown doc type 'UC'", and an untracked SBOM under `DHF/` woke it. Found by ContourLab, which fixed it in its own copy.

## [0.69.0] — 2026-10-19

### Added
- `verify impact --cr CR-NNN`: the CR's record of its impact, judged on whatever is on the machine. It is the judgement `build plan` makes before it finishes: `impact_analysis` complete and evidenced (assumptions, anchors, every item examined and left alone, why each created item is not an update, nine dimensions), naming only items the DHF has; a changed requirement's parent, and the risk controls and risks a changed item reaches, changed or reviewed; and items that depend on a changed one settled. Items that read like an existing one, grew by more than 40 lines, changed wording without their test points, or have vague verification criteria are warnings. A coding agent that wrote the record itself had no command that made this judgement: it handed in a design `verify dhf` and `verify changes` passed and `build plan` would have refused (an anchor neither changed nor reviewed). `build plan` and `verify impact` now share one function, `impact_findings`.

### Changed
- `verify changes` no longer fails on **change impact** (an item that depends on a changed one and is neither changed nor listed in `reviewed_items`): that check moved to `verify impact`, with the rest of the impact record. A pipeline that ran only `verify changes` loses it until it also runs `verify impact --cr …`. The finding's field is now `impact.<ITEM>`.

## [0.68.0] — 2026-10-19

### Added
- `item create|update --data` reads the JSON from a file with `--data @FILE`, or from standard input with `--data -`. A CR's `impact_analysis` is several kilobytes of nested JSON, and quoting it inline for the shell took a coding agent most of a session. A file that cannot be read, or is not a JSON object, is named in the error as inline JSON is.

## [0.67.0] — 2026-10-18

### Changed
- A CR that triage turns down makes `build plan` exit 1 with `outcome: rejected`, and the reason (`triage_result.notes`) in `errors` and in `summary`, instead of exiting 0 with a `triage_rejected` warning (0.66.0). A run that produced no design is not a success to a caller that checks only the exit code. With `--pr` the reason is posted on the pull request like any other error. The warning is gone. Checked against a real model: given a CR that duplicates a feature the DHF already has, it records `triage_result` as `{"verdict": "rejected", "notes": "<reason>"}`, writes nothing else and leaves the CR's state alone, as the prompt asks.

## [0.66.1] — 2026-10-18

### Added
- Documentation for working with a coding agent (`docs/agents.md`, linked from the README): the three layers (advice, local feedback, enforcement), which command to call at which point and what a non-zero exit means, and for Claude Code a skill (`docs/skills/medharness/SKILL.md`) and two hooks (stop on a broken DHF, refuse hand edits of `DHF/items`). The hook scripts were run against a scratch project; they were not run inside a live Claude Code session. MedHarness writes none of this into a project: hooks and skills are written differently by every agent.

## [0.66.0] — 2026-10-18

### Changed
- `build plan` no longer reads a CR's state anywhere. A CR that triage turns down is recognised by `triage_result.verdict` being `rejected` (with the reason in `notes`), the data the stage itself writes, not by the CR being in a state named `rejected`. The prompt now has the model record the rejection in `triage_result` and stop; it no longer sets `impact_assessment` and moves the CR to `rejected`, since moving a CR is the project's to do. A rejected run ends with exit 0, a `triage_rejected` warning, no design review and no design checks.
- The near-duplicate warning compares against every item of the type; it used to leave out items in `rejected` or `cancelled` states.

### Removed
- The guard that stopped `build plan` writing `affected_items` onto a CR in state `rejected` (0.64.0): it only mattered because the model moved the CR there, which it no longer does.

## [0.65.0] — 2026-10-17

### Added
- `verify dhf` fails when the CR type does not declare the fields `build plan` records and `build code` and the gates read (`triage_result`, `impact_analysis`, `implementation_notes`, `affected_items`, `reviewed_items`, `affected_risk_items`), and `build plan` and `build code` refuse before any model runs, naming the missing fields. The dependency was there already, in comments only: a project that dropped a field from its `cr.yaml` met a schema refusal mid-run, or a gate that found nothing. A project with its own full `cr.yaml` that lacks one of them has to add it.

## [0.64.0] — 2026-10-17

### Changed
- `build plan` and `build code` no longer read or move a CR's state. The state is the project's: move it with `medharness item transition`, from a workflow or by hand. `build plan` needs the CR to exist; `build code` needs it to carry `implementation_notes`, the plan it implements, and refuses with that message when it does not. They used to refuse a CR that was `completed`, `rejected` or `cancelled`, and 0.63.0 moved it themselves; a project that defines its own states, or moves them on its own approval, was working against both.
- `artifacts.cr_state` (0.63.0) is gone from the answers of `build plan` and `build code`.

### Removed
- `verify changes --code-path` no longer fails a branch whose CR was not `develop` where it left its base (`design_not_approved`, 0.63.0): what a state means is the project's, not the tool's.

### Kept
- `design → develop` in `cr.yaml` still requires `triage_result` and `implementation_notes` (a rule of the shipped lifecycle, applied by `item transition`), and `build plan` still does not write `affected_items` onto a CR the model rejected, which used to return it to `new`.

## [0.63.1] — 2026-10-17

### Changed
- Documentation for 0.63.0's CR states: the README, the AI workflow, architecture, AI security, adoption and CI pages now say what `new`, `design`, `develop` and `completed` mean, that merging the design pull request approves the design, and how to make `verify changes --code-path` a required check on code pull requests (a job in the CI page).

## [0.63.0] — 2026-10-17

### Changed
- A CR's state follows the pipeline. `build plan` moves a CR from `new` to `design` when it starts, and to `develop` when it ends without errors; `build code` moves it from `develop` to `completed` when it ends without errors and its `--check`s pass. A run that fails moves nothing, and a CR the model rejected stays rejected. The answer says the state in `artifacts.cr_state`. Until now nothing moved a CR, so a designed-but-unbuilt CR looked like one still being designed.
- `develop` needs a recorded design: `design` → `develop` in `cr.yaml` now requires `triage_result` and `implementation_notes`. A project that keeps its own full copy of `cr.yaml` adds those criteria itself.
- `build code --pr N` on a code pull request whose own branch completed the CR revises it (reopening the CR, then completing it again); a CR completed before the branch began is still refused.

### Added
- `verify changes --code-path` fails a branch (`design_not_approved`) unless the CR was `develop` where the branch left its base: the design pull request is merged, which approves it, before code is written.

### Fixed
- `build plan` on a CR the model rejected no longer returns it to `new`: it recorded `affected_items` on the rejected CR, and writing to a rejected CR resets it.

## [0.62.0] — 2026-10-16

### Added
- A completed CR can be reopened: `medharness item transition CR-NNN develop`, declared in `cr.yaml` (`completed` → `develop`, "Reopen"). A CR approved on its own branch and then sent back by a reviewer could not be revised, because `completed` had no way out and the AI stages refuse a completed CR. A reopened CR is completed again when the new code is approved, and `build release` leaves it out until then. The refusal of `build plan` and `build code` on a completed CR now names this command.
- A CR that a release lists in `included_items` cannot be reopened (criterion `not_listed_in`, new in the lifecycle: no other item of the given type may name this one). It shipped; a new CR changes it.

### Changed
- A project that keeps its own full copy of `cr.yaml` does not get the transition until it adds it (copy the `completed` → `develop` block from the shipped file).

## [0.61.1] — 2026-10-15

### Fixed
- `item create` writes a new item beside the existing items of its type, in whatever directory they are in. A DHF laid out before the default directory names changed (`01_req_crs/`, `12_risks/`) got each new item in a new directory of the configured name (`01_crs/`), apart from its siblings, and had to move them by hand. A type with no item yet still takes its configured directory.

### Changed
- A test fails a pull request whose version in `pyproject.toml` has no CHANGELOG entry, or differs from the one `uv.lock` records; the release workflow only caught that after the merge, at the tag.

## [0.61.0] — 2026-10-13

Batch 3 of the independent review: consistency.

### Changed (breaking)
- A field whose doc type declares it `short_text` or `long_text` must hold text. `testing` written as a list passed `verify dhf` and then crashed `verify tests` with a traceback; it is now a schema error that names the field.

### Fixed
- A DHF directory not named `DHF` works end to end. The branch diff looked under `DHF/items/` whatever `--dhf` said, so `verify changes` reported every promised item as unchanged; the prompts and fix hints now name the directory in use (`--dhf Records`), and so does the `build soup` hint of `verify soup`.
- `build code`'s pre-flight findings are warnings of the documented shape (`code`, `message`), not raw dicts that the answer's own schema rejected and PR comments printed as "- `?`:".
- The shipped SYS type declared `verification_method` twice, with two labels; it declares it once.

## [0.60.0] — 2026-10-13

Batch 2 of the independent review: the AI stages.

### Changed (breaking)
- `build plan` fails with a `scope` error, and pushes nothing, when the run wrote anything other than DHF items and its design review. Files that were already uncommitted before the run are not counted.
- With `--pr`, only reviews by an owner, member or collaborator reach the agent; others are left out with an `untrusted_reviews_ignored` warning. The `revise` job in docs/ai-workflow.md checks the same.

### Fixed
- The review verdict is read from the words right after `**Verdict:**`: "Not approved — needs revision", "Needs Revision (cannot be approved yet)" and the unfilled template line "Approved | Needs Revision" were all read as approved. A design review file the reviewer did not rewrite (a crashed review leaving last run's file) is no verdict, not an approval. A review loop that ends without approval warns `review_not_approved`.
- When the first, generating model call fails, the stage stops: no fix pass or review runs on nothing, and `build plan` no longer pushes after a `tool_error`.
- A `claude` call that hangs is stopped after `MEDHARNESS_MODEL_TIMEOUT` seconds (default 7200).
- The agent no longer inherits `GH_TOKEN`, `GITHUB_TOKEN`, `OPENAI_API_KEY` or `DEEPSEEK_API_KEY`; the harness does the pushing and the endpoint calls.

## [0.59.0] — 2026-10-12

Found by an independent review: places where a gate said "all clear" when it should not have.

### Changed (breaking)
- `build release` requires `--junit`, and every requirement must be verified by it as `verify tests --strict` judges it, whether or not an included CR touched it. A release with no CR in it used to ship on no test evidence. The CI recipe's release job runs the tests first (`{{test_command}}`) and passes `--junit test-results`.
- `item update` no longer changes the `status` of an item whose type has a lifecycle; `item transition` does, and checks the criteria of the move. `item update CR-001 --data '{"status": "completed"}'` from `new` used to be accepted. A status that is no state of the type can still be overwritten with a real one, which is the repair `verify dhf` suggests. `build plan` rejects a CR with `item transition CR-xxx rejected`.
- An item file ending in `.yml` is an error (items are `.yaml`; the duplicate-ID check and the branch diff only ever looked at `.yaml`), and so is an empty item file, which used to vanish from every coverage count.

### Fixed
- One failing test linked to a requirement now outweighs a passing one in `verify tests` and `verify completion`, as the release's traceability report already said.
- An item moved to another file name is a deletion and a creation in `verify changes` and the stages; git's rename detection used to hide the deletion.
- A defect with no status, or in a state other than `resolved`, `closed` or `cancelled`, is a known anomaly at release. The starter DEF-001 is `closed`.
- One SOUP item with an ecosystem osv.dev does not know (`pypi`) made osv.dev refuse the whole scan, which was reported as an outage and, with `--offline-mode warn`, passed with nothing scanned. The other items are now scanned and the refused one is named as an error.
- A package resolved at two versions across manifests is checked at both, and `build soup` reports it instead of keeping the first and dropping the second. The same name in two ecosystems is two packages.
- A link field holding one bare ID is a one-element list for every reader (0.58.20 fixed only the dangling-link check).
- `item update` that a link check refuses says the item was not updated, not that the DHF could not be read.

## [0.58.24] — 2026-10-10

### Fixed
- A `package.json` dependency no lockfile resolves is kept as the range it was written (`^2.1.0`), not its floor (`2.1.0`). `verify soup` does not send a range to OSV, which looked up a version nobody runs and could pass a project whose installed version is vulnerable; it reports the item as not checked and says to record the version in use or pass the lockfile. The SBOM's existing rule, no purl for a range, now applies to these too, and a range written with `x` (`1.2.x`) counts as one.

## [0.58.23] — 2026-10-10

### Fixed
- `build soup` and `build release` read a `package.json` dependency at the version a lockfile installed, not the floor of its range. `^2.1.0` was recorded as 2.1.0, so `verify soup` asked OSV about versions nobody runs (21 advisories where the installed versions had 9). The lockfile is the `pnpm-lock.yaml` or `package-lock.json` beside the manifest or in a directory above it, up to the repository root, so a workspace member finds the root lockfile's entry for its own directory. A dependency the lockfile does not list, or a manifest with no lockfile, still gets the range floor.

## [0.58.22] — 2026-10-10

### Changed
- Two comments in `services/envelope.py` that ran together are one, and an unused variable in `scripts/generate_interface.py` is gone. No behaviour change.

## [0.58.21] — 2026-10-10

### Fixed
- `build soup` on an npm lockfile registers a scoped package under its full name. `@types/node` was registered as `node` and `@babel/core` as `core`, so the vulnerability lookup and the SBOM's purl named a different package.
- `build soup` on a `uv.lock` no longer registers the project itself (an editable or virtual package in the lockfile) as SOUP.
- A SOUP item whose update fails is reported by its ID; the report used a key the item does not have and crashed. A `soup-sources.yaml` source that is not a mapping is an error in the answer, not a traceback. When the SOUP register cannot be read, `build soup` creates and updates nothing instead of treating every package as new.
- The changed-file lists (`artifacts.files_changed`, `verify changes`) name a file with non-ASCII characters as it is named, not as git's quoted, octal-escaped form.
- `git.head` returns nothing, as the other git helpers do, when git is not installed.

### Changed
- `uv.lock` and `poetry.lock` share one parser, and the unreachable Python 3.10 `tomli` fallback is gone.

## [0.58.20] — 2026-10-10

### Fixed
- A relationship field holding one bare ID (`derives_from: SYS-001`), which the loader accepts, made `verify dhf` report a dangling link for every character of the ID. The dangling-link check now reads it as the one link it is, as every other reader already did.

## [0.58.19] — 2026-10-10

### Removed
- Two test files that checked the shape of the `build plan` / `build code` answer with a stubbed model (34 tests, about 20 seconds): `test_generate_dhf_e2e.py` and `test_response_contract.py`. `test_ai_stages_end_to_end.py` runs both stages through the CLI with a scripted `claude` and validates every answer against `PlanReport` / `CodeReport`. Measured by line coverage, removing them loses no line and one branch (a PR comment that could not be posted), which now has its own test.

## [0.58.18] — 2026-10-10

### Removed
- The repository's own `DHF/` (old full copies of the type configs and spec templates, plans, sample items), the three release outputs committed at its root (`release-baseline.json`, `sbom.cdx.json`, `software-bom.json`) and the guard that kept `DHF/README.md` equal to the template. Nothing read them: `init` copies from `dhfkit/templates/`, and every test builds its own DHF.

## [0.58.17] — 2026-10-09

### Changed
- The release workflow reads the tag's version through `env:` in its shell steps instead of interpolating `${{ }}` into the script, as `docs/ai-workflow.md` asks of any workflow. Small tidy-ups in `cli/__init__.py`, `cli/errors.py` and `cli/output.py` (a docstring placed after `from __future__`, two identical `except` branches, a comment that no longer matched). No behaviour change.

## [0.58.16] — 2026-10-09

### Changed
- The structural findings of `verify dhf` are produced once, in `services/verify_dhf.py` (`structural_findings`): the gate's `errors` and `warnings`, the lines it prints, and the fix pass of `build plan` all read that list. `build plan` therefore also finds a status that is no state of its type, which it did not before. The lines `verify dhf` prints are now one per finding, `FAIL|WARN [kind] message` followed by `Fix:`; a schema error is no longer under a `FAIL [schema]: validation errors found` header.

## [0.58.15] — 2026-10-09

### Changed
- `build plan` and `build code` decide whether a CR can be worked on from `cr.yaml`: a CR is workable while its lifecycle has a move out of its state, and a status the lifecycle does not declare is reported as that. The hard-coded list of CR phases (`services/cr_state.py`) is gone, so a project that changes the CR lifecycle changes this too.

## [0.58.14] — 2026-10-09

### Changed
- `services/release_baseline.py` and `services/release_artifacts.py`, which both wrote release records into one directory, are one module, `services/release.py`. No behaviour change.

## [0.58.13] — 2026-10-09

### Changed
- What makes a release unfit (a CR that is not `completed`, an unresolved defect with no `release_rationale`, a completed CR that no longer passes `verify completion`) is judged in `services/verify_release.py`, beside the other `verify_*` modules; `release_baseline.py` only builds. No behaviour change.

## [0.58.12] — 2026-10-09

### Fixed
- The OpenAI-compatible loop returns at most 20,000 characters of a command's output to the model; one large file used to be resent on every later turn until the request failed with a context-length error.
- `openai` and `deepseek` without their API key name the variable to set, whatever the base URL; the check no longer compares the URL with the default endpoints.

## [0.58.11] — 2026-10-09

### Changed
- Documentation brought in line with the code: `ai-security.md` points at `llm.py`, says the prompt travels on stdin and that any non-`anthropic` provider runs the OpenAI-compatible loop; `configuration.md` lists MODULE and SWDD among the types that ship a description; ADR-002 is marked superseded in the index and ADR-001 no longer promises two CLIs; the README names local endpoints.

## [0.58.10] — 2026-10-08

### Fixed
- Generated specifications state only what the items hold. They no longer print approved/draft/retired counts and an approval rate (no requirement type has a lifecycle, so every figure was zero), a status of UNKNOWN per item, an invented "Document Owner" and "Next Review: TBD", or "in accordance with ISO 14971". A requirement lists the items it links to, which the templates asked of a field that does not exist, and the change request specification summarises the statuses its CRs have and shows the status the document was rendered with.

## [0.58.9] — 2026-10-08

### Removed
- The "Compliance References" footer of the traceability report, which named four IEC 62304 clauses for every project whatever standard it follows.

## [0.58.8] — 2026-10-08

### Removed
- API nothing called: `ItemStore.get_item_type`, `ItemStore.config_file`, `ProjectConfig.get_doc_type_by_prefix`; `build release` no longer reopens the DHF to find the plans; comments and docstrings that named a `verify plans` command that does not exist.

## [0.58.7] — 2026-10-08

### Changed
- The design layers (SYSARCH, MODULE, SWDD) are described to the model by their `description` in the doc type YAML, like every other level, instead of a paragraph hard-coded in `build plan`. MODULE and SWDD now ship a description.
- A provider other than `anthropic`, `openai` and `deepseek` (`ollama:llama3`, `vllm:…`) works against `MEDHARNESS_<STAGE>_BASE_URL` with no API key; none is sent. Without that variable the run says what to set.
- `verify dhf` prints dangling, wrong-type and cyclic links from the gate's structured findings instead of matching its error text.

## [0.58.6] — 2026-10-08

### Fixed
- A doc type whose code differs from its ID prefix (code `HWREQ`, prefix `HWR-`) can be used: the loader, `item create|update` and the lifecycle took the type from the ID's first segment, so its items were refused as "Unknown doc type 'HWR'".
- `build code` no longer tells the model that a `// @links:… manual` comment in a test file satisfies a requirement; nothing reads it. A requirement that cannot be tested takes `verification_method: Inspection | Analysis | Demonstration`.

### Removed
- The stored `verification_status` field on items, and the "Verification Status" block the specification templates printed from it. Verification is derived from JUnit evidence and never read from the item; nothing wrote the field any more, so what the documents showed was a hand-typed claim the traceability matrix refuses to believe. An item that still carries the field is refused as an unknown field.

## [0.58.5] — 2026-10-08

### Fixed
- `build plan`'s structural check reports a link to a type the field does not accept, as `verify dhf` does; a run it called ok no longer fails there afterwards.
- The `claude` CLI receives the prompt on stdin instead of as an argument, so a prompt larger than Linux's 128 KiB argument limit no longer fails to start.

### Removed
- Configuration nothing read: `verifies`, `type` and `verification_states` on a doc type, `test_integration` in `global.yaml`, and `icon`/`color` on a lifecycle state (`item get` no longer lists them on a transition). Also `ItemStore.get_lifecycle_states`.

## [0.58.4] — 2026-10-08

### Fixed
- The traceability matrix in the release evidence decides what a child is the way `verify dhf` does: an item links to a parent only through a field its type declares for the parent's type. Before, any link counted, so a link in the wrong field put the item in a chain the gate did not see.

## [0.58.3] — 2026-10-08

### Changed
- `build_module_map`, which only the AI context uses, lives in `services/context.py` instead of `services/traceability.py`; the traceability checks no longer guard against a config without `doc_type_of`.

## [0.58.2] — 2026-10-08

### Changed
- `verify dhf`, `verify tests` and `verify soup` decide `passed` from the errors they report, not from a second tally kept beside them, so the two cannot disagree. `verify soup` assembles its answer in one place; its `drift` block no longer carries `blocking`, and the unread `error` key is gone (an outage is in `errors`/`warnings`).
- `verify completion` reports "test evidence not checked" as a warning of its own, and `build release` repeats it from there instead of matching the summary text.
- `build release` answers with one shape whichever gate refused it.

## [0.58.1] — 2026-10-08

### Removed
- Code nothing called: the TC-era JUnit parser (`ExecutionResult`, `dhf_id` marker), the `delete` operation through adapter, store and saver, the `active` field special-casing, `id_generator` (the next ID is computed in `ItemStore.create_item`), the `relationship_field` criterion type (identical to `field_not_empty`), and the always-empty `gate_violations` key in the anomaly early-return of `build release`.

### Fixed
- A missing specifications directory no longer prints a warning to stdout, which corrupted the JSON a command answers with.

## [0.58.0] — 2026-10-08

### Changed

- **What closes a CR is defined once, in `cr.yaml`.** The fields a CR needs before it is `completed` were listed
  three times: as criteria on the transition in `cr.yaml`, in `verify completion`, and (the triage decision) in
  `build plan`, and they disagreed. `verify completion` now asks the CR's type which criteria the move to
  `completed` has and evaluates those, whatever state the CR is in, so a project that changes them in its own
  `cr.yaml` changes the check, and `item transition ... completed` and `verify completion` can no longer differ.
  New: `unmet_criteria(item_id, to_state)` on the store.
- **`verify completion` no longer requires `triage_result.verdict` to be `approved`**, only that a triage result is
  recorded, as `cr.yaml` always said. `build plan` still requires an approved verdict of the plan it writes.
  A CR that does not exist is reported as that, not as four missing fields.
- The closure docs no longer say SOUP items need a verification method (not since 0.56.1).

## [0.57.5] — 2026-10-08

### Fixed

- **`verify dhf` told you to set a field no type has.** For a missing required link its `Fix:` line was
  `item update X --data '{"dhf_links": [...]}'`, and running it failed with "Unknown field 'dhf_links'". It now
  names the rule's own field (`derives_from`, ...), says to create a child for a "covered by" rule, and the
  coverage hint no longer tells you to add `dhf_links` either. A guard now runs the hint and re-checks the gate.
  The `[gate]` lines it printed for a `coverage` section its result never had are gone.
- **`verify tests --strict` with no JUnit and every requirement declaring a method failed with `errors: []`**,
  exit 1 and no reason. It always says "No JUnit files found — pass --junit."
- **An OpenAI-compatible model that is still calling tools after `max_turns` (100) is a failure**, not a success
  with the work half done.

## [0.57.4] — 2026-10-08

### Fixed

- **`item create|update` reads the DHF once to check its links, not once per link.** The existence check added
  in 0.53.0 loaded and validated every item for each link target, so on a DHF of about a thousand items an
  update listing 40 `reviewed_items` took 6.6 s (now 0.5 s), and `build plan` makes many such calls.

## [0.57.3] — 2026-10-08

### Changed

- **`verify changes` lives in `services/verify_changes.py`**, beside the other gates' `verify_*.py`, instead of in
  the git helpers. `git.py` is now only git: diffs, commit and push, and where a branch left its base. No behaviour
  change.

## [0.57.2] — 2026-10-06

### Changed

- **`init` rewrites placeholders only under `DHF/`**, the files it wrote, instead of walking the whole project and
  skipping a list of directories (`.venv`, `node_modules`, ...) it must not enter. It no longer walks the project
  twice to list what it created, no longer skips a missing template without a word, and prints `Created N files.`
  in place of three progress lines for steps that finish instantly.
- **`item` errors are one `Error: ...` line on stderr and exit 1**, as every other command's are; the ten
  hand-written `ERROR:` lines are gone. stderr was never a contract.
- **`scripts/audit_oss_delivery.sh` is gone** (353 lines of bash that checked a removed code base had not come
  back: `policy.py`, `ci compliance-check`, `MedHarness-DHF`, a retired `dhf-util`). It grepped implementation
  text, and failed the build when a file was renamed. The wheel checks it duplicated live in
  `tests/guards/test_packaging_templates.py`, which now also checks both packages are in the wheel. The CI job
  that ran it is `Check | Lockfile` and runs `uv lock --check`.

## [0.57.1] — 2026-10-06

### Changed

- **The `pnpm-lock.yaml` parser registers direct dependencies, not the whole lockfile.** 0.57.0 registered every
  package in it, which for a real pnpm workspace is 591 names where the projects declare 36, and a SOUP register
  is the set of software you chose and assess. It reads each project's `dependencies`, `devDependencies` and
  `optionalDependencies` at the version pnpm installed (peer-dependency suffixes dropped); a workspace link or
  URL has no registry version and is left out. The other lockfile parsers still register every package.

## [0.57.0] — 2026-10-06

### Added

- **`build soup` and `verify soup` read `pnpm-lock.yaml`** (lockfile v6 and later; an older one is refused with
  its version, not misread). A pnpm project used to reach the SOUP register only through the version ranges in
  `package.json`, never the versions pnpm installed. Like the other lockfile parsers it registers every package
  in the lockfile, transitive ones included; a package from a git or tarball URL has no version and is left out.

### Removed

- **`go.mod`, `Cargo.lock` and `pom.xml` are no longer read** (about 75 lines and their tests): no project used
  them. `build soup --manifest` names them as unsupported, and auto-discovery skips them. Go, Cargo, Maven and
  any other ecosystem go through `--from-command` or a `command` source in `soup-sources.yaml`, one JSON object
  per line; the SBOM still maps their ecosystems to purls.

### Changed

- CI now installs WeasyPrint and its native libraries (Unit and Integration jobs) and sets
  `MEDHARNESS_REQUIRE_PDF=1`, so the PDF tests run instead of skipping. A new test runs
  `build release --doc-format pdf` and checks the files it wrote are PDFs. Until now the PDF path ran only on
  machines that happened to have the libraries.

## [0.56.1] — 2026-10-04

### Fixed

- **`verify completion` no longer asks a CR that changed a SOUP item for test evidence.** It checked every type
  that declares a `verification_method`, which includes SOUP, so a CR whose `build soup` updated a dependency
  could not close ("SOUP-001: no verification_method declared"). It now checks the requirement types, the same
  definition `verify tests` and `build plan` use.

## [0.56.0] — 2026-10-04

### Changed

- **The V-model is defined in one place: the shipped YAML.** A Python copy (`dhfkit/item_type.py`: roles,
  required links, coverage chains) sat beside `global.yaml` and the doc-type files, and the two already
  disagreed (`CRS`→`UC` and `SYSARCH`→`SYS` were required in one and not the other). `ProjectConfig.load`
  always merged the YAML, so the copy ran only for a config built in code. It is gone, with
  `default_traceability_rules()`, `default_coverage_chains()` and the unused `parent_types` of an item type.
  `traceability_matrices` and `required_traceability` are lists (none means none) instead of "unset means the
  defaults"; a type's `role` and `has_verification` come from its YAML (`swdd.yaml` now says
  `has_verification: true`, which the copy used to supply). The required-traceability answer lost
  `using_vmodel_defaults`, which was always false for a loaded config.
- **`Item` no longer lists the link fields.** It carried twelve typed link attributes, `all_links` and
  `all_linked_uids` (missing `mitigated_by`), a fourth hand-written list beside the types' declarations. An
  item is its id and a few common fields plus whatever its type declares; `all_linked_uids` comes from the
  type's declared links only, so a type that declares none has none.

## [0.55.1] — 2026-10-04

### Changed

- **Dead code and small pieces removed.** The unused `VerificationStatus` enum and `Item.get_parent_uids`;
  the `test_specification` and `traceability_matrix` spec templates (nothing rendered them: the matrix is
  built in Python); `medharness/contracts.py` and its hand-kept `CONTRACT_VERSION` (nothing read it; the
  changelog says what breaks); `github_pr.py` and `github_session.py`, folded into `pr_feedback.py`.
- `DHFAwareGroup` moved from `dhfkit` to `medharness/cli/errors.py`: it was the only place `dhfkit` imported
  `click`, and only the `medharness` CLI uses it.
- ADR-002 is marked superseded: it described commands that no longer exist.

## [0.55.0] — 2026-10-04

### Changed

- **`dhfkit.api` is gone: `open_store(path)` is the one way into the store.** The module was a set of
  path-in, dict-out wrappers that each reopened the store, and three `medharness` modules reached it
  alongside `open_store`. A caller of the library uses `open_store(path).list_items()` (and
  `.get_item`, `.create_item`, `.update_item`, `.execute_transition`, `.config`, ...). `design_validation`
  also lost its "could not import dhfkit.api" fallback: `dhfkit` is a hard dependency.

## [0.54.2] — 2026-10-04

### Changed

- **One source for "which fields are links": the types' own declarations.** `dhfkit/traceability.py`
  and `item_store.py` each kept a hand-written list on top of the schema (the same duplication that once
  left five relationship fields unchecked). Both are gone: dangling-link detection, cycle detection and the
  write-time link check read the fields a doc type declares (`relationship`, `item_multiselect`). A type
  that declares no link fields has no links; the shipped types declare theirs. `find_dangling_links` and
  `find_link_cycles` now take the fields explicitly.

## [0.54.1] — 2026-10-04

### Fixed

- **The code review's fix pass now carries the issues it must fix.** The prompt said "the review above",
  which only a model resuming the session could see; a model from another provider (no sessions) was
  told to fix nothing in particular. The issues are in the prompt.
- The design review's "already checked" note no longer mentions a spec file that no stage writes.

### Changed

- `medharness/workflows/` is gone: `init.py` is `medharness/scaffold.py` (its test helpers lose the
  underscore: `scaffold_dhf`, `replace_placeholders`) and `cr_state.py` is `medharness/services/cr_state.py`.
  Nothing in it was a workflow. No behaviour change.

## [0.54.0] — 2026-10-04

### Changed

- **The base a branch is compared against is found, not configured.** `build plan`, `build code` and
  `verify changes` took `origin/main` unless `--since-ref` said otherwise. Now, without the option: `build
  plan|code --pr N` use the PR's target branch, and otherwise (and in `verify changes`, which never asks
  GitHub) the branch `origin`'s HEAD points at, falling back to `origin/main`. `--since-ref` still
  overrides. A repository whose main branch is `develop` or `trunk` needs no option.

### Changed

- **`docs/adopting.md` is five pages.** It had grown to 700 lines. It now holds starting fresh, bringing
  an existing DHF, test points and the adoption order, with a map to the rest: [ci.md](docs/ci.md) (the CI
  recipe, releases), [ai-workflow.md](docs/ai-workflow.md) (the AI stages, and wiring them into Actions),
  [soup.md](docs/soup.md) and [configuration.md](docs/configuration.md). Headings keep their names, so only the
  file part of a link changes; `init` now points at `docs/ci.md`.

## [0.53.0] — 2026-10-04

### Added

- **`build plan` and `build code` take `--since-ref REF`**, as `verify changes` already did. A repository whose
  base branch is not `origin/main` could not use either stage: the base was fixed in seven places. The prompts
  the agent follows (`git diff ...`) use the same ref.

### Changed

- **`item create` and `item update` refuse a link to an item that does not exist.** `reviewed_items:
  ["CRS-999"]` used to be written and found only by `verify dhf`. The check covers the link fields the item's
  type declares, and on an update only the fields it writes, so an old dangling link elsewhere does not block
  an unrelated edit. `affected_items` is exempt: it names items the branch deleted too.
- **`cr_generation.py` is split** into `llm.py` (model calls), `pr_feedback.py`, `stage_run.py` (a `Run` that
  both stages share) and the two stage functions. No behaviour change.

## [0.52.0] — 2026-10-04

### Added

- **`build code --check CMD`** (repeatable): commands the code must pass. The model is told which
  they are and to run them; when it finishes, MedHarness runs them itself, sends a failure back to
  the model for a fix (two attempts), and fails the run if one still exits non-zero. `--pr` pushes
  nothing in that case. A command that cannot run (exit 127) is a failure, not a guess. The
  answer carries `checks` (`command`, `exit_code`, `passed`).

## [0.51.0] — 2026-10-03

### Added

- **A doc type has a `description`**: what belongs at that level, what does not, one example.
  `build plan` renders it as "What Belongs at Each Level", so the model decides where a new item
  sits, and whether a change needs one, from the project's own definition. The default UC, CRS, SYS,
  SRS and SYSARCH carry one; a project with its own copy of those files adds the key.
- **`build plan` warns when a requirement's `content` or `verification_criteria` changed but its
  `testing` points did not** (`test_points_unchanged`). Warning only.

### Changed

- **`build code` tells the agent how to claim a test point**, and its example tags the test's name
  (`@links:SRS-012 @testing:T1`), which is where the JUnit reader looks; it showed a source comment
  before.

## [0.50.1] — 2026-10-03

### Fixed

- `possible_duplicate` no longer fires on the CR being planned (intake creates it, the model does
  not) or against `cancelled` and `rejected` items, so re-running intake for an issue whose earlier
  CRs were cancelled no longer warns that the new CR reads like the old one.

## [0.50.0] — 2026-10-03

### Added

- **`build plan` follows an impact-analysis process.** The prompt is rewritten around
  triage, characterise, locate (test files first, then a top-down drill, then a text
  search), propagate (unchanged over update over create), gaps (a verdict for nine
  dimensions) and write. A change that spans several top-level branches is approved as
  `complexity: large` with a note on how to split it, instead of rejected. The nine skill
  files appended to the prompt are gone; the prompt for the template project is about
  half as long. For a DHF above 300 items the plan context lists the entry-tier items
  and the type counts, not the first items alphabetically.
- **`item list --match TEXT`, `--linked-to ID` and `--brief`.** Find items by words in
  any field, by what they link to or from, and print only `id`, `type`, `title`, `links`.
- **The CR records `impact_analysis`**, and `build plan` checks it: all nine dimensions
  each with a verdict and reason, every anchor with evidence, every created item with a
  reason, every reviewed item with an `unchanged` entry, each parent of a changed
  requirement changed or reviewed, and each risk control of a changed item (and the risks it
  mitigates) in `affected_risk_items`. These run in `build plan`, not in a `verify`
  command. A created item that reads like an existing one is a warning, and so is an
  existing item that gained more than 40 lines (`large_edit`). A project that
  overrides the CR doc type must add `impact_analysis` to it (copy it from the default).

- **The design review sees what was not changed.** Its prompt now carries, for each
  item the CR created or updated, the parent chain, the siblings (up to 15) and, for a
  created item, the closest same-type item when it reads alike; the reviewer judges
  omission, overlap and conflict against `impact_analysis`.

### Fixed

- The plan prompt printed `[— · —]` before every risk, reading `severity` and
  `risk_level` fields the template RISK does not have.

## [0.49.1] — 2026-10-02

### Fixed

- `verify changes` and `build plan|code --pr` compared the branch tip with the tip of `--since-ref`, so a
  branch that had fallen behind `main` was blamed for everything that landed there after it forked (and a
  revision wrote those items into the CR's `affected_items`). They now compare against the point where the
  branch left the ref. That needs history back to the fork: a shallow clone fails with git's own reason
  instead of guessing, so CI jobs should fetch full history.

## [0.49.0] — 2026-10-02

Breaking for projects whose DHF relied on the old leniency (wrong-type links, free-form `status`,
placeholder text, a SYS with no origin, a release of unclosed CRs): `verify dhf --strict` and
`build release` now refuse them. See the entries below and
[Change requests you already have](docs/adopting.md#change-requests-you-already-have).

### Added

- **Change impact.** A change reaches the items that depend on it. `verify changes`
  now fails when an item that depends on a changed one — through a typed link, in an
  item type that sits in a traceability chain — is neither changed nor listed in the
  CR's new `reviewed_items`; `build plan` runs the same check so its fix pass can
  correct it, and its prompt says so. `impact_depth` in `global.yaml` sets how many
  links out (default 1, 0 turns it off). A CR's `affected_items`,
  `affected_risk_items` and similar bookkeeping links do not count as dependence.
  A project whose CR doc type is overridden needs `reviewed_items` in it (copy it
  from the default).

### Fixed

- **`verify tests`, `verify completion` and the release's traceability report read
  JUnit three different ways.** One reader now serves all three
  (`dhfkit.junit_parser.read_test_evidence`: the `medharness.links` property or an
  `@links:` tag in the name). Consequences: a test tagged only in its name counts
  everywhere; a requirement whose methods are only Inspection, Analysis or
  Demonstration no longer fails coverage for having no test, so the only way through
  is no longer a fake link (it is listed for sign-off instead); and a test linking
  an ID the DHF does not have is reported (`SRS-999: linked by 'test_x' but not in
  the DHF`), as a warning, and an error under `--strict`.
- **`status` was a free field.** A defect or change request written as `banana`
  passed `verify dhf --strict`. A status must now be a state of the item's type: the
  states its lifecycle's transitions name, or the global lifecycle's for a type
  without one. `verify dhf` fails on the others, and `item create|update` refuses
  them. Existing DHFs with custom statuses fail until the lifecycle in
  `DHF/config` names them.
- **`traceability_matrices: []` could not turn coverage off.** An empty list fell
  back to the V-model chains, so the one key meant to opt out did not, unlike
  `required_traceability: []`. `[]` now means no coverage is checked (and the
  release writes no matrix report); unset still means the V-model defaults.

### Changed

- **A system requirement must have an origin.** Nothing was required upstream of a
  SYS, so one with no CRS and no risk control behind it passed `verify dhf
  --strict`. The default rules now include `SYS satisfies CRS, or covered by RCM`
  (an RCM that lists the SYS under `implements`), using a new rule option,
  `or_covered_by`. It is a rule in `global.yaml` like the others: a project
  rewrites it, for instance without `or_covered_by` to require a CRS always, or
  drops it. Existing DHFs with such a SYS start failing until it is linked.
- **`build plan` and `item get` follow the project's own relationships.** The
  plan prompt's link table was fixed text and its check expected a fixed
  `CRS → SYS → SRS/SYSARCH → SWDD` cascade; both now come from the project's
  doc types and `traceability_matrices`, so a custom type or link field is
  described to the model the way the checks read it. `all_linked_uids` is built
  from the link fields the type declares, so a project's own field is in it (it
  also now includes fields like `affected_items`, `target_release` and
  `included_items`). Projects on the standard chains see no difference.
- **A link's target type is checked, and a link counts as coverage only in a field
  that can mean it.** `SYS satisfies RISK-001` passed `verify dhf --strict`
  although a SYS satisfies a CRS; it now fails (`SYS-001.satisfies → RISK-001:
  RISK is not one of CRS`), and `item create|update` refuses it. A SWDD listing
  `SRS-002` under `module` no longer makes SRS-002 count as implemented.
  Dangling targets are now found in `item_multiselect` fields too (a defect's
  `violated_requirements`, a release's `included_items`). Existing DHFs with
  such links start failing until they are corrected; an `item update` of an
  item that carries one is refused until it is.
- **`verify dhf` flags placeholder text.** A title or content field that is only
  `TBD`, or that says "Replace with your own", warns, and fails under `--strict`;
  the untouched starter DHF used to pass `--strict` and `build release` shipped
  it. The patterns are `placeholder_patterns` in `global.yaml` (a project
  replaces the list, `[]` turns the check off). After `init`, `verify dhf` now
  warns about every starter item until you replace them, and a strict CI fails
  until you do.

### Fixed

- **`build release` shipped a CR that `verify completion` fails.** It only checked
  that the CR's status was `completed`, which anyone can write; hand-editing
  one let a release through with four closure errors. It now runs the closure
  gate for each included CR, with `--junit` when given, and warns when Test
  evidence could not be checked. A DHF whose change requests were closed before the closure
  fields existed baselines them once, in a REL item: see
  [Change requests you already have](docs/adopting.md#change-requests-you-already-have).
- **The release's traceability report followed only the first configured
  matrix.** Every matrix in `traceability_matrices` now gets one, so the chain
  from risk to control is in the release's own evidence.

### Added

- **What each command answers with is declared in one place.**
  `medharness/results.py` has a model for the `verify` envelope and for the
  reports of `build plan`, `build code`, `build soup`, `build release` and
  `init`. The field tables in `docs/interface.md` are generated from them, and
  tests validate real command output against them, so the document cannot drift.
  Declaring them found one undocumented field: `pr_comments` in the plan and
  code reports.

## [0.48.0] — 2026-09-30

### Added

- **Item adapters.** Where items are kept is now a setting: `store:` in
  `DHF/config/global.yaml` (default `type: yaml`, the files under `DHF/items/`).
  An adapter implements `dhfkit.adapter.DHFAdapter` — `load_all`, `load_by_uid`,
  `save`, `delete`, `used_ids` — and another system is installed as an entry
  point in the `dhfkit.adapters` group. The schema, links, IDs and lifecycle stay
  the same on top of it, and the item types and rules are still configured in
  `DHF/config/`. `verify changes`, `build plan` and `build code` compare files in
  Git and refuse another store, naming it.
- **`medharness` depends on an interface, not a class.** It calls
  `dhfkit.store.open_store` and sees only `DHFStore`; a guard fails the build if
  any module under `medharness/` imports the store, an adapter or the loader.

### Changed (breaking for `dhfkit` as a library)

- **Names now say what each thing is.** `dhfkit.local_adapter.LocalDHFAdapter`,
  the class that held the schema, links, IDs and lifecycle, is
  `dhfkit.item_store.ItemStore`. `LocalDHFAdapter` now names what it always
  stood for in the adapter design: the implementation for a DHF of YAML files
  (`dhfkit/local_adapter.py`), one of the adapters behind `DHFAdapter`. Code that
  imported the old class changes `LocalDHFAdapter` to `ItemStore`, or better
  calls `open_store(dhf_root)`.

### Fixed

- **`build code` looked for the code it wrote only under `apps/` and `packages/`.**
  A project with its code anywhere else, `src/` included, got an empty
  `files_changed`, and on a revision the model was shown no diff of its earlier
  work. The default is now the whole repository except the DHF;
  `MEDHARNESS_CODE_PATHS` still narrows it.
- **`build plan` reported `ok` for a design with a dangling link or a
  traceability cycle,** which `verify dhf` then failed in CI. Its own validation
  now reports both, and the fix pass is given them.
- **The fix prompts and the plan prompt told the model to run
  `verify dhf` twice in a row,** a leftover of merging `validate schema` into it.
- **`verify completion` held only CRS, SRS, SYS and SOUP to verification.** The
  list was written into the command, so an item type a project added (hardware
  requirements, say) closed its change requests without anyone asking whether the
  item was verified. A type now counts when its config declares a
  `verification_method`.
- **`item create` and `item update` crashed with a traceback on `--data '[1]'`,**
  a JSON array or scalar. They now exit 1 with "--data must be a JSON object".
- **`build release --version ''` was accepted,** and a version such as `../x`
  would have named files outside `--out-dir`. The version must now be letters,
  digits and `. _ + -`; anything else is a usage error (exit 2).
- **`verify soup` told the reader to run `build soup --write`,** an option that
  no longer exists (`build soup` always writes). The documented-commands guard
  now also reads the commands that messages in `medharness/` tell people to run,
  so a stale hint fails the build instead of a reader.

### Changed

- **`AGENTS.md` sends every DHF read and write through `medharness item`.** The
  section said only "never by editing IDs", so an agent handling a request
  outside a CR read and edited the YAML directly, skipping schema checks, ID
  allocation and the lifecycle. It now says to read with `item list|get`, write
  with `item create|update|transition` and never edit files under `DHF/`, and to
  run `verify dhf` after any change. `init` adds the section only when it is
  missing, so an existing project replaces its `## Design History File` section
  with the one in [ai-workflow.md](docs/ai-workflow.md#with-the-coding-agent-you-already-use).

## [0.47.0] — 2026-09-28

### Changed (breaking)

- **The `workflow` group is gone. Contract 19.0.**
  - `workflow check-changes` is now **`verify changes`**. It diffs the working
    tree, so uncommitted and untracked files count, and it never needed
    GitHub, so it runs locally before a commit as well as in CI. `verify` now
    means "judges from what is on the machine: the DHF and the working tree,
    never GitHub".
  - `workflow check-approval` is **removed**. It checked for an approving
    review of the PR's head commit, which GitHub's branch protection already
    enforces on the server with *Require approvals* and *Dismiss stale pull
    request approvals when new commits are pushed*. A check in the PR's own CI
    can be edited by that PR; branch protection cannot.
  - Migration: rename `workflow check-changes` to `verify changes`; delete
    `workflow check-approval` steps and turn on the two branch-protection
    settings for `main`.

## [0.46.2] — 2026-09-28

### Fixed

- **`item update` rewrote the whole item file to change one field.** Pinning
  ContourLab's SOUP-001 version re-quoted, re-wrapped and re-blocked twenty
  lines of a controlled record, so the review diff hid the one real change.
  An update now replaces only the top-level fields whose value changed; every
  other line stays exactly as written. New items are written as before.

## [0.46.1] — 2026-09-28

### Fixed

- **`--pr` revised whenever the PR had any review, including the approval that
  starts the develop stage.** ContourLab's CR-014 develop runs both went into
  revision mode on four reviews that were approvals or requests against older
  commits. Only a review requesting changes, or a review with something to say
  (a body or inline comments), on the PR's current commit now counts; an
  approved or unreviewed PR generates. The revision prompt carries only those
  reviews and their comments.

## [0.46.0] — 2026-09-28

One rule for where a `build` command's work goes. Contract version 18.0.

### Breaking Changes

- **Without `--pr`, a command changes local files and commits nothing; with
  `--pr N`, it is running in CI for that PR and writes into it.**
  - `build plan --pr N` and `build code --pr N` now commit and push what they did
    to the PR's branch, besides posting their warnings on it. They revise from
    the PR's reviews only when a reviewer has said something, so the first run
    on a new PR generates. A push that fails is an error in the answer; the
    work stays in the working tree. The job needs git's user configured.
  - `build soup` no longer takes `--write`: it writes the SOUP items in the
    working tree, and commits nothing.
  - `build release` keeps `--write`. Recording a release is a controlled act,
    and without it the release is a preview that changes nothing.

## [0.45.0] — 2026-09-28

Documents are what a release ships. 16 commands. Contract version 17.0.

### Breaking Changes

- **`build doc` is removed; `build release` renders every document.** Nothing
  called it — not the prompts, not the services, not ContourLab's CI — and what
  it wrote into the DHF went stale: a specification is rendered from the items,
  so a committed copy is the same content twice, and nobody regenerated it.
  - To preview specifications, the SBOM or the traceability matrix, run
    `build release --version <any> --out-dir <dir>` without `--write`; it changes
    nothing.
  - A specification's version is now the release version, and its file name
    carries it (`SRS_Specification_1.2.0.html`). It used to be counted from the
    copy committed in `DHF/documents/specs/`, bumped when the content changed;
    the items' git history and each release's evidence are the revision history.
  - `DHF/documents/specs/*.md` and `DHF/documents/exports/` are no longer read
    or written; delete them. Your own templates, `DHF/documents/specs/*.md.j2`,
    still override the defaults.
  - `document_specifications.<type>.output` is no longer read.
- `build release` answers with `warnings`: each SBOM component without a purl,
  and why — what the removed `sbom` command printed.
- The documented-commands guard now reads the repository's own CI workflows,
  where the starter check still called `build doc`.

## [0.44.0] — 2026-09-27

One CLI. `dhfkit` is the storage library underneath and no longer a command;
every command sits under the verb that says what it touches. 17 commands, from
20. Contract version 16.0.

### Breaking Changes

| Was | Now |
|---|---|
| `dhfkit item list\|get\|create\|update\|transition` | `medharness item …`, unchanged otherwise |
| `dhfkit validate` | `medharness verify dhf`, which already ran it |
| `dhfkit doc TYPE` | `medharness build doc TYPE` |
| `dhfkit sbom` | `medharness build doc SOUP --format cyclonedx`, written to `DHF/documents/exports/sbom.cdx.json` or `--out-dir`. The SBOM is the SOUP register rendered, as a specification is the requirements rendered. Stdout mode is gone |
| `medharness doctor` | Removed. `verify dhf` reports what is wrong with a DHF |
| `--fail-on-uncovered`, `--fail-on-missing-method`, `--fail-on-drift` | `--strict` on `verify dhf`, `verify tests` and `verify soup`: what would warn fails |
| `build release --traceability-type` | Removed. The report follows the first chain in `traceability_matrices` |
| `build release --run-id`, `--run-url`, `--commit` | Removed. The manifest records the commit from git; the artifacts belong to the CI run that made them |

AGENTS.md written by earlier versions of `init` names `dhfkit` commands;
replace its "Design History File" section with the one in adopting.md.

## [0.43.2] — 2026-09-27

### Fixed

- A refused `item update` said "The DHF could not be read", which sends the
  reader looking for a broken file when the DHF is fine and only the update was
  refused. It now says `CRS-013 not updated: …`.

## [0.43.1] — 2026-09-27

### Fixed

- **`dhfkit item update` wrote values its own schema rejects**, such as
  `verification_method: Test` where the doc type wants a list. The next read
  failed on that file — and with it every command, including the `item update`
  that would have corrected it. It now checks the merged item against the doc
  type before writing, refuses with the message `dhfkit validate` gives, and
  leaves the file untouched. `item create` already did. Found migrating
  ContourLab.

## [0.43.0] — 2026-09-27

Two ways to run the same steps: unattended in CI, or by the coding agent an
engineer already has open. Contract version 15.0.

### Added

- **`build plan --prompt` and `build code --prompt`** print the stage — its
  steps and this CR's DHF context, exactly what the CI agent is given — for an
  agent that is already running, and start nothing. Locally this replaces
  starting a second, permission-skipping agent on an engineer's machine. It is
  the one command output that is Markdown, not JSON.
- **`init` writes `AGENTS.md`**, read by Cursor, Codex, Copilot, Gemini CLI,
  Windsurf and most other coding agents, with the product context and a short
  "Design History File" section: which high-level command to run to start,
  design, build, check and close a change. `CLAUDE.md` is `@AGENTS.md`, since
  Claude Code reads AGENTS.md only when there is no CLAUDE.md. A project that
  predates this copies the section from adopting.md.

### Breaking Changes

- **`workflow check-changes` compares both ways.** A DHF item the branch
  changes that the CR's `affected_items` does not list now fails, apart from
  the CR itself. Nothing else recorded such a change: `verify completion`
  checks only what is listed. `build code` now rewrites `affected_items` from
  the branch too, as `build plan` does, and `build plan`'s steps record it for
  an agent working locally.

### Fixed

- **`init` overwrote an existing `CLAUDE.md`.** It now adds to `AGENTS.md` and
  `CLAUDE.md` if they exist and replaces neither.
- **The `build code` prompt's coverage check could not run**:
  `medharness verify tests --dhf DHF …` puts `--dhf` after the command, which
  is a usage error. Its agent never saw its coverage gaps — the likely reason
  ContourLab's CR-014 run left a requirement untested. It now runs
  `verify completion --cr`, which checks exactly the CR's items.
- `build plan`'s prompt ran `dhfkit validate traceability`, removed in 0.20.0.
- The prompts called `python -m dhfkit`, which fails wherever `python` is not
  the environment medharness is installed in; they call `dhfkit` and
  `medharness`.
- The documented-commands guard ran `--help`, which exits before Click checks
  the rest of the line, so both faults above passed it. It now parses each
  documented command line with Click.

## [0.42.0] — 2026-09-27

Found by the first real `build code` run on the 0.39+ surface, in ContourLab.

### Changed

- **`build plan` and `build code` leave their work uncommitted.** The prompts
  say so, and if the agent commits anyway — the project's `CLAUDE.md` told it
  to — its commits are undone with their changes left staged, and the answer
  carries an `agent_commits_undone` warning. A job that ran `git add -A` found
  nothing to stage, pushed nothing, reported success, and the agent's commit
  died with the runner.

### Fixed

- **A file the agent created and did not commit is now in the change set.**
  `items_changed` and `files_changed` came from `git diff origin/main`, which
  does not see untracked files — so an item `build plan` created and left
  uncommitted was missing from the CR's `affected_items`.
- `items_changed` and `files_changed` are the branch's change set against
  `origin/main`, across every run, not the run's own. The stderr summary said
  `files: +5 ~2` as if the run had made them; it now says `files on the branch`,
  and adopting.md says what the fields hold.
- The prompts sent the model to `DHF/items/09_cr/` for the CR, which is not
  where the default puts it; they now say `dhfkit item get`.

## [0.41.0] — 2026-09-27

One field per relationship. Contract version 14.0.

### Breaking Changes

- **SYS loses `derives_from` and `implements`.** SYS had two fields pointing
  at CRS, `satisfies` and `derives_from`, and SYS and RCM each had an
  `implements` pointing at the other, so one relationship could be recorded two
  ways. What remains: `SYS.satisfies` → CRS, and `RCM.implements` → SYS, which
  is the one `required_traceability` checks. A SYS item that still carries
  either field fails `dhfkit validate`, naming it. To migrate: move the IDs in a
  SYS's `derives_from` into its `satisfies`; for each ID in a SYS's
  `implements`, add that SYS to the RCM's `implements`; then delete both lines.
- **A CR moves to `completed` only with `affected_items` recorded** (`[]` if it
  changed no item), which is what `verify completion` already required. The two
  disagreed: a CR could be closed that the closure gate then failed.
- **The example `soup-sources.yaml` is no longer in the package's defaults
  directory.** Nothing read it; it only sat beside the files that are defaults.
  The documented example in adopting.md is the reference, and it was broken the
  same way the packaged one had been — a multi-line command in a quoted YAML
  string, which YAML folds to one line. It is now a block scalar, and a test
  parses it.

## [0.40.0] — 2026-09-27

A smaller surface: 20 commands, from 22, and 38 options, from 55. Contract
version 13.0.

### Breaking Changes

| Was | Now |
|---|---|
| `medharness workflow github-event` | Removed. Route events in the workflow's own `if:` — [ai-workflow.md](docs/ai-workflow.md#wiring-it-into-github-actions) has a sketch |
| `dhfkit init` | Removed. `medharness init` scaffolds a DHF; delete the sample items if you want it bare |
| `medharness build dhf` | `medharness build soup` — it syncs SOUP, and the name said the whole DHF |
| `--junit FILE` and `--junit-dir DIR` | One `--junit PATH`, a file or a directory, on `verify tests`, `verify completion` and `build release`. A path that does not exist is now a usage error (exit 2) rather than silently read as "no tests" |
| `verify tests --require-method` | `--fail-on-missing-method`, like `--fail-on-uncovered` and `--fail-on-drift` |
| `dhfkit sbom --stdout` | `dhfkit sbom --output -` |
| `workflow check-approval --cr CR --pr N` | `--pr N`. `--cr` was only echoed back; `cr_id` is gone from the answer |
| `build code --ci-failures FILE` | Removed; nothing used it |

### Changed

- Removed three compatibility leftovers nothing produced: the `allowed_parents`
  doc-type field (replaced by `required_traceability`; a config that still has
  it loads and ignores it), a plain-string branch in the traceability report's
  test list, and a duplicate `reviewer` entry in the loader's allowed fields.

### Fixed

- The SBOM's tool version, from `dhfkit sbom` and `build release`, was always
  `unknown`: it asked for a `dhfkit` distribution, and the package is
  `medharness`.


## [0.39.0] — 2026-09-27

### Breaking Changes

- **`verify completion` reads `affected_items`; `proposed_new_items` is gone.**
  The prompt told the model to list the items it had just created, and the
  gate then checked that those items existed — the model's report on its own
  work, matched by title. `build plan` already records, in code, every item
  the run changed as `affected_items`. The gate now requires that field (`[]`
  if none), checks every ID in it exists, and checks verification for those.
  `details.missing_items` is a list of IDs. `proposed_new_items` is no longer a
  CR field, so a CR that carries one fails `dhfkit validate` — delete the line.
  A CR planned without `build plan` records its items with
  `dhfkit item update CR-NNN --data '{"affected_items": [...]}'`.
- **`build plan --pr` and `build code --pr` read review comments through `gh`.**
  They called the GitHub REST API directly and needed `GITHUB_REPOSITORY`.
  Now they go through the same `gh` helper as every other GitHub call, which
  finds the repository from the checkout. In `diagnostics.github_feedback`,
  `repo_env_present` and `token_env_present` are gone. A failed fetch now
  reports `gh_error` with gh's own reason, replacing `http_error` and
  `transport_error`. The warning codes are now
  `github_{comments,reviews}_unavailable`.
- **`medharness context` is removed.** Contract version 12.0.
  - **Why:** nothing ran it. The CI recipe, the adopting guide, the scaffold
    and the prompts never invoked it, and `build plan` and `build code` built
    their own view of the DHF in `prompt_assembly.py`. That view had drifted
    from the command's: risks reached only `build plan`, and the command
    narrowed the module map while `build code` saw all of it.
  - **Instead:** read items with `dhfkit item list` and `dhfkit item get`,
    and ask `verify dhf` whether the DHF holds together. `verify tests`
    answers test coverage, which `context --junit` used to report.
  - **Inside:** `services/context.py` is now the one definition of what the
    AI stages are told about a CR. Both prompts render it. The scope comes
    from the CR's own state: every item summarized until the CR records
    `affected_items`, then those items in full with the modules that own
    them.
  - **The prompts:** `build plan` no longer gets "manual verification
    candidates". The list named every SYS item with no `TC-` item linked, and
    no default doc type creates `TC-` items, so on a real DHF it named every
    SYS item. `build code` now sees the modules that own the CR's affected
    items instead of every module.

### Changed

- **The `workflow` gates can be tested without Git or GitHub.** Each one now
  splits into a reader and a judge. The judge is a plain function:
  `judge_branch` for `check-changes`, `judge_approval` for `check-approval`,
  and `parse_github_event` for `github-event`. Tests pass it values instead of
  patching `subprocess`, environment variables or files. CLI output is
  unchanged.
- **`parse_github_event(event, event_name, *, manual_cr_id, changed_files)`**
  takes the payload as a dict. `read_event(event_path, environ)` reads it and
  `$GITHUB_EVENT_NAME` the way a step sees them. The `head_ref`, `merged` and
  `merge_commit_sha` overrides are gone because nothing passed them.
  `GitHubLifecyclePlan` is now `{stage, action}`: the fields it copied from the
  context are read from the context. Fields that describe the event
  (`merged`, `review_state`, `labels`, `dispatch_stage`, `issue_number`) are
  set the same way for every event kind. Before, each of fifteen code paths
  set them by hand.
- **`medharness/cli/` has one file per verb.** `ci.py` held `verify`,
  `workflow`, and `build plan`/`build code`; `analyse.py` held `build release`
  and `build dhf`. They are now `verify.py`, `workflow.py` and `build.py`,
  plus `output.py` for the shared JSON and stderr helpers. The command bodies moved without changes.
- **One traceability implementation.** `medharness/core.py` (`MedHarnessCore`)
  and `medharness/graph.py` (`GraphEngine`) were a second graph beside
  `services/traceability.py`. Their only production use was the traceability
  matrix in `build release`. That matrix is now built in
  `services/traceability_report.py` by functions of items and item types, and
  the output is identical. The rest of `GraphEngine` (orphans, coverage,
  upstream and downstream traversal, cycle checks) had no production caller
  and is gone, together with its tests. `verify dhf` still checks orphans and
  cycles through `services/traceability.py`.
- **`medharness/_helpers.py` is gone.** Its release-bundle rendering is now
  `services/release_artifacts.py`, and the JUnit option handling is now
  `cli/options.py`. `_make_adapter` wrapped `LocalDHFAdapter` and nothing else.
  The dead-code guard now covers every service module instead of that one
  file.
- **`services/ci.py` (1,400 lines) is split by gate.** It is now
  `services/verify_dhf.py`, `verify_tests.py`, `verify_soup.py` and
  `verify_completion.py`, plus `services/envelope.py` for the shared result
  envelope. `build_evidence_bundle` moved to `services/release_artifacts.py`,
  beside its only caller. `compute_item_coverage` went with `context`.
  Function names and behaviour are unchanged.
- **`verify soup` takes its two osv.dev calls as arguments.** `soup_gate`
  accepts `query` and `lookup`, which default to `osv_querybatch` and
  `osv_vuln`. Its tests pass fakes instead of patching `urllib`. An
  unreachable osv.dev is now recognised by any `OSError`, which includes a
  bare socket timeout. Before, only `URLError` was caught, so a socket timeout
  crashed with a traceback.
- **A failed `gh` call returns gh's reason** (its stderr) instead of an empty
  string. `doctor`'s `gh auth status` check goes through the same helper and
  now has unit tests. Before, it had none.
- **`dhfkit.traceability.LINK_FIELDS` is public.** `medharness` imported it
  as `_LINK_FIELDS`, which crossed the package boundary. The boundary guard
  only caught `obj._private` and missed `from dhfkit... import _private`. It
  now catches both.

### Fixed

- **`dhfkit item update` and `item transition` rewrite the item where it is.**
  They wrote to the doc type's configured directory, so an item kept elsewhere
  — a DHF laid out before the default directories changed, `09_cr/` where the
  default is `07_cr/` — gained a second file with the same ID, and
  `dhfkit validate` failed on it. Every `build plan` that updated such an item
  did the same. Only a new item goes to the configured directory. Found
  migrating ContourLab.

- **`workflow check-approval` reads every page of reviews.** `gh api
  --paginate` applies `--jq` to each page separately, so the filter built one
  array per page. From the 31st review on, the output held several arrays,
  failed to parse, and the gate reported "the pull request's reviews could
  not be read" on a PR that had been approved. The filter now emits one
  review per value, and every value is read.
- **This repository's `DHF/README.md` is the current template.** It still
  taught `AI-harness/context.md`, `.github/prompts/`, `change plan` and
  `validate traceability`, all long gone. A guard now holds it to
  `dhfkit/templates/README.md`.
- **`build release --traceability-type` no longer drops specifications.** The
  option was passed as the list of specifications to render, so
  `--traceability-type SYS` bundled the SYS specification alone. It now
  chooses only the traceability matrix's columns. Every specification is
  always bundled.
- **Every `gh` call picks its token the same way.** The session store read
  `$GITHUB_TOKEN` before `$GH_TOKEN`, while comment posting and the approval
  gate read them the other way round. So one run could act as two identities.
  All three now go through `services/gh.py`, which uses the order `gh` itself
  uses: `--token`, then `$GH_TOKEN`, then `$GITHUB_TOKEN`.

## [0.38.1] — 2026-09-27

### Fixed

- **`build release` no longer changes the DHF.** It rendered each specification
  into `DHF/documents/specs/` and `DHF/documents/exports/` and copied it to
  `--out-dir`, so even a dry run left the working tree modified. It now renders
  them straight into `--out-dir`, at the version `dhfkit doc` would give them;
  the only thing it writes to the DHF is the REL item, with `--write`. Updating
  the specifications in the DHF is `dhfkit doc`'s job. Found migrating
  ContourLab.
- **Messages name the commands that exist.** `verify completion` told a reader
  to "re-run generate-dhf Step 4", and prompts and messages still said
  `generate-dhf`, `develop-cr` and `ci cr-complete`. They now say `build plan`,
  `build code` and `verify completion`, and `verify completion`'s stderr lines
  are tagged `[completion]`. A guard scans the package's source and prompts for
  retired names, as it already did the docs.

## [0.38.0] — 2026-09-27

### Breaking Changes

- **`dhfkit validate schema` is now `dhfkit validate`.** The group held one
  command. It checks every item against its doc type's schema and that no two
  files claim one ID, and answers `{valid, errors, item_count}` as before.
  Contract version 11.0.

## [0.37.0] — 2026-09-27

Configure less, learn fewer commands, integrate through a file format.

### Breaking Changes

- **The defaults live in the package; a project keeps only what it changes.**
  `init` used to copy about 900 lines of config and eleven templates into every
  project, which froze them at the version that scaffolded them — and `upgrade`
  existed only to reconcile the copies. Now the doc types, lifecycle,
  traceability rules and templates are read from the package, and a project
  overrides them file by file:

  | To change | Do this |
  |---|---|
  | A setting | Set its key in `global.yaml`; it replaces the default key |
  | An item type | `DHF/config/doc_types/<type>.yaml` replaces the default type of that code |
  | A type you don't use | `omit_doc_types: [UC]` in `global.yaml` |
  | A template | A file of the same name in `DHF/documents/specs/` |

  `init` writes 17 files, not 42: a `global.yaml` holding the project name, the
  DHF README, the sample items, `CLAUDE.md` and `.gitignore`. **`upgrade` is
  removed.** Existing projects keep working unchanged — their copies override
  the defaults they duplicate; delete the ones you have not changed to follow
  the defaults again.

- **One `context` command.** `context overview`, `context implementation` and
  `context for-stage analyze|design|develop` become `context [--cr CR]`.
  Without `--cr`: every item summarized and the traceability verdict. With it:
  the CR, the items it affects in full and the modules that own them — or every
  item, when the CR has not recorded `affected_items` yet. The stage argument
  encoded what the CR's own state already says.

- **One `dhfkit doc` command.** `doc generate` and `doc export` become
  `doc TYPE|ALL --format md|html|pdf` (default `md`), answering `md_path` in
  every format — `generate` called it `output_path`.

- **The config is the one place for traceability rules.**
  `verify dhf --coverage-pair` restated coverage the config defines, and
  `verify tests --requirement-type` defaulted to `SRS, SYS, CRS`, hardcoded in
  three places. Both flags go. The requirement types are the doc types whose
  `role` ends in `_requirement`, so a project's own requirement type is checked
  without a flag. (Design items track a verification status too; they are not
  requirements.)

- **The item file format is the integration contract; the `DHFAdapter`
  protocol is removed.** No command could take a backend other than the YAML
  store, so the protocol promised a plugin mechanism that did not exist, and two
  of its methods were leftovers nothing called. `interface.md` now specifies the
  format as the way another system integrates: export into `DHF/items/`, then
  `dhfkit validate schema` and `medharness verify dhf`.

- `CONTRACT_VERSION` moves to `10.0`.

### Added

- **A CR can be cancelled.** `cancelled` was a lifecycle state and a terminal
  phase in the code, and no transition reached it; a CR whose pull request
  closed unmerged could only be left in `design` or `develop`. It now
  transitions from `new`, `design` or `develop`.

### Fixed

- **A DHF not named `DHF` wrote its specifications outside itself.** Output
  paths resolved from the DHF's parent and assumed its name; `dhfkit init` hid
  this by writing its own paths. They now resolve against the DHF, and paths
  written the old way still land where they did.
- **`verify dhf` reports a malformed item as a finding**, in its envelope and
  naming the file, rather than stopping as if the gate had not run. That is the
  job the gate exists to do.
- `test_cli_doc_export.py` found its doc types with a `doc list` command that
  does not exist, and CI and `CLAUDE.md` both told pytest to skip it — it never
  ran. Removed; PDF export is tested in `test_document_generation.py`, which
  skips when the native libraries are missing, so the suite now runs whole.

## [0.36.1] — 2026-09-27

### Fixed

- **`init` from a checkout and `init` from PyPI wrote different files.** The
  `docs/reviews/.gitkeep` template never reached the wheel, so an installed
  `init` wrote 42 files where the source wrote 43 — and 0.36.0's changelog and
  `architecture.md` described the source. The template is gone: `build plan`'s
  reviewer creates `docs/reviews/` when it writes the first review. A test now
  builds the wheel and requires every scaffolded template to be in it.

## [0.36.0] — 2026-09-27

Simpler to install, to scaffold and to read. Nothing a command returns changes.

### Changed

- **Four fewer dependencies.** `python-frontmatter`, `python-docx`,
  `python-dateutil` and `python-dotenv` were declared and never imported.
  `gitpython` backed a single `git log` — now a subprocess, like the rest of the
  git handling — and it printed "is not a Git repository" to stderr on every
  load of a DHF outside git, up to five times per command. A DHF outside git
  is supported and now says nothing.
- **The `[ai]` and `[full]` extras are gone.** `[ai]` installed `google-genai`,
  which nothing imports: the AI stages call the `claude` CLI or a provider's
  HTTPS API. `[full]` was `[ai]` plus `[docs]`. `pip install medharness[docs]`
  is the one extra, for PDF output.
- **`init` writes 43 files, not 46, and nothing nobody reads.**
  `.github/prompts/cr-analyze.md` and `cr-develop.md` were scaffolded and kept
  current by `upgrade`, and no code or prompt read them. `AI-harness/context.md`
  claimed `build plan` read it; only the code review mentioned it, as optional.
  The product context now lives in the `CLAUDE.md` that `init` writes and both
  stages read. Existing projects keep their files; nothing reads them.
- **`global.yaml` starts with 13 lifecycle states, not 21.** `analyzing`,
  `developing`, `in_review`, `designing`, `implementing`, `verified`,
  `validated` and `retired` were declared and used by no item type. Only new
  projects are affected; `global.yaml` is yours once scaffolded.
- **README rewritten** — 304 lines to about 200: what it checks, what a project
  looks like on disk, how it fits your tests, CI and existing tools, then the
  command reference. `architecture.md` rewritten against the code.

### Fixed

- **`build release` could print WeasyPrint's install banner on stdout, ahead of
  its JSON.** With WeasyPrint installed but cairo/pango missing, importing it
  prints to stdout — and the release imported it even for HTML output, to try a
  PDF traceability matrix. The import now sends that banner to stderr, and the
  matrix is rendered in the `--doc-format` asked for.
- **The docs said the analysis works on a DHF kept in Jira.** No command can
  read anything but the YAML store. The README, `adopting.md` and
  `architecture.md` now say how integration actually works: export items into
  `DHF/items/` in the YAML format.
- The DHF README that `init` writes named `dhfkit validate traceability` and
  `dhfkit report`, which do not exist, and three removed directories. The
  documented-commands guard now reads the project templates and the model
  prompts as well as `docs/`.
- `CR.target_release` named a doc type `RELEASE`; the release type is `REL`.
- ContourLab was described as a production adoption. It is an example project.

## [0.35.0] — 2026-09-26

A review of every command, option and document. The surface is now seven
top-level commands on `medharness` — `build`, `context`, `doctor`, `init`,
`upgrade`, `verify`, `workflow` — and one rule for finding the DHF on both CLIs.

### Breaking Changes

- **`build release` replaces `evidence bundle` and `release baseline`.** One
  command, one output directory: the baseline, software BOM, CycloneDX SBOM,
  specifications, traceability, test evidence, and a manifest hashing every
  file — written last, so it covers the baseline too. The `evidence` and
  `release` groups are gone.

  It checks the DHF with `verify dhf`'s own gate, coverage gaps failing, instead
  of the bundle's private "acceptance gate". That gate failed **every** starter
  DHF: CR, DEF, REL and SOUP items were "orphans" for not linking anywhere,
  which they are not meant to. `--continue-on-gate-failure` existed to get past
  it, and is gone with it.

  `--write` records the REL item **only when every check passed**. Before, a
  release whose BOM collection or artifact writing failed was recorded anyway,
  with errors beside it.

  The shipped CI recipe no longer builds evidence on every push to `main`; the
  tag-triggered `release` job runs `build release`.

- **`--dhf` goes before the command, and defaults to `DHF`.** Five `medharness`
  commands also accepted it after the command; the rest rejected it. It now
  lives only on the root of both CLIs, so from a project root neither needs it.
  `dhfkit`'s `COMPLIANTFLOW_DHF` environment variable — the name of an earlier
  product — is gone, and so is the undocumented `dhf` alias for `dhfkit`.

- **`verify dhf --run-schema/--run-traceability` are removed.** Nothing turned
  them off except two tests, and turning both off made the gate pass having
  checked zero items.

- **`doctor` and `init` answer in JSON**, like every other command, with the
  readable lines on stderr. `doctor --json` is gone. `init`'s printed next steps
  named a removed command and an option the command no longer took; they now
  run as written.

- `CONTRACT_VERSION` moves to `9.0`.

### Fixed

- **`docs/interface.md` taught callers to discover gates through
  `medharness gates`, removed in #299** — the section's code block was empty
  and the agent example called it. The document now carries a table of the six
  gates, checked against the CLI. Two gates were listed as always blocking
  while having flag-controlled warnings: `verify tests` and `verify soup` are
  `conditional`.
- **The documented-commands guard passed every `dhfkit` example vacuously.**
  `dhfkit`'s root raised "`--dhf` must be set" before Click could say "No such
  command", and the guard only checked that phrase was absent — so
  `dhfkit validate links`, removed long ago, stayed in `ai-security.md`. It now
  requires `--help` to succeed, and reads commands written as Python argument
  lists too.
- The gate manifest listed `--dhf` as each gate's required option and omitted
  three real ones; it is now checked in both directions.
- Stale text corrected across `CLAUDE.md`, `architecture.md`, `adopting.md`,
  `ai-security.md`, the README, prompts and templates: a `ci` command group,
  `cr workflow`, `approval import`, `validate links`, `generate-dhf`,
  `develop-cr`, a design-review check `verify completion` stopped making in
  0.30, and a closure gate said to run "after the merge".
- `doctor`'s `gh` check printed `gh auth status`'s whole block, cut off
  mid-word; it now reports the account line.

### Changed

- Every option has help text — 39 had none. Command summaries now say what the
  command decides: `verify dhf`, `verify soup` (which also checks drift),
  `verify tests`, `verify completion`, `build plan` and `build code` (which take
  any `provider:model`, not only Claude), `workflow github-event`,
  `context overview`.
- Removed code nothing called: the `/approve`–`/reject` comment parser, stage
  labels, `close_pr` and `post_comment` from the approval flow retired in
  0.24–0.30; `workflows/cr_intake.py` and `dhfkit/change_requests.py`, the
  backend of the `cr workflow` commands removed in 0.24; the label helpers; the
  safety-class constants 0.31 left behind; and the always-empty
  `compliance_reports`.
- `docs/adopting.md` gains a section on cutting a release.

## [0.34.0] — 2026-09-26

### Fixed

Every one of these is a DHF or repository that could not be read, answered as
if it had been read.

- **A malformed config file crashed every gate.** A `global.yaml` or doc type
  that was not valid YAML, was a list rather than a mapping, or had a field of
  the wrong type raised straight out of the loader: all five gates answered
  with a traceback. The loader now names the file and the fault, and every
  command exits 1 with nothing on stdout — the documented "the gate never ran",
  which is how a schema fault in an item was already reported.
  `DHFDataError` existed for exactly this and nothing raised or caught it; now
  both happen.

- **A malformed item was printed onto stdout and then dropped.** An item file
  that was not YAML, or was a list, hit a bare `except Exception` that `print`ed
  `Error loading …` to **stdout** — so the first line of a gate's answer was not
  the envelope — and returned nothing. The item then left every coverage
  denominator it belonged to: a broken SRS turned `1/3 covered` into `1/2`, and
  a gate whose remaining rows were green would have passed. It is now an error
  naming the file. `dhfkit validate schema` reports it as a finding, as it does
  any other bad item.

- **`workflow check-changes` passed a CR that broke its promise, once the
  config was gone.** Loading the CR was wrapped in a `try` that caught
  `FileNotFoundError` and skipped the promise check. A DHF that exists but will
  not load now stops the gate. A CR that does not exist still passes — that is
  a PR the gate does not apply to.

- **"Could not read the diff" was the same answer as "nothing changed".**
  `collect_path_changes` returned three empty lists for both, so:
  - `workflow check-changes` in a repo with no remote, or a shallow clone
    without `origin/main`, told the developer their CR had not changed what it
    promised, and to run `build plan`. It now says it could not diff, gives
    git's reason (`fatal: bad revision 'origin/main'`), and says how to fix it.
  - `build plan`'s self-check validated no changed items and reported clean —
    then wrote an empty `affected_items` onto the CR from that same empty
    change set. It now ends `completed_with_errors` saying the items were not
    checked, and does not write to the CR. The error is added after the fix
    loop, so it does not buy an LLM fix pass for a git problem.
  - `build code`'s `files_changed` reported no files changed.

  `collect_path_changes` now raises `DiffUnavailable` with git's own reason.

### Changed

- `artifacts.files_changed` (`build code`) and `artifacts.items_changed`
  (`build plan`) are `null` when the diff could not be read, rather than an
  empty `{created, updated, deleted}` claiming nothing changed. A caller that
  iterates them must handle `null`. `CONTRACT_VERSION` is unchanged: no key was
  renamed or removed, and the change fails loudly rather than silently.

- `context for-stage --help` described `design` as returning the affected
  items. It returns every item, summarized, on purpose: `affected_items` is
  empty until `build plan` writes it, and `build plan` needs the whole DHF to
  choose between creating an item and updating one. The code and its tests
  were right; the docstring and the README row are corrected.

## [0.33.1] — 2026-09-18

### Changed

- **`workflow check-changes --help` says what it checks.** The summary line
  still opened with "Validate that a single branch carries the expected coupled
  CR changes", which is the sentence that made the command need explaining in
  the first place. It now leads with the question — did the branch change the
  items the CR said it would — and spells out the three cases: a promised item
  the branch never touches, a CR that promised nothing and changed no DHF item,
  and the `--code-path` requirement that is skipped unless you pass it.

  The two callbacks were still named `verify_branch` and `verify_approval`
  after 0.33.0 renamed the commands. No behaviour change.

## [0.33.0] — 2026-09-18

### Breaking Changes

- **Both `workflow` gates say what they ask.**

  | Was | Is now |
  |-----|--------|
  | `workflow approval` | `workflow check-approval` |
  | `workflow branch` | `workflow check-changes` |

  Each named the object it looked at rather than the question it asks. `branch`
  was the worse of the two: it reads a CR's `affected_items` and checks the
  branch diff actually changed those files, which "branch" says nothing about.

  The old names fail with "No such command" — both are in the retired-names
  guard, which checks the CLI and every document an adopter reads.

  The `gate` field follows the command, so an envelope that said
  `workflow approval` now says `workflow check-approval`, and `workflow branch`
  now says `workflow check-changes`.

  `CONTRACT_VERSION` moves to `8.0`.

## [0.32.0] — 2026-09-17

### Breaking Changes

- **Three verbs.** Every command now sits under the verb that matches what it
  reads. The `change` and `automation` groups are gone, and so is the top-level
  `soup-sync`.

  | Was | Is now |
  |-----|--------|
  | `change verify-completion` | `verify completion` |
  | `change verify-branch` | `workflow branch` |
  | `change verify-approval` | `workflow approval` |
  | `change plan` | `build plan` |
  | `change implement` | `build code` |
  | `automation github-event` | `workflow github-event` |
  | `soup-sync` | `build dhf` |

  The rule, now written into CLAUDE.md so the next command has one to follow:

  - `verify` reads the DHF and nothing else. It runs the same on a laptop with
    no remote, no branch and no PR as it does in CI.
  - `build` writes — items, code, or artifacts.
  - `workflow` cannot answer without the repository. These are CI helper
    scripts; a developer working locally never needs them.

  The old rule was "does it need a CR", which split the gates across two groups
  for a reason invisible in the names: a project not running the CR workflow had
  no way to tell which of the six gates applied to it.

  The `gate` field follows the command, so `change verify-approval` in an
  envelope is now `workflow approval`, and `verify branch` is `workflow branch`.

  **No aliases.** The old names fail with "No such command" rather than working
  quietly, so a pipeline learns it was renamed instead of passing on a name the
  docs no longer teach. `tests/guards/test_the_verbs_are_the_surface.py` holds
  that, at the CLI and in every document an adopter reads.

  `CONTRACT_VERSION` moves to `7.0`.

  Not renamed: `evidence bundle` and `release baseline` keep their groups.
  Merging them into `build release` is agreed and not yet built.

### Changed

- `tests/guards/test_gates_sit_where_they_belong.py` now enforces the new rule
  by reachability rather than by name: no `verify` command may reach
  `services/git.py`, `services/pr_approval.py` or the GitHub modules, and every
  `workflow` command must. A `verify` gate that grows a `git diff` three calls
  down is caught.

## [0.31.0] — 2026-09-17

### Breaking Changes

- **The medical-device standard checks leave the open-source tool.** MedHarness
  does not check conformance to IEC 62304's activity table any more; that
  belongs in a separate tool. Removed:

  - `medharness verify classification`, with `classification_gate` and
    `plans_gate` behind it.
  - `software_safety_class`, `classification_rationale` and `safety_activities`
    on `ProjectConfig`, along with `required_activities()` and the
    `safety_activities.yaml` the loader read them from.
  - The verification-level dimension of `verify tests`: `required_test_levels`,
    the `@pytest.mark.dhf_level` marker, the `medharness.level` JUnit property,
    and `TEST_LEVELS` / `JUNIT_LEVEL` / `DEFAULT_TEST_LEVEL` in
    `dhfkit.junit_parser`. `verify tests` is now requirement-to-test coverage
    and nothing else.
  - The seven plan templates under `dhfkit/templates/plans/`. `init` no longer
    scaffolds `DHF/documents/plans/`; a project writes the plans it needs and
    `evidence bundle` still renders whatever it finds there.
  - The empty `13_apr/` item directory the 0.30.0 APR removal left behind.
  - `opt_in` as a `blocking` value — no gate uses it now.

  `CONTRACT_VERSION` moves to `6.0`. A project that declared a class keeps the
  field in `global.yaml` harmlessly; nothing reads it. Declaring a class no
  longer changes any verdict, so a pipeline that was passing keeps passing —
  the gate that could fail on it is gone.

  The commercial tool is where conformance checking will live. Keeping a
  half-built version of it here meant a gate that reported a pass having
  checked nothing, which is the failure mode this codebase keeps producing.

## [0.30.0] — 2026-09-16

### Breaking Changes

- **Approval records leave the DHF. The pull request is the record.** The `APR`
  doc type, `dhfkit/approval.py`, and the approval check inside
  `change verify-completion` are all removed, along with `--pr` on that command.
  `change verify-approval` is now the only gate that rules on approval, and it
  reads the PR's reviews.

  The reason APR existed was that a label and a `docs/reviews/*.md` file lived
  outside the DHF, "absent from the traceability matrix, from evidence bundles,
  and from every gate". Measured, the record never got there either: no `APR`
  specification is generated, no APR row appears in the traceability report, and
  `global.yaml` configures no document for it. Its one advantage over a review
  was never built. A review also names the commit it approved; the function that
  derived the same for an APR had no caller.

  Migration: drop `--pr` from `change verify-completion` and call
  `change verify-approval --cr X --pr N` for the approval. Existing `APR-*.yaml`
  items become unknown doc types — delete them, or keep the doc type in your own
  `DHF/config/doc_types/`.

- `cr_closure_gate` no longer takes `pr_number`. `CONTRACT_VERSION` is `"5.0"`.

### Removed

- `dhfkit.approval` entirely: `record_approval`, `find_approvals`,
  `import_review_files`, `resolve_approval` and their helpers. The last three had
  no caller at all; `record_approval` was reachable only from a CLI helper whose
  own command went in 0.26.0.
- 841 lines net.

### Changed

- `tests/unit/test_one_definition_of_approved.py` guarded two gates agreeing on
  "approved". With one gate left it guards the separation instead — that closure
  takes no pull request and reads no approval record, which is how a second
  definition would creep back.


## [0.29.1] — 2026-09-16

### Fixed

- **The closure gate told a reader to run a command that does not exist.** Its
  "no approval record" message named `approval act`; the `approval` group went
  in 0.26.0 when its one gate moved under `change`, and the message kept the
  name. A developer recording an approval by hand was sent to a dead command
  and away from the one that works.

  It now prints a runnable `dhfkit item create --type APR …` with the CR filled
  in, and mentions `--pr N` as the alternative.

  `test_no_source_names_a_dead_command` missed it: that guard matches full
  command lines, not a bare name quoted in prose.

### Added

- `tests/guards/test_a_fix_hint_can_be_run.py` extracts the hint from the gate's
  own error, runs it verbatim, and re-runs the gate. A hint that names a real
  command but does not resolve the finding fails too.


## [0.29.0] — 2026-09-15

### Breaking Changes

- **`change verify-approval` no longer takes `--stage`.** It was required and
  never changed a verdict. 0.26.0 caught that it was unread and recorded it in
  the output instead of asking why it was required; 0.27.0 removed the part of
  the output it had been recorded in, leaving it inert again — with a README
  sentence still explaining the mechanism. Two runs differing only in `--stage`
  produced byte-identical JSON.

  Nothing is lost: the commit is what separates the stages. A design approval
  stops matching the head the moment code lands, so the develop stage needs its
  own review whether or not anything is told which stage is asking. The stderr
  tag is now `[approve]` rather than `[design-approve]`.

  Callers drop the flag: `change verify-approval --cr CR-034 --pr 42`.

- **`check_approved` is removed** — a wrapper over `approval_evidence` with no
  production caller. `approval_evidence(pr_number, *, token)` loses its `stage`
  parameter and the `stage` key it returned.

### Added

- `tests/guards/test_a_required_option_changes_the_answer.py` pins the approval
  gate's required options to what it actually reads.
  `test_no_parameter_is_decorative` could not catch `--stage`: it reads function
  bodies, and `stage` was read — it reached a dict literal.


## [0.28.0] — 2026-09-14

### Breaking Changes

- **The result store is gone.** `DHF/test-results/`, the
  `test_integration.result_store` config, `dhfkit.result_store`, and the adapter
  and API methods behind it (`get_test_result`, `get_all_test_results`,
  `record_test_result`, `get_test_result_items`, `import_results_from_file`,
  `pull_results_from_artifacts`) are removed, along with the `DHFAdapter`
  protocol methods that required them. `CONTRACT_VERSION` is now `"4.0"`.

  Nothing ever wrote it. `inject_junit_results` says so in its own docstring —
  "without storing to DHF … held in-memory only" — and no CLI command reached
  the writing methods at all. A scaffolded project got an empty directory, a
  config key pointing at a file that would never exist, and a `.gitignore`
  comment explaining that the directory "holds verification evidence —
  including manual review records that exist nowhere else".

- **The traceability report no longer has a `test_results` section.** It was
  populated from the store, so it was empty in every report ever generated,
  including with `--junit` supplied. An auditor reading the evidence bundle saw
  "Test Results: none". Requirement-to-test coverage was always reported from
  the JUnit evidence itself, under `coverage`, and still is.

- **`dhfkit.artifact_fetcher` is removed** — GitHub, GitLab and Jenkins artifact
  fetchers whose only caller was `pull_results_from_artifacts`.

### Changed

- `MedHarnessCore._refresh_verification_status` sets every verifiable item to
  `not_verified` directly instead of deriving it from an empty store, and the
  JUnit merge no longer looks for stored records to preserve. Behaviour is
  unchanged: evidence comes from the JUnit batch, and an item with none is
  `not_verified`.
- `test_network_calls_have_timeouts` probed one named file to prove its scan
  reached something. That file is one of the ones deleted here, so the probe
  counts across both packages now.


## [0.27.0] — 2026-09-14

### Breaking Changes

- **A gate returns the verdict and what it found, and nothing else.** `details`
  is no longer serialised; the envelope is `{gate, passed, summary, errors,
  warnings}`. It carried a structured second copy of the same findings that no
  caller has ever read — not ContourLab, not the evidence bundle, not any
  shipped workflow — while accounting for 76% of the payload. The only readers
  were the CLI, rendering its own stderr lines from it in the same process, and
  the test suite. `CONTRACT_VERSION` is now `"3.0"`.

  A caller branches on `passed` and the exit code, and prints `errors` and
  `warnings`. `summary` says what was checked, which is how a real pass is told
  from a gate that examined nothing.

  The structures are still there in-process (`GATE_RESULT_KEYS`), so the log
  reads exactly as before, including the `PASS [coverage] …` lines.

### Fixed

- **`verify soup` returned `warnings: []` beside two warnings in its own log.**
  The gate returns from three places and only one assembled the messages, so
  `skipped` items and every drift finding reached stderr and never the envelope.
  A caller reading JSON saw a clean run. Assembled once now, shared by all three.
- **One finding was printed in two spellings.** The cycle and dangling-link
  lines were rebuilt in the CLI (`CRS-001 → SYS-001`) beside the gate's own
  wording (`CRS-001 -> SYS-001`). The CLI prints the gate's string.
- Three README rows named keys the gates do not return (`results.coverage`,
  `safety_class`, `missing_plans`, `rationale`, `vulnerabilities`). The column
  documenting them is gone with `details`, so the whole class cannot recur.

### Added

- `tests/guards/test_a_finding_reaches_the_caller.py` — every FAIL/WARN in a
  gate's log must be in its `errors`/`warnings`, a failing gate must say what
  failed, and stdout must be the envelope exactly. Plus one test that pins
  content: consistency alone cannot see a finding dropped from both channels
  at once, which is what the soup bug did.


## [0.26.3] — 2026-09-14

### Fixed

- **The shipped release workflow no longer requires branch protection to be
  off.** Its "Commit REL item" step ran `git push origin HEAD:main` with
  `GITHUB_TOKEN`, which fails on any repository whose default branch requires a
  pull request — the normal configuration for a controlled repo, and the one
  this tool exists to support:

  ```
  remote: error: GH006: Protected branch update failed for refs/heads/main.
  ```

  Pushing a *branch* is never blocked, so the step now pushes
  `chore/release-baseline-<version>` and opens a pull request with `gh pr
  create`. No PAT, no third-party action, and the REL item reaches `main`
  through review like every other DHF record. The job gains
  `pull-requests: write`.

- **The same step pushed even when there was nothing to commit.**
  `A || B && C` groups in bash as `(A || B) && C`, so an empty change set
  skipped the commit and ran the push anyway. It is now an explicit `if`.

- `docs/adopting.md` carries the corrected recipe; a guard already required the
  two to match verbatim.

### Added

- `tests/guards/test_shipped_workflows_respect_protection.py` — nothing we ship
  may push straight to the default branch, and the release job must keep the
  permission and the conditional it needs.


## [0.26.2] — 2026-09-13

### Fixed

- **`change plan` no longer reports success without the fields closure
  requires.** `triage_result` (Step 1) and `proposed_new_items` (Step 4) are
  written by nothing but the prompt — the model is told to run `dhfkit item
  update`, and no code checked that it did. A run that skipped either step
  returned `outcome: ok`, and the omission surfaced much later at
  `change verify-completion`, whose own message says "re-run generate-dhf
  Step 4" — naming a producer that had already declared success. All thirteen
  CRs in the one real adopter are missing both.

  Both are now checked by `validate_generate_dhf`, so they reach the fix pass
  with a runnable `dhfkit item update` and are corrected inside the same run
  rather than failing a CR weeks later. A rejected CR stops at Step 1 and is
  exempt; an empty `proposed_new_items` is a complete answer and passes.

  `validate_generate_dhf` takes `cr_id` again — it was removed in 0.26.0 as a
  parameter the body never read, which it was; this gives it one.


## [0.26.1] — 2026-09-13

### Fixed

- **A Claude session that cannot be resumed no longer fails the whole run.**
  `change plan --pr N` and `change implement --pr N` store a session id in a PR
  comment and pass it to `claude --resume` next time. The transcript lives in
  `~/.claude` on the machine that created it, so on a CI runner — a new machine
  every run — the resume always fails:

  ```
  No conversation found with session ID: 158a6d1a-…
  ```

  That step is critical, so one unusable session id turned the run into
  `tool_error` and the CR stage never advanced. The step now runs again without
  the session, records `resume_unavailable` in its step details, and raises a
  `resume_session_unavailable` warning. The revision prompt tells the model to
  read the branch and carries the PR feedback inline, so the session was
  continuity, not a precondition. A failure that is not a missing session is
  still reported as before — no blanket retry.


## [0.26.0] — 2026-09-13

The same pass, continued one level down: not which commands should exist, but
whether each one does what its name and its options say.

### Breaking Changes

- **`medharness approval check` is now `medharness change verify-approval`.**
  It requires `--cr`, so it is a CR-workflow gate, and it belongs beside
  `change verify-branch` and `change verify-completion`. This also retires the
  `medharness approval` group and the collision with `dhfkit approval`, which
  the CLI boundary table needed a paragraph to explain. Its output is now the
  same gate envelope the other six use — it had been answering in its own shape.
- **Seven options that recorded nothing are gone**: `--author` and `--cr` on
  `dhfkit item create` / `item update`, `--by` on `dhfkit item transition`, and
  `--author` on `medharness release baseline` and `medharness soup-sync`. They
  all ended at an auto-commit path that no entry point enabled.
  `item update SRS-001 --author bob.dev` left no trace of bob anywhere.
  Attribution is the commit that carries the change, which is what the scaffold's
  own release workflow already does. Thirteen places taught the agent to pass
  them; all have been corrected.
- **`medharness context implementation` prints JSON to stdout** instead of
  requiring `--out-dir` and writing two files. Its siblings always did, and the
  README's own example did not run.
- **The auto-commit path is gone.** `LocalDHFAdapter(auto_commit=...)`,
  `GitRepository.commit_file` / `commit_item_change`, `ItemSaver(git_repo=...)`,
  and the `author` / `cr_id` / `performed_by` parameters that fed them are
  removed from the adapter, `dhfkit.api`, and the `DHFAdapter` protocol.
  `CONTRACT_VERSION` is now `"2.0"`. `dhfkit` never committed in any shipped
  configuration and should not: a per-item commit fights the change-request
  branch it runs inside, and the record of who changed an item is the author of
  the commit that carried it. `GitRepository` keeps its read side
  (`item_ids_ever_added`, `get_file_history`), which the ID-retirement and
  approval-revision logic depend on.
- **`Item.history` is removed.** `dhfkit` never wrote it and the saver stripped
  it whenever it was empty, so it was an empty list on every item in every DHF —
  a field that looked like an internal audit trail and held nothing. Migration:
  if any of your item YAML files carry a `history:` key, delete it, or schema
  validation will reject the item as having an unknown field. Neither MedHarness's
  own DHF nor ContourLab's had one.

### Fixed

- **`context overview` and `context implementation` no longer tell an agent a
  broken DHF is sound.** `traceability.valid` came from coverage alone, so a DHF
  with a link cycle reported `valid: true` while `verify dhf` failed the same DHF
  on the same run. `valid` is now the whole verdict, and the cycles, dangling
  links and required-rule failures come with it.
- **`project` was empty for every relative `--dhf`.** It came from
  `Path("DHF").parent.name`; it now comes from `project_name` in the config.
- **`change verify-completion` charged a CR with the DHF's backlog.** The
  verification check ran over every item of every type the CR proposed, so a
  starter `SRS-001` with no declared method failed an unrelated CR's gate and
  blocked its merge. It now reads only the items the CR touched.
- **`--stage` did nothing.** It reached the signature of `approval_evidence` and
  no further, so `--stage design` and `--stage develop` returned the same
  verdict, and the docstring still described the labels replaced in 0.24.0. The
  commit is what separates the stages — a design approval goes stale the moment
  the code lands. `stage` is now recorded in the evidence and documented as a
  record, not a filter.
- **`change verify-branch` now takes `--dhf`** like its three sibling gates, and
  the gate manifest declares it.
- **`dhfkit validate schema` writes its result to stdout.** It reported only to
  stderr, so a caller could not read the error list.
- **`change verify-completion`'s docstring said "use after a CR branch is
  merged".** It reads the working tree and always ran on either side.

### Changed

- Four service parameters that no body read are gone: `governance_dir`,
  `continue_on_gate_failure` (the CLI honours it itself), `cr_id` on
  `validate_generate_dhf`, and `performed_by` on `lifecycle.execute_transition`.
- The README's command tables now give each command's return value and the
  situation it is for.

### Added

- `tests/guards/test_no_parameter_is_decorative.py` — a parameter no body reads
  is a promise the function does not keep, and neither a type checker nor a test
  that calls the function will notice.
- `tests/guards/test_no_text_names_a_dead_option.py` — prompts, docs and the
  shipped workflows may not name an option the command does not have.
- `tests/unit/test_context_agrees_with_the_gate.py`,
  `tests/unit/test_closure_blames_only_its_own_cr.py`.
- `test_gates_manifest` checked that declared options exist; it now also checks
  that required ones are declared.

## [0.25.0] — 2026-09-13

A review of the command surface, command by command, asking of each what it is
for rather than who happens to call it. 51 commands to 29.

### Breaking Changes

**Gates**

- **`verify verification` is merged into `verify tests`.** They took the same
  four arguments and overlapped on §5.7, and `ci_test_coverage_gate` never read
  `verification_method` — so a requirement verified by Inspection came back two
  ways: uncovered from one gate, manual sign-off from the other. Neither was
  wrong about its half. The declared method now decides what counts as verified.
  A missing method warns; `--require-method` makes it block.

- **`verify branch` → `change verify-branch`**, **`verify completion` →
  `change verify-completion`.** These read `affected_items` and
  `proposed_new_items`, fields `change plan` writes, and mean nothing to a
  project not running the CR workflow. Grouped under `verify` with the other
  four, the README read as "wire all six into CI".

- **`verify branch` now checks the CR it is given.** `--cr` previously reached
  only `details.cr_id`; the verdict came from "did any DHF item change at all",
  which passed a branch that edited something unrelated and failed any PR
  without a CR. It now compares the CR's `affected_items` against the diff. A
  branch with no CR is no longer this gate's business.

- **`verify soup` carries both halves of §8.1.2.** It scanned for CVEs without
  knowing whether the register it scanned was current. A package in a lockfile
  with no SOUP item was never queried at all — it did not come back clean, it
  came back absent. Drift warns by default and blocks under `--fail-on-drift`;
  `--manifest` names the files to compare against.

- **`verify completion --pr` reads the pull request's reviews**, the same
  evidence `approval check` uses since 0.24.0. Without it an APR item is still
  the record — that is the approval which never had a PR.

**Commands removed**

- **`medharness gates`.** Everything it described was available from
  `verify --help`, each subcommand's `--help`, and `docs/interface.md`. The one
  thing only it carried — the IEC 62304 clause mapping — was read by nothing but
  its own print statement.
- **`medharness analyse risk-impact`** duplicated `verify branch`, which already
  emitted the same `risk_impact` with the same evidence on every PR.
- **`medharness analyse soup-drift` → `medharness soup-sync`.** It both reported
  drift and, with `--write`, changed the DHF, so what it returned was neither a
  verdict nor a document. Detection moved into the gate; the write stayed an
  action. A gate that edits the DHF it is judging has no business being one.
- **`soup-sync --cr`.** It reached only the git commit message — it did not
  check the CR existed, link the item to it, or touch `affected_items`, so the
  association lived in git and never in the DHF.
- **`find_affected_risks`, `build_risk_chain`, `format_traceability_report`.**
  The last had no callers at all; the second's only output was read by the last.
  `check_traceability` computed a risk chain on every run for a reader that did
  not exist.

**Behaviour**

- **`soup-sync` no longer invents a purpose.** Every item it created carried
  `purpose: "Dependency from PyPI"`, which satisfies "is it documented" and
  answers nothing §8.1.2 asks. The field is left empty and `verify soup` reports
  the gap.

### Added

- **A SOUP register document.** `doc export` produced specifications for ten
  item types and SOUP was not one of them, so the only form the register took
  was CycloneDX — meant for a scanner, not a reviewer. It generates like every
  other spec and lands in the evidence bundle.
- **`dhfkit.paths.config_file`** — where a config file lives is the store's to
  answer. Takes a root rather than an adapter, so a DHF with no `global.yaml`
  can still be inspected.

### Fixed

- A traceability cycle failed the build without saying so: `check_traceability`
  computed `passed` without consulting cycles and reported "All checks passed",
  while no stderr line named the cycle at all.
- The documented CI recipe ran `medharness evidence bundle --dhf DHF`. `--dhf`
  is a group option there, so that job exited 2 on an adopter's first merge.
- Five source strings told a reader — and the model — to run
  `dhfkit validate traceability`, removed in 0.20.0. Three were prompt strings.

## [0.24.0] — 2026-09-12

### Breaking Changes

- **`medharness approval check` reads the pull request's reviews, not a label.**

  It used to run `gh pr view --json labels` and pass when `cr:approved/design`
  was present. A label can be added or removed by anyone with write access, names
  no author, carries no timestamp, and is not tied to a revision — it recorded
  that someone clicked, not that anyone reviewed. Meanwhile `verify completion`
  required an APR record, so one workflow held two unrelated definitions of
  "approved".

  The gate now passes when an approving review covers **the commit the PR would
  merge**. That last part is what a label cannot express: approval of work that
  has since changed is not approval of what ships. A stale approval is reported
  by name and commit rather than silently accepted.

  It fails closed — unreadable reviews, an unknown head commit, or a review whose
  commit cannot be determined all block rather than pass.

  **A pipeline that passed this gate by applying a label will start failing.**
  That is the fix, not a regression: nothing was verifying that a human had
  looked. Have a reviewer approve the PR.

  The JSON payload drops `label` and gains `head_sha`, `approvals`,
  `stale_approvals` and `reason`.

## [0.23.0] — 2026-09-12

### Breaking Changes

**The command surface went from 51 to 32.** It had grown by accretion: a CI
pipeline's individual steps had each become a command, and `dhfkit` had taken on
work that belongs to analysis.

- **`dhfkit soup-sync` is now `medharness analyse soup-drift`.** It read
  dependency manifests from outside the DHF and diffed two sets. Both are
  analysis, and the analysis has to work for a team whose DHF lives in Jira.

- **`dhfkit release-baseline` is now `medharness release baseline`.** It judged
  whether every included CR was `completed` — a rule over a set of items.

- **Removed as internal state or GitHub glue:** `automation session get/put`,
  `change advance`, `change status`, `approval parse`, `approval act`,
  `cr check-status`, and all four `cr workflow` commands. `change advance` moved
  one GitHub label to another; `gh pr edit --add-label` does that without
  pretending it is design control.

- **Removed from dhfkit as internal structure:** `config doc-types`, `doc list`,
  `test list`, `item delete`, `approval import`, `approval show`. A DHF is a
  change-controlled record, so deleting an item outright is not a routine
  operation — retire it through a CR instead.

- **`dhfkit validate links` is gone.** Link integrity needs the whole item set,
  so `verify dhf` reports it; the check itself stays on the write path.

- **Merged, because each pair asked two halves of one question:**
  `item transitions` into `item transition` (omit the target state to list them),
  `verify plans` into `verify classification` (§4.3 and §5.1 together — its
  `details` JSON now nests under `classification` and `plans`), and
  `medharness dhf context X` is now `medharness context X`.

### Added

- **`medharness analyse risk-impact --since-ref`** — which risks the changes
  since a ref touch, by walking changed item → the risk controls implementing it
  → the hazards those controls mitigate. `find_affected_risks` has existed since
  0.20.0 and only `verify branch` called it, so the question ISO 14971 asks on
  every change had no way to be asked directly.

- **`dhfkit.paths.config_file`** — where a config file lives is the store's to
  answer. Takes a root rather than an adapter, so a DHF with no `global.yaml`
  yet can still be inspected.

### Fixed

- The storage guard caught both moved modules joining paths into the DHF
  themselves. They now ask dhfkit.

## [0.22.0] — 2026-09-12

### Breaking Changes

- **`medharness verify code` is removed.** It was registered as an
  always-blocking gate citing IEC 62304 §5.5, and its validator was `return []`.
  It printed `PASS [validate-code] ... deterministic checks passed` on every run
  and could not do otherwise.

  Three things went with it. The AI workflow recorded three telemetry steps
  (`validate_initial`, `validate_after_fix`, `validate_after_review_fix`) with
  status `ok` for validation that never ran. The fix-retry loop those steps
  gated — 70 lines that re-invoke the model to repair findings — was unreachable
  in production; tests kept it alive by patching the validator to return errors
  it structurally could not return. And the code-review prompt told the reviewer
  that schema, traceability and `@links:` annotations "have been verified
  mechanically. Do not re-derive them" — false on that path, and an instruction
  to skip the checks.

  A green check recorded as evidence for a check that never ran is the worst
  failure available to a design-control tool. If your pipeline calls
  `verify code`, delete the step: it never reported anything.

  Gate count is now 8. `verify dhf`, `verify tests`, `verify branch`,
  `verify soup`, `verify plans`, `verify classification`, `verify verification`
  and `verify completion` are unaffected.

- **`verify dhf` JSON dropped `orphans` and `deprecation_warnings` in 0.21.0.**
  Restated here because the 0.21.0 notes reached PyPI with a CI recipe that did
  not run — see below.

### Bug Fixes

- **The documented CI recipe had a job that always failed.**
  `medharness evidence bundle --dhf DHF` — `--dhf` is a group option, not a
  command one, so the evidence-bundle job exited 2 on an adopter's first merge
  to `main`. Every documented invocation is now `medharness --dhf DHF <command>`.

- **`dhfkit` was still documented as doing traceability analysis**, which moved
  to `medharness` in 0.20.0. `architecture.md` contradicted itself on the point,
  and `ai-security.md` carried the same stale wording.

### Internal

- `uv.lock` said medharness 0.12.1 while `pyproject.toml` said 0.21.0 — nine
  versions of drift, because no job or test read the file. The hygiene job now
  runs `uv lock --check`, and the dhfkit suite installs with `uv sync --locked`.

- The test suite reported 1885 tests and contained 1251. Property guards
  parametrized over a scanned corpus inflated the count —
  `test_storage_does_not_analyse` was 5 assertions reported as 241 tests. They
  now assert on the full offender list. Repo-checking tests moved to
  `tests/guards/`, and a new guard fails when a directory holding tests is
  absent from every pytest invocation in CI.

- New guards, each verified by reintroducing the fault it catches: a public
  service function may not always return an empty list; the CI recipe's commands
  must parse; the README's pinned version must match `pyproject.toml`.

## [0.21.0] — 2026-09-10

### Breaking Changes

- **`verify dhf` JSON no longer carries `orphans` or `deprecation_warnings`.**
  `check_traceability` returned both as hardcoded `[]` — nothing could ever
  write into them. Six files read them anyway: `dhfkit validate` counted them
  as blocking reasons, the text report had an "Orphaned Items" section,
  `medharness dhf context` reported `orphan_count` in three payloads, and
  design validation built fix instructions from `required_parents`, a field no
  orphan dict ever had. None of it could fire.

  A consumer reading `orphan_count` was reading a constant zero, so nothing it
  reported changes — but the key is gone and a strict reader will notice.

  Orphan detection that does work is untouched: the graph's `find_orphans`
  (which is what the verification plan template's `stats.orphans` renders) and
  `soup-sync`'s orphans, a different concept — a SOUP item absent from every
  manifest.

### Internal

- `find_link_cycles` used a hand-rolled colour-marking DFS. `networkx` is
  already a dependency and the graph module already calls `simple_cycles`; 56
  lines became 12 with the same output contract.

- Comments added over the last few versions were trimmed. They had drifted into
  bug post-mortems — four to six lines retelling how a fault was found where one
  states the constraint. 80 comment lines out, 29 back in. `CLAUDE.md` records
  the specific shapes that got past rules it already had.

### Bug Fixes

- **Every CR the AI workflow planned listed itself in `affected_items`.**
  `change plan` writes `triage_result`, `affected_risk_items` and
  `implementation_notes` onto the CR, so the CR is always among the items
  changed on the branch — and `_record_design_impact_in_cr` recorded that whole
  set as what the CR affects, including the CR.

  That is a one-item traceability cycle. It was invisible until 0.20.0 added
  cycle detection, at which point **every planned CR failed the gate that
  shipped to catch broken references.** The reference project hit it on CR-012
  (`affected_items: [CR-012]`) and CR-013 within minutes of upgrading, and
  correctly predicted the next `change plan` run would reproduce it.

  Another CR in the change set is still recorded — only this one is excluded.

  Nothing caught it here because every test of this path fed an empty change
  set: 20 of the 23 mocks standing in for `collect_dhf_item_changes` return
  `{"created": [], "updated": [], "deleted": []}`, and a CR can only appear in a
  change set that is not empty. A check now asserts the suite drives the
  populated case too.


---

## [0.20.0] — 2026-09-09

### Breaking Changes

- **Traceability analysis moved from `dhfkit` to `medharness`.** `dhfkit` stores
  and retrieves records; `medharness` analyses them.

  A change-controlled organisation may already keep its DHF in Jira, Azure
  DevOps or a system of its own, and those manage a single item well. What none
  of them do is take the items together and ask whether the V-model holds —
  whether every system requirement gives rise to a software one, whether a chain
  closes back on itself, which risks a change touches. That analysis is the
  point of this project, so it cannot live inside one storage implementation:
  `dhfkit` is one backend among possible others, and a team swapping it must
  keep the analysis.

  **Removed:** `dhfkit validate traceability`, `dhfkit report`,
  `dhfkit.api.validate_traceability`, `LocalDHFAdapter.validate_traceability`,
  and `get_implementation_context` (which had no callers — only a protocol
  declaration, a stub, and a contract test maintaining an interface nobody
  used).

  **Added:** `dhfkit validate links`, which is what stayed behind — does every
  link name an item that exists. That is referential integrity, and a store
  answers it on its own; a Jira link cannot dangle in the first place.

  `medharness verify dhf` is unchanged and now covers everything the removed
  commands did.

  The adapter protocol lost `validate_traceability` too: a backend had to
  implement the V-model analysis to count as a store.

  The V-model defaults (`default_traceability_rules`, `default_coverage_chains`)
  moved with it — "every SRS must derive from a SYS" is a modelling decision
  about the process, not a storage constraint, and Jira will not enforce it
  either.

  `tests/unit/test_storage_does_not_analyse.py` keeps the line: no analysis
  function may live in `dhfkit`, the analysis may not import a storage backend
  or touch the filesystem, and the adapter protocol may not demand analysis.

### Behaviour changes

- **medharness asks the store rather than the filesystem.** `verify plans` read
  `documents/plans/*.md` directly, and plan-artifact generation walked the same
  directory and guessed at two possible stylesheet locations. Both go through
  the adapter now.

  That needed something from the store first: `list_documents()` returned
  filename stems with the subdirectory discarded, so there was no way to ask for
  the plans. It takes an optional category — `list_documents("plans")` — and a
  companion `document_path()` for callers that must name the file they are
  reporting on.

  **The scaffold is a deliberate exception.** `init` and `upgrade` write DHF
  files directly, because those commands create and maintain the repository
  skeleton rather than the records inside it. Giving `dhfkit` a "write my config
  file" API to satisfy a rule would put storage in the business of scaffolding.
  `tests/unit/test_storage_access_is_bounded.py` holds the exception to those
  two modules and checks the store can answer what the filesystem was asked.

### Bug Fixes

- **`upgrade` parsed `global.yaml` with a regex.** `project_name: Planner  # the
  product` gave the name as `Planner  # the product`; a folded scalar returned
  `>-`; a single-quoted value containing double quotes was truncated at the
  first one. It reads through `ProjectConfig.load()` now — storage owns the
  format, and medharness asks storage.

- **The structural gate stopped reporting a traceability check it could not
  run.** Moving the analysis out replaced a call that had no guard; a failure
  there now says so rather than escaping, matching what schema and
  verification_criteria already did.

## [0.19.0] — 2026-09-09

### New Features

- **`automation github-event` reports the linked issue.** `--github-output` now
  writes `issue_number` alongside the rest of the CR context, read from a closing
  keyword in the pull-request body the payload already carries.

  This exists because of what it removes. The reference project called
  `--github-output "$GITHUB_OUTPUT"` correctly, then ran a second step that
  re-read the same fields with `jq -r '.cr_id // ""'` purely so it could add
  `issue_number` from a `gh api` call. That re-read is where a failed parse
  became an empty `cr_id` flowing to seven downstream jobs, each of which then
  skipped silently — a green run that did nothing, which is the worst outcome a
  compliance tool can produce.

  A bare `#12` is a reference, not a link, and is not reported: naming an issue
  the PR does not close is worse than naming none. An issue linked through the
  GitHub UI leaves no trace in the payload, so an absent `issue_number` means
  "not derivable here" — a workflow needing those still has to ask the API.

  A value is written only when known, so a downstream `if:` sees an absent output
  rather than an empty string.

### Behaviour changes

- **A CR cannot be closed before it carries what closure means.** The shipped
  `cr.yaml` defined five transitions and zero criteria, so `completed` was
  reachable from `develop` with no checks at all. The reference project had
  eight CRs marked `completed` and all eight failed `verify completion`; the
  clearest was one where the AI workflow wrote a good plan, the process broke
  off before the approval gate, and someone transitioned the CR by hand.

  `develop → completed` now requires `implementation_notes`, `affected_risk_items`
  and `triage_result`, and names the missing ones when it refuses. The lifecycle
  engine has supported blocking criteria since it was written — they had simply
  never been configured for the doc type whose purpose is recording that a
  change was carried out.

  The approval record `verify completion` also requires lives on a separate APR
  item, which a per-item criterion cannot see. That check stays in the gate. The
  difference is when the other three are enforced: at the moment someone tries
  to close an unfinished CR, rather than in CI afterwards.

  **What breaks:** a CR closed through `cr workflow complete` without those
  fields is refused. That is the case the change exists for.

### Bug Fixes

- **An unreadable transition criterion passed instead of blocking.**
  `_validate_criteria` was an if/elif chain with no else, so a `check_type` the
  engine did not recognise — a typo, or a key that predates a rename — fell off
  the end and the criterion never blocked. A project would have configured a
  gate, watched it approve everything, and had nothing to distinguish that from
  a gate that was satisfied.

  This is the third instance of the same shape this cycle:
  `required_test_levels` written with the wrong YAML form disabled level
  checking and reported a pass; the `command` example in `soup-sources.yaml`
  collapsed to one unparseable line; a mistyped `check_type` opened the gate it
  was meant to close. An unreadable criterion now blocks and names both the
  criterion and the type it could not read.

  A second check asserts no shipped doc type uses a `check_type` the engine does
  not implement — with the fix, a stale one would block every transition using
  it, which is the safe direction but still a broken scaffold.

- **A transition whose target state is undefined vanished silently.**
  `get_available_transitions` skipped past any transition it could not resolve,
  so a configuration fault looked like a rule: a scaffolded CR could not reach
  `completed`, and the only symptom was that `completed` was absent from the
  list of available transitions. Executing it then said "not allowed from state
  'develop'", blaming the state machine for a gap in the config.

  v0.18.0 fixed the template that caused it. This fixes the mechanism: the
  transition is now reported, marked unavailable, naming the state
  `global_lifecycle.states` does not define.

  That distinction matters because `global.yaml` is project-owned and `upgrade`
  never rewrites it — correctly, since it holds the safety class and its
  rationale. But it also defines the lifecycle states shipped doc types
  reference, so **a project that scaffolded before a state was added can never
  receive it.** Diffing the v0.14.0 scaffold against today, that file is the
  only changed one no upgrade category manages, and `design`/`develop` are the
  only difference in it.

  A second check asserts no shipped doc type targets a state `global.yaml` does
  not define — catching this at the source rather than in a project.

- **An unreadable GitHub event payload looked like an event with nothing to do.**
  A malformed `GITHUB_EVENT_PATH` was swallowed, parsing continued against `{}`,
  and the result was byte-identical to a genuine no-op: `cr_id=None`,
  `mode="skip"`, exit 0. Every downstream job skipped and the run was green.
  In a compliance pipeline the alternative to a red build is not a green build,
  it is a green build that checked nothing.

  It is now reported as a usage error — exit 1, nothing on stdout, no traceback.
  An *absent* payload is still tolerated, which needed a second fix: an unset
  variable becomes `Path(".")`, a directory passes `exists()`, and reading it
  raised `IsADirectoryError` — hidden by the same swallow until it was removed.

- **`upgrade` dropped templates it could not read.** A missing template was
  reported as unavailable; an unreadable one two lines later was skipped, so it
  appeared in none of the four buckets and the summary counted a smaller total
  while still saying everything was current. Both are reported now, and
  `apply_upgrade` no longer overwrites the warning out of its summary — the
  count and entries had survived in the payload while the one line anybody
  reads said "Applied 0 update(s). 27 already current."

- **Two files claiming one item ID went undetected.** An ID is what the rest of
  the DHF points at — `dhf_links`, `affected_items`, an approval's scope, a
  test's evidence. With two items answering to `SRS-001`, `get_item` returns
  whichever the loader saw first and the other exists, unreferenced and
  unreachable.

  Nothing reported it. Each file was individually schema-valid, `validate schema`
  counted them separately and passed, and `verify dhf` returned `passed: true`.
  The only visible symptom was one traceability warning printed twice — which
  reads as a rendering glitch, not as a second item.

  `validate schema` now fails naming both paths, and `verify dhf` with it. The
  filename is still not what makes a duplicate: the `id` inside the file is
  authoritative, so a renamed file with a unique ID is fine and a copy under any
  name is not.

- **A cycle in the traceability graph passed every gate.** The V-model is
  directed: a customer requirement gives rise to a system requirement, which
  gives rise to a software one. Two items each deriving from the other leaves
  neither with an origin, and the matrix stops being one.

  `medharness/graph.py` has had `validate_for_cycles` since it was written. Its
  only caller is not on the `verify dhf` path, so the detection existed, was
  correct, and never ran on anything a project would notice — built and never
  wired, the same as the closure criteria and `soup-sync`.

  Cycles are found next to the other link checks now and reported by
  `verify dhf` naming the path. A self-link counts: an item deriving from itself
  is the degenerate case and just as wrong.

  Wiring it surfaced a second fault: `ci_structural_gate` rebuilds its
  traceability result field by field from a hand-written copy, so `cycles` was
  computed, returned by the adapter, and dropped on the way to the gate. A test
  now asserts no finding key is left behind — the same drift that has bitten
  `_UPGRADE_MAP`, the gates manifest, and the envelope's reader sites.

- **`update_item` reset the lifecycle state on every edit.** Any update that did
  not itself set `status` sent the item back to its initial state — a CR in
  `develop` returned to `new` because someone filled in a field. The comment
  above the code described the intended rule, which is that editing a *stable*
  (approved, released) item returns it for re-approval and clears its approval
  fields; the code applied it to every state.

  Found while adding the closure criteria above: filling in a CR's required
  fields sent it back to `new`, so the act of qualifying disqualified it.

- **Criteria could not express "assessed, nothing found."** Both check types read
  a falsy value as absent, so `affected_risk_items: []` — the way "risks
  assessed, none affected" is written, and what `verify completion` explicitly
  accepts — counted as unassessed. A new `field_present` check distinguishes an
  absent field from an empty one. A criterion stricter than the gate it mirrors
  would refuse a CR the gate would pass.

## [0.18.0] — 2026-09-08

### Behaviour changes

- **Gates now fail where they used to pass silently.** Three cases, all of
  them a check that could not run reporting the same as a clean result:

  - `verify dhf` fails when a check it was asked to make could not be made —
    an unreadable DHF used to report zero findings.
  - Every command reports a DHF it cannot read instead of raising a traceback.
    Exit codes are unchanged; only the traceback is gone.
  - Item IDs are drawn from every ID the repository has ever held, so numbering
    skips a deleted item's number rather than reusing it.

  A project whose DHF is clean sees no change. One that was passing on a fault
  will now see the fault.

### Bug Fixes

- **A scaffolded CR could never reach `completed`.** `cr.yaml` transitions to
  `design` and `develop`; `global.yaml` listed only `designing` and
  `developing`. `get_available_transitions` drops a transition whose target it
  cannot resolve — silently — so the only move available from `new` was
  `rejected`. `completed` was unreachable, and with it `verify completion` and
  every release baseline that requires a completed CR.

  Nothing failed. The transition was simply not offered. The two states are
  defined now, and every doc-type transition target is checked against the
  global lifecycle.

  This affects `transition_item` — the API path, and the one a project using
  `dhfkit` standalone would take. The AI workflow writes CR states directly, as
  `docs/architecture.md` says, so it was unaffected.

  `global.yaml` is project-owned, so an existing project must add the two states
  itself; `medharness upgrade` will not rewrite it.

- **An interrupted write destroyed the item it was replacing.** `save` opened
  the file with mode `'w'`, which truncates before anything is written, so a
  failure part-way through `yaml.dump` — a full disk, a serialisation error —
  left a half-written item that no longer loads. In a DHF that item *is* the
  record. Items are written to a sibling and moved into place with
  `os.replace` now, so an item is either the old one or the new one.

- **Every new item was committed to git as "Updated".** `created` vs `updated`
  was decided *after* the file was written, so `file_path.exists()` was always
  true. The git history is the DHF's account of when an item came into being,
  and it recorded every creation as an edit.

- **A deleted item's ID was handed to the next one.** The next-ID calculation
  looked only at items present on disk, so deleting `SRS-003` and creating
  another produced `SRS-003` again — while git still held the original with
  different content. Every reference retargeted silently: a CR's
  `affected_items`, an approval record's `approves`, a test's `dhf_links`.

  For IEC 62304 traceability an identifier that means two things over a
  project's life is a broken record. IDs are now drawn from every item the
  repository has ever held, not just the surviving ones — the same principle
  the DHF already applies elsewhere: if git knows it, ask git.

  A DHF outside git behaves exactly as before. Costs ~80ms on this repository's
  history, once per item creation.

- **`medharness dhf context overview` crashed without `--dhf`.** It reached
  pathlib with `None` and raised `TypeError: expected str, bytes or
  os.PathLike object, not NoneType`. Three sibling commands wrote the check by
  hand and this one did not, so it now lives in `_make_adapter` — the shared
  choke point every command already goes through.

  All 43 leaf commands are walked from the live CLI and invoked bare, so a
  command added later is covered without editing the test. Each runs in a
  throwaway directory: a walk of a command tree runs `init` like any other
  command, and the first version of that test scaffolded a DHF over the
  checkout and substituted the placeholders inside `dhfkit/templates/`. The
  suite now asserts the checkout is unchanged afterwards.

- **Seven network calls had no timeout.** Every `urlopen` in
  `artifact_fetcher.py` — the GitHub and GitLab API calls behind `evidence
  bundle` and JUnit artifact retrieval. Python's default is to block forever, so
  a hung endpoint hung the CI job until the runner's own limit killed it, with
  nothing pointing at the cause. All carry a 30-second timeout now.

- **Text IO used the runner's locale.** Nineteen `read_text()` / `write_text()`
  calls named no encoding, so on Python 3.11 they fall back to
  `locale.getpreferredencoding()`. A DHF containing any non-ASCII text — a
  requirement title in Chinese, an accented supplier name — reads fine on a
  developer's UTF-8 machine and raises `UnicodeDecodeError` on a runner whose
  locale is `C`. Scaffolding, upgrade, SBOM writing and report export were all
  affected. Verified by reading a DHF with Chinese titles under `LC_ALL=C`.

  Both are checked at the source level across both packages, so a call added
  later is caught rather than discovered during an outage.

- **Two checks could fail silently and the gate still passed.** The
  verification_criteria scan and the manual-review candidate scan were each
  wrapped in `except Exception: pass`. A DHF whose items would not load reported
  zero findings — the same output as a clean one — and `verify dhf` passed. Both
  now record why they could not run, and the structural gate reports it as an
  error.

- **`verify dhf` could pass while carrying errors.** `passed` was computed
  before the messages were built, so an error appended afterwards left the two
  disagreeing — against `docs/interface.md`, where `errors` is what made the
  gate fail. The envelope guard only checked one direction (a failing gate must
  explain itself); it now checks the converse too.

- **One mistyped field in one item crashed nine of thirteen commands.** A DHF
  item with an unknown field raised `ValidationError` out to the terminal as a
  traceback — from `verify dhf`, `verify verification`, `verify completion`,
  `verify soup`, `dhfkit report`, `sbom`, `item list`, `release-baseline` and
  `validate traceability`. Only `dhfkit validate schema` handled it, and a
  hand-edited item with a typo is the likeliest mistake a DHF user makes.

  For the gates this also misreported the fault: exit 1 with nothing on stdout
  is what `docs/interface.md` defines as "a usage error raised before the gate
  ran", so a consumer following the documented pattern would blame its own
  invocation rather than the DHF.

  Both CLIs now report it: `Error: The DHF could not be read: RISK-001.yaml:
  Unknown field 'typo_field' for doc type 'RISK'`. Exit codes are unchanged —
  the gate genuinely could not run — and the traceback is gone.

- **Five of the nine relationship fields in the schema had no dangling-link
  detection.** Two hand-written lists decided which fields were links — one in
  the adapter, one in the checker — and they disagreed. `affected_items`,
  `fixed_in_release`, `found_in_release` and `target_release` were in neither;
  `affected_risk_items` was in the checker but never supplied by the adapter, so
  a check someone had written did nothing.

  A CR pointing at a deleted RISK through `affected_risk_items` went unreported,
  which is exactly the broken reference `find_dangling_links` exists to catch.

  The field set is derived from the doc-type schema now, with the hand-written
  list kept only as a floor. Doc types are project-owned, so a project that adds
  a relationship field gets it checked without editing this package —
  `test_dangling_covers_the_schema.py` covers fields that do not exist yet.

- **The only `command` example in `soup-sources.yaml` could never have run.** It
  embedded multi-line Python in a double-quoted YAML string, and YAML folds those
  newlines into spaces — the script collapsed to one unparseable line. The
  `command` source is the escape hatch for a package manager with no parser, so
  the documented way out of an unsupported ecosystem was itself broken.

  Both examples use a block scalar (`|`) now, and a second one shows the pnpm
  case: `pnpm list --depth 0` chooses the depth, which a hardcoded lockfile
  parser cannot. Direct dependencies are usually what a SOUP register should
  hold — the full transitive closure is rarely a set anyone assesses one by one.

  `test_soup_sources_examples.py` uncomments every example, parses it, checks the
  embedded script compiles, and runs one through `soup-sync` end to end against
  a stub. An example nobody executes is a suggestion, not documentation.

### Internal

- **Four unreachable functions in `_helpers.py`**, 46 lines with no reference
  anywhere — including inside the file itself. A shared-utility module is where
  unreachable code goes to stay, so `tests/unit/test_no_dead_helpers.py` now
  fails on any helper without a caller.

  Scoped to that one module deliberately: a blanket dead-code rule across the
  repo would flag Click commands, pytest hooks and `dhfkit.api`'s public
  surface, and a check with false positives gets suppressed rather than fixed.

  A hand scan had cleared `_run_command`; the guard caught it. That is the
  point of writing the check rather than doing the pass.

- **`medharness` read a private `dhfkit` attribute in ten places.**
  `adapter._config` — a private member of a `dhfkit` class, across the package
  boundary. `dhfkit` is documented as usable standalone, which means it has a
  contract, and a consumer pinned to an underscore has none: any refactor of
  `LocalDHFAdapter` would have broken `medharness` silently.

  `LocalDHFAdapter.config` is a public property now, and `dhfkit.api.get_config`
  serves callers that only have a path. `tests/unit/test_package_boundary.py`
  fails on any private reach across the boundary, by file and line — the import
  direction was already guarded, what a consumer may *touch* was not.

- **CLAUDE.md's CLI table was stale, including the whole gate surface.** It
  listed six `dhfkit` commands and described `medharness` in prose, missing
  `dhfkit init`/`sbom` and `medharness automation`/`doctor`/`init`/`upgrade`/
  `verify`. An instruction file is read as current, so a stale one is worse than
  a thin one. Both tables are now checked against the live command tree in both
  directions, and the `approval` group that exists in both CLIs is explained
  rather than left as a collision.

- `docs/architecture.md` gained the commands it never mentioned (`report`,
  `sbom`, `doctor`, `upgrade`) and the boundary rule above.

- Removed `medharness/workflows/cr_intake.py::find_existing_cr_for_issue`, an
  unused wrapper — the duplicate-CR check it delegated to runs in
  `dhfkit/change_requests.py`.

- **The mock-contract guard could not have caught the defect it was written
  for.** It scanned dict literals passed straight to `patch`. The fixture that
  shipped a broken `soup-sync` was a helper returning `{"uid": …, "type":
  "SOUP", …}` handed to `return_value=[…]` — a call inside a list, invisible to
  that scan, and it kept seven `item["uid"]` reads alive for six releases. Of
  the 82 `dhfkit.api` mocks in the suite, the guard reached 11.

  It now checks every item-shaped dict literal anywhere in a test file, scoped
  to dicts carrying a `type` key because that is what makes a dict an item.
  Artifacts legitimately key the same value `uid` — `soup-sync` orphans and
  `release-baseline`'s `dhf_soup` entries — and carry no `type`. Verified by
  restoring the historical fixture: it fails by file and line.

- **Four tests asserted only that nothing was raised.** A no-op implementation
  passed every one. `test_unreadable_file_does_not_abort_the_scaffold` claimed
  the scaffold continued past the unreadable file and never checked that it
  had; the double-scaffold test never checked the scaffold still existed.
  Each now asserts the property its name claims, verified by stubbing the
  function under test to a no-op.

## [0.17.2] — 2026-09-08

### Bug Fixes

- **`soup-sync` crashed on every real DHF.** It read `item["uid"]` in seven
  places; items carry `id` and always have. `KeyError: 'uid'` on any project,
  empty register or not — so nine manifest parsers, multi-ecosystem support and
  `soup-sources.yaml`, shipped since v0.11.0, could not populate a SOUP register
  at all.

  Its whole suite passed because every test mocked `api.list_items` and
  `api.create_item` with dicts keyed `uid`. The tests supplied a shape
  production has never produced, which is precisely the failure mode
  `test_mock_contracts.py` was written to prevent — and that guard scanned only
  `tests/` and only `medharness.*` patch targets, so `dhfkit/tests/` and every
  `dhfkit.*` mock fell outside it. Half the codebase, and the half that was
  broken.

  Artifact keys stay `uid`: `sync_soup_items` reports orphans and matches with
  that name and existing consumers read it. Only the item reads were wrong.

  Three things now cover this: `soup-sync` runs against a real DHF with nothing
  mocked; the mock-contract guard scans both suites and both packages; and no
  mock of an item-returning API may use a `uid` key — the check that reaches
  `create_item`, which delegates and so has no return shape to compare against.

- **A version range produced a purl that resolves to nothing.** `purl_for`'s own
  docstring says a wrong purl is worse than an absent one, because a consumer
  resolves it against a real registry. It then built
  `pkg:npm/@kitware/vtk.js@%5E34.15.1` from a SOUP item recording `^34.15.1` —
  exactly the harm it claimed to avoid. The reference project found it in the
  first SBOM they generated.

  A range now yields no purl, and the component is still listed with the version
  the DHF records — the SBOM reports the register, it does not clean it up.

  The warning also names the cause per component instead of counting them. An
  unmappable ecosystem and an unusable version need different fixes, and
  `2 component(s) have no purl` said which was needed for neither.

## [0.17.1] — 2026-09-07

### Bug Fixes

- **`release-baseline --manifest` read two formats where `soup-sync` reads
  nine.** It listed `requirements.txt` and `package.json` by hand and failed the
  whole baseline with `completed_with_errors` on the other seven — so a project
  that synced its SOUP register from `package-lock.json`, `go.mod`, `uv.lock`,
  `poetry.lock`, `pyproject.toml`, `Cargo.lock` or `pom.xml` could not then build
  a release from it. Both now route through the same dispatch. A genuinely
  unknown format is still reported rather than swallowed.

## [0.17.0] — 2026-09-06

### New Features

- **`dhfkit sbom` — a CycloneDX 1.6 SBOM from the SOUP register.** The register
  already holds what an SBOM needs — name, version, ecosystem, licence, supplier
  — recorded there because IEC 62304 §8.1.2 asks for it. What was missing was
  the serialisation: FDA's premarket cybersecurity guidance and the EU Cyber
  Resilience Act want a standard machine-readable file, not a project's own YAML.

  ```bash
  dhfkit --dhf DHF sbom                  # writes DHF/sbom.cdx.json
  dhfkit --dhf DHF sbom --stdout         # for a pipeline
  ```

  Each component carries its SOUP id as `bom-ref` and as a `dhfkit:soup_id`
  property, so a finding in the SBOM leads back to the DHF item holding the
  justification and any documented vulnerability acceptance.

  **A component whose ecosystem has no package-URL type is emitted without a
  `purl`**, and the command reports how many. A wrong purl resolves against a
  real registry, so an absent one is safer than a guess.

  **Regenerating an unchanged SBOM leaves the file alone**, timestamp included.
  The serial number is derived from the component set rather than randomised.
  Document generation had this defect once already: a regeneration on a later
  day looked like a content change, and an SBOM can churn on two fields at once.

  No CycloneDX library is used. The subset of the schema an SBOM of libraries
  needs is small, and a dependency added here would become a SOUP item in every
  project that adopts this tool — a cost the tool would then ask its users to
  document.

  `release-baseline` writes one too, as `sbom.cdx.json` beside its existing
  artifacts. `software-bom.json` keeps its own shape, so consumers of it are
  unaffected.

  The release SBOM merges both registers: a package read from a `--manifest` but
  absent from the SOUP register still ships, so it appears with a
  `dhfkit:manifest_source` property rather than a `dhfkit:soup_id`. Omitting it
  would understate the release and hide the §8.1.2 gap. Where a package is in
  both, the SOUP item wins — it carries the licence, supplier and any documented
  vulnerability acceptance.

  The output is validated against the **official CycloneDX 1.6 schema**, vendored
  under `dhfkit/tests/schema/` so the check runs offline and in CI rather than
  skipping. `jsonschema` moves into the `dev` extra for that reason: a document
  claiming `"bomFormat": "CycloneDX"` that nothing checks is an unverified claim
  in a file a project may submit to a regulator.

## [0.16.2] — 2026-09-03

### Bug Fixes

- **`verify tests` did not say why it was checking no levels.** An empty
  `required_levels` has three causes — no class declared, the map is silent for
  that class, or the map could not be read — and they were indistinguishable in
  the output. The reference project, whose per-type mapping was correct, saw
  `{"SRS": [], "SYS": []}` with no mention of a class anywhere in stderr and
  spent a round rewriting YAML that had never been wrong. The gate now warns
  that levels are inert until `software_safety_class` is declared.

- **A gate-level warning could not reach stderr at all.** `verify tests` renders
  per-type rows, and — since the previous release — the envelope when there are
  no rows. A warning about the whole gate while rows exist fell between the two:
  present in the JSON, absent from the log. This is the second time that command
  has dropped a message the envelope carried; the guard now covers the case,
  which the earlier fixture could not reach because it declares a class and so
  never produces such a warning.

- The per-type summary line now reads `19/19 requirements covered`, matching the
  wording of the same finding in `errors`.

## [0.16.1] — 2026-09-03

### Bug Fixes

- **An unreadable `required_test_levels` disabled level checking and reported a
  pass.** The per-type form added in 0.16.0 is a mapping, but the flat form uses
  `-` bullets — so writing the mapping the same way is the natural mistake:

  ```yaml
  required_test_levels:
    - SRS: [unit, integration]     # parses as a list of dicts
    - SYS: [system]
  ```

  That matched no level, required nothing of any type, and the gate passed. The
  only trace was `details.required_levels` reading `{"SRS": [], "SYS": []}` —
  which is also what a correctly-empty map looks like, so an empty `level_gaps`
  read as proof the mapping had worked.

  The reference project made exactly this edit, measured it as a success, and
  committed it believing unit and integration evidence was being enforced. It
  was not.

  `verify tests` now fails when it cannot read the setting, and the error shows
  the correct form rather than only rejecting the wrong one. A misspelled level
  (`integraton`) and a type that is not being checked are reported too — both
  were silently dropped, each quietly weakening the gate.

## [0.16.0] — 2026-09-03

### New Features

- **`required_test_levels` can differ by requirement type.** §5.5 unit
  verification, §5.6 integration testing and §5.7 system testing do not verify
  the same artefact, but the setting was a single list applied to every
  requirement — so a project could demand all three levels of every requirement
  or none of any:

  ```yaml
  required_test_levels:
    SRS: [unit, integration]     # §5.5, §5.6
    SYS: [system]                # §5.7
  ```

  A list still applies to every type, so an existing activity map behaves
  exactly as it did. A type the mapping omits requires no level — silence is
  "not required here", not "inherit the others".

  `safety_activities.yaml` is documented as the project's own interpretation of
  the §5 activity table. Until now it could not hold one: the reference project
  wanted integration evidence for SRS and system evidence for SYS, and the only
  available edit was to drop a level for everything at once.

  The shipped defaults are unchanged. Which clause verifies which artefact
  depends on how a project defines SYS against SRS, and that is not a judgement
  this project should make on anyone's behalf.

  `details.required_levels` is now a `{type: [levels]}` mapping rather than a
  list, and stderr prints one line per type when they differ. `details` is
  documented as gate-specific and unstable; nothing in the envelope changed.

### Bug Fixes

- **A review-file naming mismatch was invisible from both ends.** `approval
  import` globbed `*-Review.md`, so a project whose files are named
  `CR-013-Design.md` saw `0 imported, 0 skipped` with nothing in `errors` — the
  files were never looked at. `verify completion` then failed with "no approval
  record" and nothing connected the two. Every `.md` in the directory is now
  read, and one the importer cannot parse is reported with the pattern it
  expected. `--help` names that pattern too.

- **The verification-level fix hint assumed pytest.** It read
  `Fix: mark a covering test with @pytest.mark.dhf_level("integration")`. The
  gate consumes JUnit XML precisely so it works for any runner; a project whose
  tests are Vitest was sent looking for a decorator that cannot exist in a
  TypeScript file. The hint now leads with the `medharness.level` JUnit property
  and mentions the pytest mark as one way to set it.

## [0.15.0] — 2026-09-02

### Behaviour changes

- **`verify classification` now fails when a declared class has no activity map.**
  It previously warned and exited zero, summarising "all required activities
  present" while checking nothing. Declaring the class is taking the opt-in, so
  a gate that then cannot check anything has to say so in a way CI cannot
  ignore.

  **What breaks:** a project that declared `software_safety_class` but has no
  `DHF/config/safety_activities.yaml` goes from green to red on this gate. That
  is the state `medharness upgrade` used to leave projects in — run
  `medharness upgrade --apply` to obtain the file, then edit it to match what
  your project has agreed. This is why the release is a minor rather than a
  patch.

### Bug Fixes

- **`medharness upgrade` never delivered three scaffold files.** `_UPGRADE_MAP`
  is hand-written, and `config/doc_types/apr.yaml`, `config/safety_activities.yaml`
  and `config/soup-sources.yaml` were absent from it — so a project that adopted
  MedHarness before those files existed never received them, while `upgrade`
  reported everything up to date.

  `apr.yaml` was the hard failure: without the doc type, `dhfkit item create
  --type APR` exits with "Unknown doc type", so the approval records
  `verify completion` requires could not be created at all. Every one of the
  twelve sibling doc types was listed; this one was missed and nothing said so.

  `safety_activities.yaml` failed quietly instead: the gates that depend on it
  ran and passed. See **Behaviour changes** above.

- **`verify dhf`'s verification_criteria warning read as a bug in the gate.** It
  said only "missing verification_criteria" while `dhfkit validate schema`
  passed, so a reader concluded the gate was warning about a field the schema
  never defined. The field *is* defined on CRS/SYS/SRS and is optional; the
  warning now says so and gives the command to fill it.

- **Files the project owns are seeded, not overwritten.** `safety_activities.yaml`
  and `soup-sources.yaml` are created when absent and left alone thereafter —
  managing them like templates would report an edited copy as outdated and
  replace a project's agreed scope on `--apply`.

  `tests/unit/test_upgrade_map_covers_scaffold.py` asserts every file `init`
  writes is claimed by exactly one category, so a template added later cannot
  be forgotten silently. Verified by removing each of the three entries.

### Internal

- **Mocks are now checked against the functions they stand in for.** A mock is a
  claim about what a service returns, and nothing failed when the claim stopped
  being true: the test kept feeding the CLI a shape production no longer
  produced, the line stayed green in coverage, and only the real call path
  broke. That is how `verify branch` shipped a `TypeError` in 0.14.0 — its test
  mocked the service with dicts in `errors` while the service had moved to
  strings.

  `tests/unit/test_mock_contracts.py` compares every literal mock in the suite
  against the shape the real function returns, resolving re-exported patch
  targets and preferring a declared `-> tuple[...]` annotation over inference.
  A service that changes shape now fails there rather than in a pipeline.

  The audit that motivated it found **no stale mock today**: of 173 patch sites,
  most return scalars or empty lists that cannot carry a stale key, and every
  structured one currently matches. The gap was never a backlog of bad mocks —
  it was having nothing that notices when one goes bad.

## [0.14.0] — 2026-09-02

### Breaking Changes

- **Every gate now returns the same envelope.** The only key all gates shared
  was `passed` — five gates meant five shapes, and each new gate added another
  for callers to special-case. Gate-specific payload moves under `details`:

  ```json
  {
    "gate": "verify plans",
    "passed": false,
    "summary": "Class B: 1 plan(s) written, 0 missing, 3 unchanged.",
    "errors": ["development_plan.md is unchanged from the template ..."],
    "warnings": ["integration_plan.md: 6 section(s) still match ..."],
    "details": { "declared": "B", "checked": [...], "unwritten": [...] }
  }
  ```

  A CI script or an agent parses this once and handles any gate, including ones
  that do not exist yet. `errors` are what made the gate fail; `warnings` are
  what it noticed without failing — both plain strings, already phrased for a
  reader, because the machine-readable form is in `details`.

  **What breaks:** anything reading a gate-specific key at the top level of the
  JSON. Exit codes, `passed`, and all stderr output are unchanged, so a pipeline
  that only checks exit status — which is how the reference project consumes
  them — is unaffected.

  `verify soup` no longer carries a private `error` key; an unreachable osv.dev
  appears in `errors`, or in `warnings` under `--offline-mode warn`, like any
  other finding.

### New Features

- **`medharness gates`** — the verification gates, described for whoever calls
  them. `--json` for an agent discovering what it can invoke; plain text for a
  person wiring a pipeline:

  ```
  verify soup  [network]
      SOUP items against the OSV vulnerability database, honouring documented
      per-CVE acceptances.
      clauses:  IEC 62304 §8.1.2
      requires: --dhf
      blocking: always
                An unreachable osv.dev fails by default; --offline-mode warn
                tolerates it for air-gapped runners.
  ```

  CI is deliberately not scaffolded — a pipeline carries a project's runner
  labels, secrets, and branch names, and a generated one would be wrong for most
  teams. That choice only holds up if the interface is described well enough to
  build against, which is what this is. The same manifest serves both readers.

  The registry is hand-written, because the facts that matter most — whether a
  gate blocks, reaches the network, or is inert until a safety class is declared
  — are not expressible as command metadata. A test asserts it against the live
  Click command tree, so it cannot drift.

### Bug Fixes

- **Two gates crashed on their failure path.** Moving gate payloads under
  `details` left several CLI reader sites unconverted: `verify plans` raised
  `KeyError: 'declared'` whenever a required plan was absent, and `verify branch`
  raised `TypeError` on every failure, because the envelope's `errors` are now
  strings while the loop still read `error['field']`.

- **Findings vanished from stderr.** `verify verification` read `missing_method`
  at the top level, so "no verification_method declared" lines were silently
  dropped; `verify branch`'s risk-impact warning became dead code; and
  `verify tests` always printed "seen in this evidence: none".

- **Three gates could fail while saying nothing.** `docs/interface.md` states
  that a failing gate always populates `errors`, and three paths did not: SOUP
  with real vulnerabilities, an explicit `--coverage-pair` failure, and a CR
  missing `proposed_new_items`. A `passed: false` with an empty `errors` is the
  defect the document names.

- **`verify tests` named the wrong cause.** A missing `--junit-dir` failed with
  "Test coverage gaps found." while the envelope correctly said "No JUnit files
  found". Every stderr detail loop in that command iterates `results`, which is
  empty on that path, so nothing but the generic exception text was printed.

- **`verify dhf` never showed its verification_criteria warnings.** They reached
  the envelope and the JSON; the command had no loop that rendered them, so a
  reader of CI logs never saw them.

- **`verify soup` printed every vulnerability twice.** `_render_envelope` and a
  manual loop beside it rendered the same findings. The envelope strings now
  carry severity and the URL fallback, and the manual loop is gone.

- **The branch gate's contract test asserted the superseded shape.** It mocked
  the service with a flat pre-envelope dict and asserted flat top-level keys —
  including `errors` as a list of dicts, which contradicts the documented string
  type. Removing the envelope from `verify branch` entirely left it passing.

  New guards: every envelope message must be findable on stderr, no gate may
  print a finding twice, and SOUP's rendering path is exercised with a stubbed
  osv.dev because the scaffold has nothing checkable to reach it. Each was
  verified by reintroducing the defect it was written for.

- **The interface document's sample manifest drifted from the real one.** The
  exit-code table was corrected while the sample JSON above it kept the
  superseded wording — the same defect class, in the same document, introduced
  by the fix for it. The guard compared only the table's codes; it now parses
  the sample and compares it to `gates_manifest()`.

- **The documented exit codes were wrong.** A usage error raised before a gate
  runs — a missing `--dhf`, for instance — exits **1** with no stdout, not 2. The
  document's own sample consumer would have raised `IndexError` on it. Both the
  document and the manifest now describe the three real cases, and the sample
  checks stdout before parsing.

- **Three gates were not answering with the envelope.** `verify verification`,
  `verify branch`, and `verify code` are implemented outside
  `services/ci.py`, and the discovery test added with the envelope enumerated
  functions named `*_gate` in that one module — so it never saw them. All nine
  now share the shape, and discovery walks the CLI command tree instead, which
  has no such blind spot.

- **`verify branch` put dicts in `errors`.** The envelope's messages are strings
  a caller can print; the structured findings now live in `details.findings`.
  Its `summary` was empty.

- **`verify verification` and `verify completion` failed while saying nothing.**
  Their findings sat in `details` but never reached `errors`, so a caller saw
  `passed: false` with no explanation. `verify completion` has four exit paths;
  an early one that skips later checks still has to say why it failed.

### Documentation

- **[docs/interface.md](docs/interface.md)** — the machine interface as a
  contract: the result envelope, exit-code semantics, what blocks a build, and a
  stability promise saying which fields a caller may rely on and which may
  change.

  Declining to scaffold CI is only defensible if the interface is described well
  enough to build against. This is the other half of that decision, and it
  serves the same two readers as `medharness gates` — a pipeline author and an
  agent.

  It states plainly what is *not* a contract: `details` varies per gate, and
  stderr is written for a person and must never be parsed.

  `tests/unit/test_interface_doc.py` checks the document against the
  implementation — envelope keys, exit codes, the blocking vocabulary, and that
  every opt-in gate is named. A document that drifts is worse than none, because
  it produces confident code resting on a promise nothing keeps.

### Internal

- **The envelope tests ran gates through `CliRunner`, which hid both crashes.**
  It captures an exception raised *after* the JSON line reaches stdout, so a
  command that prints its result and then dies looked identical to one that
  succeeded. They now run real subprocesses and assert no traceback.

- **They also only ever ran against a clean scaffold**, where soup short-circuits,
  plans skips everything, and branch has nothing to compare — so every defect
  above sat on a path the suite never reached. A deliberately broken DHF now
  exercises each gate's failure path.

- `tests/unit/test_gate_envelope.py` pins the contract, including a discovery
  test that enumerates the module rather than naming gates — a gate added
  without the envelope fails there rather than reaching a caller.

## [0.13.0] — 2026-08-23

Completeness gates. Every check before this release answered one shape of
question — *are these items consistent with each other?* None could answer
*is this DHF complete for the kind of software it describes, and did someone
approve it?* Five gates close that gap, keyed to the IEC 62304 safety class a
project declares.

**Adoption is opt-in.** A DHF with no declared `software_safety_class` sees
the new gates stay inactive, so nothing that passes today starts failing —
with one deliberate exception, called out under Behaviour changes.

This release also carries a large batch of correctness fixes found by four
review passes over the verification gates and the document pipeline. Several
of them concern the DHF misreporting itself, which for a tool whose output is
a compliance record is the defect class that matters most.

### New Features

- **Software safety classification (IEC 62304 §4.3).** The class a project
  declares decides which development activities the standard requires, and the
  DHF had no way to express it. `DHF/config/global.yaml` gains
  `software_safety_class` (A/B/C) and `classification_rationale`, and a new gate
  reports what the declared class demands:

  ```
  $ medharness --dhf DHF verify classification
  FAIL [classification] Class C requires SWDD items and the DHF has none (§5.4 detailed design).
  ```

  Until now every gate could prove that existing items were consistent with each
  other; none could ask whether the items a project is *required* to have exist.

  **Adoption is opt-in.** A DHF with no declared class warns and exits zero, so
  nothing that passes today starts failing.

- **The class-to-activity map is project-owned.** `config/safety_activities.yaml`
  ships with a documented default and is meant to be edited: assessors differ on
  how the §5 activity table reads, and a project's interpretation is part of its
  regulatory strategy rather than something the tool should decide. The file
  lives in the DHF, so the choice is recorded beside the evidence it governs.

- **Per-module classification (§4.3(b)).** MODULE items accept `safety_class`
  and `segregation_rationale`, for systems where a lower-class item is separated
  from higher-class ones. An override without a rationale is reported as a
  warning, not an error — the justification may legitimately live in the
  architecture.

- **Approval records are DHF items (IEC 62304 §5.1.1, 21 CFR 820.30(e)).** Who
  accepted a change, and against which state of the design, lived in a GitHub
  label and a `docs/reviews/*.md` file — outside the DHF, so absent from the
  traceability matrix, from evidence bundles, and from every gate. A new `APR`
  doc type makes the decision a first-class item.

  **The approved revision is deliberately not a field.** It is the commit that
  introduced the record. Writing it in would be circular — the SHA of the commit
  containing `APR-014` cannot appear inside `APR-014` — and would create a second
  source of truth a hand edit could make disagree with git:

  ```
  $ dhfkit --dhf DHF approval show APR-001
  APR-001 approved at 66136e7b (2026-08-23) by T
  ```

  `approver` is kept because git records who *wrote* the file, which in CI is a
  bot, and a bot cannot be accountable for a decision.

- **`approval act --cr --approver`** writes the decision into the DHF alongside
  the label and comment it already posts. Rejections are recorded too — a
  rejection is a decision that belongs in the account. A DHF write that fails is
  reported rather than unwinding a decision the PR has already made public.

- **`dhfkit approval import`** backfills records from the legacy review-file
  convention, mapping design reviews to the design stage and code reviews to
  develop. Safe to re-run.

- **`verify completion` checks the record, not a filename.** The file convention
  still works as a fallback so projects mid-flight are not stranded, but a DHF
  that has adopted approval items is judged on them — a stale review file can no
  longer approve a CR whose recorded verdict says otherwise.

- **Plan completeness (IEC 62304 §5.1).** The scaffold ships seven plans as
  templates and nothing verified any of them was ever filled in — a DHF of
  untouched placeholders passed every gate. `verify plans` checks the plans the
  declared safety class requires:

  ```
  PASS [plan] verification_plan.md
  FAIL [plan] development_plan.md: unchanged from the template (29 section(s))
  WARN [plan] integration_plan.md: 6 section(s) still match the shipped template
  SKIP [plan] maintenance_plan.md: not required for Class B
  ```

  **Detection compares against the template, not marker text.** Only
  `development_plan.md` carries a "starter content" banner; the other six read
  like finished plans, so a marker-based check would miss six of seven. Removing
  a banner is also not the same as writing a plan.

  Comparison is per section and starts at level-2 headings — a document's title
  block is its own front matter, so editing it cannot make an unwritten plan
  read as written.

  A plan whose every section still matches the template **fails**: §5.1 asks for
  a plan that is maintained, not one that was scaffolded. Individual unchanged
  sections **warn**, because a project may legitimately accept some shipped
  wording and the tool cannot tell that from neglect. No percentage threshold is
  involved.

  Inactive until a safety class is declared, like the rest of Phase 1's checks.

- **Verification levels (IEC 62304 §5.6, §5.7).** `verify tests` mapped JUnit
  results to requirements without regard for whether they came from unit,
  integration, or system testing — so a project running only unit tests showed
  every requirement `verified`, and the distinct integration and system testing
  records the standard asks for were invisible.

  Tests declare their level with a marker:

  ```python
  @pytest.mark.dhf_links("SRS-012")
  @pytest.mark.dhf_level("integration")
  def test_password_policy_enforced_end_to_end():
      ...
  ```

  It travels as the `medharness.level` JUnit property rather than being inferred
  from a directory, so a results file copied between CI jobs keeps saying what
  it is. A level the marker does not recognise raises rather than recording the
  wrong one silently.

  ```
  FAIL [test-level] SRS-012: verified at unit but missing integration, system
  ```

  **Unlabelled tests count as unit** — which is what they were already being
  counted as. Existing suites keep working, and the requirement only applies
  once a class demanding it is declared.

- **Known anomalies in the release record (IEC 62304 §9.7).** The REL item held
  `title · version · content · included_items · release_notes`, and nothing
  connected an unresolved defect to the release shipping with it. §9.7 does not
  forbid releasing with known anomalies — it requires that they be documented
  and assessed.

  `release-baseline` now collects DEF items still in `draft`, `open`, or
  `in_progress` into the REL item and the baseline artifact, each carrying the
  assessment that made it acceptable:

  ```yaml
  release_rationale: >
    Affects an export path unreachable in the released configuration —
    series over 900 slices are rejected at import. Assessed under RISK-001.
  ```

  The mechanism mirrors SOUP `accepted_vulns`: an assessment recorded against
  the specific finding, never a blanket suppression.

- **`dhfkit doc export --format html`** (now the default) renders a
  specification to a standalone HTML file with inlined CSS. No native libraries,
  so it works everywhere `medharness` installs — and the result can be committed,
  published, or handed to a reviewer without a viewer.

### Behaviour changes

- **An unresolved defect without a `release_rationale` blocks the baseline.**
  This is the one deliberate break in the gap-closure sequence. A release that
  ships with an unassessed anomaly is exactly what §9.7 exists to prevent, and
  the error names the defect and both ways out — assess it, or resolve it.

### Bug Fixes

- **`release-baseline` crashed on any scaffolded DHF.** It read `item["uid"]`
  while items expose `id`, and every scaffold ships a SOUP item — so the §9
  release baseline, a regulatory deliverable, raised `KeyError` on a default
  project.

  Its tests stayed green because their own helpers built `{"uid": …}` dicts,
  a shape neither `LocalDHFAdapter` nor the test stub produces. The fixture and
  the production code shared one wrong assumption and agreed with each other;
  only running against a real DHF disagreed. The `uid` key in the emitted
  artifact is unchanged, so existing consumers are unaffected.

- `GitRepository.get_file_history` truncated commit hashes to eight characters.
  An approval identifies the state it accepted by its commit, and a truncated
  hash is not an identifier an audit can rely on. Full hashes are now returned,
  with `short_sha` alongside for display.

- **Generated documents named the wrong project.** `ProjectConfig` did not
  declare `project_name`, and pydantic drops undeclared fields, so every
  specification rendered `| **Project** | DHF Project |` regardless of what
  `medharness init` had written into `global.yaml`.

- **Document versions still advanced once per day.** The previous fix compared
  renders with the `Version` and `Generated` metadata rows masked, but every
  spec template also prints the date in prose (`**Last Updated**: …`), so a
  regeneration on a later day still read as a content change. Comparison now
  re-renders using the existing document's own date, which is exact and does not
  depend on knowing where a template prints it. The earlier test could not catch
  this because all its generations ran within one second.

- **A running GitLab pipeline shadowed the finished one.** Dropping the
  `status=success` filter made failing runs fetchable, but also let a re-run
  still in flight — or a cancelled one — win the "newest pipeline" query and
  return zero artifacts. GitLab has no `completed` status to ask for, so a page
  is fetched and the newest terminal pipeline (`success` or `failed`) is taken,
  matching what GitHub's `status=completed` already did.

- **JUnit injection kept requirements verified by deleted tests.** The merge
  introduced in the previous release preserved *every* stored result, so
  removing a test left its requirement `verified` by a stale stored PASS. The
  merge now preserves only what a JUnit run cannot carry — manual review records
  — while ordinary automated results are superseded by the batch. This keeps the
  behaviour that merge was chosen for and drops the part that was never intended.

- `evidence bundle` wrote date-stamped HTML into `DHF/documents/exports/` with
  no `.gitignore` entry, so a merge-to-main CI run dirtied the tree and
  accumulated a fresh set daily.

- In the test specification template, `{{ status or 'NOT VERIFIED' | upper }}`
  binds as `status or ('NOT VERIFIED' | upper)`, so a set status rendered
  lowercase beside the badge that was just fixed to uppercase it.

- `gh api --slurp` requires gh 2.44. On an older CLI the paginated call failed
  outright, aborting CR intake where it previously succeeded with truncated
  input; it now falls back to a single page.

- **`medharness init` permanently corrupted the installed package.** The
  documented setup creates `.venv` inside the project, and
  `_replace_placeholders` walked the whole tree — so it rewrote
  `site-packages/dhfkit/templates` in place, substituting the first project's
  name into the shipped templates. Every later `init` from that virtualenv then
  scaffolded with the wrong project name, and `upgrade` compared against
  corrupted templates while reporting everything up to date. The walk now prunes
  environment directories, and an unreadable file is skipped rather than
  aborting the scaffold.

- **The scaffolded `.gitignore` excluded the result store.** The pattern
  `test-results/` matched `DHF/test-results/`, so `results.yaml` — which holds
  verification evidence, including the manual review records the previous
  release taught `evidence bundle` to preserve — was never committed. Now
  anchored as `/test-results/`, which still ignores transient local JUnit output
  at the project root.

- **The prefix fix in 0.12.x reached only half the callers.** `core.py` still
  derived prefixes with `split("-")[0]` in three places, so a doc type
  configuring a multi-segment prefix (code `VER`, prefix `VER-SW-`) never
  resolved and its items never received a `verification_status`. The previous
  changelog's "now consistent" claim was wrong.

- **Unknown coverage types are no longer fatal for the implicit defaults.**
  Making unknown types an error applied it to `DEFAULT_ACCEPTANCE_COVERAGE_PAIRS`
  as well, so a DHF that legitimately omits a V-model layer started failing the
  acceptance gate with no user change. Pairs the user supplies stay strict — a
  typo there is a real error; the implicit defaults now skip layers the project
  does not configure.

- **A rejected coverage pair printed as a coverage shortfall.** The explanatory
  `error` was returned in JSON but never written to stderr, so a typo surfaced
  as `FAIL [gate] NOPE→CRS: 0/0 covered` and sent people looking for missing
  items. Both the error and the new skip reason are now printed.

- **`cr status` and `assert_cr_active` disagreed about the same CR.** The former
  still parsed the raw status string, so a status-less CR was accepted by the
  workflow gate and simultaneously reported `valid: false`. It now delegates to
  `get_cr_phase`.

- The traceability report grouped coverage by a prefix guessed from the item ID.
  It now uses the resolved doc-type code, which is what the matrix columns use.

- **`change plan` reported "CR not found" for the CR the scaffold just wrote.**
  The starter `CR-001.yaml` carries no `status` field, and `get_cr_phase`
  returned `None` for a missing CR, an absent status, and an unrecognised status
  alike — so the documented first command of a new project failed on the item it
  was pointed at. An absent status now reads as `new`, the scaffolded CR states
  it explicitly, and `assert_cr_active` checks existence separately so its
  error names the real problem. `CRPhase` gains `rejected`, which the
  generate-dhf triage step writes and which was previously indistinguishable
  from a missing CR.

- **An item could report `verified` with no evidence at all.**
  `_refresh_verification_status` returned early on an empty result store,
  leaving a stale `verification_status: verified` in the YAML standing. Adding a
  single *unrelated* result then flipped the same item to `not_verified` — the
  status of one requirement depended on whether another had a test. The status
  is derived, so it is now always computed: no linked evidence means
  `not_verified`.

- **`evidence bundle --junit` wiped verification held in the result store.**
  `inject_junit_results` computed status purely from the supplied files, so a
  requirement verified by previously pulled CI results — or by a manual review
  record, which can never appear in a generated JUnit file — was silently
  demoted to `not_verified`. Injection now merges: items named in the JUnit take
  their status from it, items absent from it keep what the store established.

- **A typo in `--coverage-pair` greened the gate.** An unknown document type
  matched no items and reported `passed: True, total: 0`. Unknown codes are now
  reported as a failure naming the configured codes.

- **`_get_prefix` never resolved a prefix from config.** It passed a doc-type
  *code* to `get_item_type`, which matches on *prefix*, so the lookup always
  missed and fell through to `code + "-"`. That is correct only when the prefix
  happens to be the code plus a dash; a project configuring `TC-VER-` for code
  `TCVER` got `TCVER-` and matched nothing.

- **Multi-segment prefixes were dropped from the traceability report.** The
  verification column derived a prefix with `split("-")[0]`, reducing `TC-VER-`
  to `TC-`, while `dhfkit`'s own `Item.prefix` uses `rsplit("-", 1)`. Now
  consistent.

- **Issue comments were truncated at 100.** CR intake called `gh api` with
  `per_page=100` but no `--paginate`, so a long discussion silently built the CR
  from partial input. Now paginated, with the `--slurp` page wrapper flattened.

- **GitLab artifact fetching was broken for every auto-detected project.** The
  project path (`namespace/project`) was interpolated unencoded into
  `/api/v4/projects/{id}/...`, so the unescaped slash made GitLab read it as
  extra path segments and every request 404d. It is now URL-encoded; a numeric
  `GITLAB_PROJECT_ID` is still passed through as-is.

- **Failing GitLab pipelines could not be fetched.** The pipeline lookup
  filtered on `status=success`, so a run whose tests failed raised "no pipeline
  found" — the run whose results a DHF most needs to record. The filter is gone;
  the most recent pipeline for the commit is used regardless of outcome. GitHub
  was already correct here, filtering on `status=completed`.

- **Denied artifact downloads were reported as "no evidence".** A bare
  `except Exception: continue` swallowed 403s and transport errors alongside the
  404s that legitimately mean "this job uploaded nothing", so an auth failure
  silently recorded every requirement as unverified. Only 404 is skipped now;
  anything else propagates.

- **Artifact and job listings were truncated silently.** Neither fetcher set
  `per_page`, so GitHub returned at most 30 artifacts and GitLab 20 jobs. A
  matrix build exceeding those limits lost evidence with no indication. Both now
  request 100.

- **Specifications contained items belonging to other document types.** The item
  filter matched on the bare doc-type code, and `"SYSARCH-001".startswith("SYS")`
  is true — so every architecture item was emitted into the system requirements
  specification. It now matches on the configured prefix (`SYS-`). This affected
  the default scaffold, whose starter DHF has both `SYS-001` and `SYSARCH-001`.

- **Document versions tracked how often the generator ran, not content.** Every
  regeneration bumped the minor version and rewrote the file, so a CI job that
  regenerates docs inflated the version of a controlled document with nothing
  changed (1.0 → 1.3 after three no-op runs). The version now advances only when
  the rendered content actually differs, and an unchanged document is not
  rewritten at all.

- **`evidence bundle` could not run on a base install.** Both the specification
  and plan paths hard-required WeasyPrint, which lives in the optional `docs`
  extra, so `pip install medharness` followed by `evidence bundle` raised an
  unhandled `ModuleNotFoundError`. Bundles now render HTML by default;
  `--doc-format pdf` opts back into the PDF path.

- **PDF exports were written to a hardcoded `/tmp` path**, so concurrent runs on
  one CI runner overwrote each other's evidence, and the path was unusable on
  Windows. Output now defaults to `DHF/documents/exports` and accepts
  `--out-dir`.

- **A missing PDF renderer produced a traceback** rather than a message saying
  what to install. It now reports the extra and the native-library requirement,
  and points at HTML export.

- The SRS specification was titled "Software Requirement Specification
  Specification" — `doc_type_name` already carried the suffix the template
  appends. Items without a `status` rendered as an empty `<span class="status-">`.

### Documentation

- `docs/adopting.md` gains a **Software safety classification** section covering
  the class, the project-owned activity map, §4.3(b) per-module overrides, and
  the opt-in behaviour — Phase 1 shipped the feature without it.

### Internal

- `dhfkit/tests/test_document_generation.py` imported `medharness.scaffold`,
  breaking the `dhfkit` → `medharness` boundary and the ability to run dhfkit's
  suite standalone. It now builds its fixture from the bundled templates
  directly. A check over the whole package confirms no such import remains.

- Removed `medharness/services/release_baseline.py`, a dead duplicate of
  `dhfkit/release_baseline.py` orphaned by #189 when DHF data operations moved
  to `dhfkit`. Nothing imported it — the two copies differed only in one import
  line — but it shipped in the wheel, showed as 0% coverage (diluting the signal
  used to find genuinely untested code), and was a trap: editing it would have
  had no effect and raised no error.

- `dhfkit/tests/test_artifact_fetcher.py` — the module had no test file at all
  (250 statements, reachable only through `test pull` against a live CI
  provider). A fake `urlopen` records requested URLs, so the tests assert on the
  requests themselves rather than only on parsed output. Coverage 20% → 63%.

- `dhfkit/tests/test_document_generation.py` covers all of the above.

- The `evidence bundle` contract test returned early whenever WeasyPrint was
  absent, so on CI it asserted nothing at all — which is why none of this was
  caught. It now runs the bundle and checks the rendered artifacts.

## [0.12.1] — 2026-08-19

### Bug Fixes

- **`medharness init` no longer claims to create a CI workflow it cannot.** The
  CI workflow is deliberately not part of the release payload — a policy dating
  to May 2026 and enforced by `scripts/audit_oss_delivery.sh`. The rest of the
  project had never been reconciled with it:

  - `_scaffold_dhf` copied `github/workflows` into `.github/workflows`, which
    silently did nothing on an installed package because the source is absent.
  - The README showed `.github/workflows/dhf.yml` as part of `init` output.
  - `medharness upgrade` listed that path in its template map and claimed to
    manage it, while skipping any template missing from the installation without
    comment — then reporting "All 25 scaffold file(s) are up to date".
  - `docs/adopting.md` told adopters to use "the scaffolded workflow from
    `init`", which never existed for anyone installing from PyPI.

  Nothing caught the split: the scaffold CI job installs with `pip install -e .`,
  where the repository tree stands in for the package and every template is
  present.

  `init` now scaffolds only what it can deliver, and the CI recipe has a real
  home in [Setting up CI](docs/ci.md#setting-up-ci).

- **`medharness upgrade` reports templates it cannot supply.** A template absent
  from the installation is a packaging fault rather than a project state, so it
  now appears under an `unavailable` key and in the summary rather than being
  passed over silently.

### Documentation

- **New "Setting up CI" section** in `docs/adopting.md` with the complete
  `.github/workflows/dhf.yml` and a table of what each job does. This is now the
  delivery path for the pipeline, including the `--fail-on-uncovered` change
  from v0.12.0.
- README no longer shows `.github/workflows/` in the `init` output tree.

### Internal

- `tests/unit/test_packaging_templates.py` inspects the built wheel: workflow
  templates stay out, every template the upgrade map claims survives packaging,
  and `docs/adopting.md` embeds the workflow recipe verbatim so the two cannot
  drift. It builds with `python -m build` from a clean copy of the tree, because
  neither shortcut reproduces what gets published — `uv build` resolves a
  different setuptools and applies `exclude-package-data` globs differently, and
  a stale `*.egg-info/SOURCES.txt` in the working tree masks exclusion changes
  entirely.
- The unit-test CI job installs `.[dev]`, which now carries `build`; without it
  the packaging suite skips and the faults it guards reach PyPI unnoticed.
- The scaffold CI check asserts `.github/workflows` is *not* created.

## [0.12.0] — 2026-08-19

Two correctness fixes in the verification gates, and the SOUP gate becomes
usable in regulated pipelines. **Read "Behaviour changes" below before
upgrading** — `verify dhf` can now fail on a DHF that previously passed.

### Bug Fixes

- **Dangling traceability links are now detected.** A link whose target ID does
  not exist was never reported as such. It surfaced only as a downstream
  coverage gap — with remediation advice ("add a link") that did not apply,
  because the link was already there and simply resolved to nothing. Where
  coverage happened to be satisfied elsewhere, the broken reference was
  completely silent. `verify dhf` and `dhfkit validate traceability` now name
  the source item, field, and missing target:

  ```
  FAIL [dangling] RCM-001.mitigates → RISK-404: target does not exist
      Fix: correct the ID in RCM-001.yaml, or create RISK-404.
           The link exists but resolves to nothing.
  ```

- **Advisory coverage gaps no longer print `FAIL` on a passing build.** Coverage
  gaps have always been advisory unless `--fail-on-uncovered` is set, but both
  CLIs labelled them `FAIL` — so a green check sat on a CI log full of failures,
  telling readers the gate had blocked when it had not. They now print `WARN`
  (`⚠` in `dhfkit`) with a note on how to enforce them.

- **Scaffolded CI now enforces the coverage gate it reports.** The `dhf.yml`
  template ran `verify dhf --dhf DHF` without `--fail-on-uncovered`, so every
  project created by `medharness init` had a coverage gate that could not fail.

- `medharness verify dhf --fail-on-uncovered` had no help text at all.

- `medharness init` was documented as "Interactive onboarding" while taking no
  prompts.

### New Features

- **`verify soup --offline-mode warn`** — an unreachable `api.osv.dev` failed the
  gate outright, which is a hard block for the air-gapped and proxy-restricted
  pipelines common in this industry. `warn` tolerates the outage while still
  recording it in the JSON output and printing a `WARN` line, so the gap stays
  visible in evidence rather than becoming invisible. Default remains `fail`.

- **Documented vulnerability acceptance on SOUP items.** IEC 62304 §8.1.2
  requires SOUP anomalies to be *evaluated*, not necessarily fixed. The gate
  previously blocked on every finding with no suppression path, so a project
  carrying an assessed-and-accepted CVE had to either fix it or disable the gate.
  Record the assessment on the item instead:

  ```yaml
  accepted_vulns:
    - id: GHSA-xxxx-yyyy-zzzz
      rationale: "Affected API is not reachable from our code paths."
  ```

  Both keys are required — an entry without a rationale, or a bare ID string,
  is reported as a warning and keeps blocking. Acceptance is per-vulnerability-ID
  by design, so a newly published CVE against the same package still fails.

- **Vulnerability findings now carry a summary and a link.** osv.dev's
  `querybatch` returns only `{id, modified}`, so every finding was reported as a
  bare ID with an empty description. Details are now fetched per finding
  (budgeted), and an `osv.dev` URL is always emitted so the finding stays
  actionable if the lookup fails.

- **[`docs/ai-security.md`](docs/ai-security.md)** — what the AI stages can do,
  where they should run, the audit trail they leave, and how to run MedHarness
  with no AI at all. The AI stages execute an agentic loop with an unrestricted
  shell tool; that boundary was previously undocumented, which is not a
  defensible position for a tool aimed at regulated teams.

### Documentation

- README gains a Mermaid diagram of the CR lifecycle and real `verify dhf`
  output showing what the gates actually catch.
- The `claude` CLI is an external dependency `pip` cannot install; the install
  section now says so and points at `medharness doctor`.
- [ContourLab](https://github.com/itercharles/ContourLab) documented as the
  real-world reference implementation.
- `docs/adopting.md` gains a blocking-vs-advisory table for `verify dhf`.
- `SECURITY.md` supported-versions table was still pinned at `0.1.x`.

### Security

- Upgraded `gitpython` 3.1.50→3.1.59, `cryptography` 48.0.1→50.0.0,
  `pillow` 12.2.0→12.3.0, `pyasn1` 0.6.3→0.6.4, closing 36 Dependabot alerts.

### Behaviour changes

- **Dangling links now block.** A DHF carrying one was already broken — it just
  was not being reported. Run `medharness --dhf DHF verify dhf` before upgrading
  CI to see whether you have any.
- **Newly scaffolded projects enforce coverage.** Existing projects are
  unaffected: their `dhf.yml` lives in their own repository. `medharness upgrade`
  surfaces the new template. If you are backfilling an existing DHF, drop
  `--fail-on-uncovered` until the backlog is clear.
- `verify soup` output gained `accepted`, `acceptance_problems`, and a `url`
  field on each vulnerability. Existing keys are unchanged.

## [0.11.0] — 2026-08-18

### New Features

- **Multi-ecosystem SOUP sync** — `dhfkit soup-sync` now supports 9 manifest
  formats: `requirements.txt`, `uv.lock`, `poetry.lock`, `pyproject.toml`,
  `package.json`, `package-lock.json` (v1/v2/v3), `go.mod`, `Cargo.lock`, and
  `pom.xml`. Auto-discovers known manifest files in the project root when no
  `--manifest` flag is given.

- **`soup-sources.yaml` extension config** — persistent per-project source list
  at `DHF/config/soup-sources.yaml` with three entry types:
  - `manifest` — path to any supported lockfile/manifest
  - `command` — arbitrary shell command emitting NDJSON `{name,version,ecosystem}`
    per line; enables integration with tools like `syft`, `trivy`, or custom
    scanners
  - `manual` — static entries for hardware, operating systems, and commercial
    software that have no package manager

  Source priority: explicit `--manifest` flags → `--from-command` → `soup-sources.yaml`
  → auto-discovery. New projects get a commented-out template via `medharness init`.

- **Design review gate in `verify completion`** — closure gate now requires
  `docs/reviews/<CR>-Design-Review.md` to exist and contain
  `**Verdict:** Approved`. Missing or non-approved review files emit
  `FAIL [cr-complete]` and block closure.

- **`verify soup` SOUP vulnerability scanning** — new CI gate queries the
  [OSV vulnerability database](https://osv.dev) for all SOUP items that carry
  an `ecosystem` field. Exits non-zero if any known CVEs are found. Items
  without `ecosystem` are skipped with a note. Add `ecosystem: PyPI` (or `npm`,
  `Go`, `Maven`, `crates.io`, etc.) to a SOUP item to enable scanning.

- **`medharness upgrade` scaffold migration** — new command diffs 24 scaffold
  infrastructure files (CI workflow, AI prompts, spec templates, doc-type
  configs) against the installed version and optionally applies updates.
  Never modifies DHF items, `global.yaml`, `context.md`, or `CLAUDE.md`.

### Bug Fixes

- Fixed `parse_pom_xml` namespace traversal bug where child-element lookups
  used the wrong side of a namespace ternary, causing non-namespaced `pom.xml`
  files to parse as empty.

## [0.10.0] — 2026-05-28

### New Features

- **`ci verify completion` CR field checks** — closure gate now requires
  `implementation_notes`, `affected_risk_items`, and
  `triage_result.verdict == "approved"` on the CR item before passing.
  Missing or null values emit `FAIL [cr-complete]` and block the gate.

- **`approval act` command** — executes `/approve` (adds stage label +
  confirmation comment) and `/reject` (posts reason + closes PR) from a PR
  comment body.

- **`dhf context for-stage design`** — now returns the full DHF item list so
  the LLM can decide create-vs-update at the start of generate-dhf. Previously
  returned `affected_items`, which is empty at that point.

- **`dhf context for-stage develop`** — now includes `implementation_notes`,
  `proposed_new_items`, `triage_result`, and richer affected-item fields
  (`description`, `content`, `verification_criteria`).

- **Triage structured record** — generate-dhf writes `triage_result` (verdict,
  complexity, affected_subsystems, notes) onto the CR item on approval.

- **Vague `verification_criteria` detection** — warns when criteria on changed
  CRS/SYS/SRS items contain non-measurable phrases ("works correctly", "behaves
  as expected", etc.). Does not trigger a fix pass; surfaced as a warning only.

- **Release baseline in scaffold workflow** — the sample `dhf.yml` gains a
  `release-baseline` job triggered on `v*` tags. Runs
  `dhfkit release-baseline --write`, commits the REL item back to `main`, and
  uploads `release-baseline.json` + `software-bom.json` as artifacts.

- **`ci test-points` coverage scenarios** — 6 additional test cases covering
  multi-test coverage, per-requirement isolation, and SYS/CRS item types.

### Improvements

- Code review conventions now driven by the project's `CLAUDE.md` instead of
  hardcoded TypeScript/Tailwind defaults.

## [0.9.0] — 2026-05-21

### New Features

- **`testing` field on CRS, SYS, SRS items** — requirements now carry numbered
  test points (`T1:`, `T2:`, …) written at design time. Rendered in spec
  documents under a "Testing" section.

- **`@testing:Tn` test annotation** — Python tests declare covered points via
  `@pytest.mark.dhf_testing("T1", "T2")`; JS tests embed `@testing:T1` in the
  test name. Both write `medharness.testing` to JUnit XML output via the
  `dhf_testing` pytest marker.

- **`ci test-points` gate** — checks that every numbered test point declared on
  a requirement has at least one covering passing test. Exits non-zero on gaps.
  Consistent with `ci test-coverage`: reads both JUnit `medharness.links`
  properties and inline `@links:REQ-ID` tags from test names.

- **TDD workflow documented** — README and `docs/adopting.md` updated with
  end-to-end examples of writing test points at design time and gating coverage
  in CI.

## [0.8.0] — 2026-05-19

### Breaking Changes

- **`dhfkit` now owns all DHF data-layer CLI commands** — `medharness dhf item`,
  `medharness dhf validate`, `medharness dhf doc`, `medharness dhf test`,
  `medharness dhf config`, and `medharness dhf report` have moved to `dhfkit`.
  Use `dhfkit --dhf DHF <command>` for all data operations. `medharness dhf`
  now exposes only AI-harness context commands (`context implementation`,
  `context for-stage`, `context overview`).

- **`dhfkit soup-sync` and `dhfkit release-baseline`** — these commands moved
  from `medharness ci soup-sync` / `medharness ci release-baseline` to top-level
  `dhfkit` commands. Update workflow files and scripts accordingly.

- **`ci evidence import` and `ci artifacts generate` removed** — these commands
  had no active callers and have been deleted entirely.

- **`--spec` flag removed from `ci validate-branch`** — `proposed_new_items` is
  now written directly to the CR item (via `dhf item update` in `generate-dhf`
  Step 4) rather than to a spec Markdown file. The spec-file path argument is no
  longer accepted.

### New Features

- **Risk context in `generate-dhf` prompt** — `_build_risk_context_block()`
  injects the full RISK/RCM landscape into the design prompt so the LLM can
  correctly assign `implements: [RCM-xxx]` on new SYS requirements and avoid
  creating duplicate risks.

- **Spec-to-artifact reconciliation in `develop-cr`** — `_validate_spec_reconciliation()`
  compares `proposed_new_items` type counts from the approved CR spec against
  what was actually created. Shortfalls surface as structured errors in the
  fix-pass loop.

- **`proposed_new_items` written to CR item** — `generate-dhf` Step 4 now
  writes the bill of materials directly onto the CR item. `ci cr-complete`
  closure gate enforcement is now live (previously always vacuously passed
  because the spec file was never written).

- **CI workflow template in scaffold** — `medharness init` now includes
  `dhf.yml` in `.github/workflows/`, giving new projects a working CI pipeline
  (dhf-validate on PR, evidence bundle on merge) out of the box.

- **`docs/adopting.md`** — new guide covering four adoption paths: starting
  fresh, migrating an existing DHF, using dhfkit standalone, and incremental
  adoption into an existing regulated product.

## [0.7.0] — 2026-05-17

### New Features

- **Risk chain in `dhf report`** — `check_traceability()` now includes a
  `risk_chain` key mapping each RISK item to its linked RCMs and the
  requirements those RCMs implement. Rendered as a "Risk Chain" section in the
  human-readable traceability report.

- **Risk impact in `ci validate-branch`** — `validate_atomic_branch()` traverses
  changed DHF item IDs through RCM `implements` → `mitigates` links to surface
  RISK items potentially affected by the branch. Emits a WARN to stderr when
  risks are found; `risk_impact` key added to the JSON payload.

- **pytest plugin (`dhfkit.pytest_plugin`)** — `@pytest.mark.dhf_links(*ids)`
  and `@pytest.mark.dhf_id(id)` markers write `medharness.links` and
  `medharness.id` JUnit XML properties, wiring test results to DHF requirement
  IDs. Auto-registered via `pytest11` entry point. When only `dhf_links` is
  present, a `medharness.id` is auto-derived from the first link so evidence
  ingestion works without requiring an explicit `dhf_id`.

- **`dhfkit init` command** — bootstraps a new DHF directory from the bundled
  starter template. Writes `global.yaml` (with `project_name`, `required_traceability`,
  `document_specifications`), copies core doc-type configs, seeds `documents/specs/`
  with Jinja2 templates, and creates item directories for SYS, SRS, RISK, RCM.
  Outputs a JSON summary line to stdout; exits non-zero if the target directory
  is not empty.

- **`ci soup-sync` command** — parses `requirements.txt` (pinned `==` entries)
  and `package.json` (`dependencies`, `devDependencies`, `peerDependencies`) and
  diffs them against DHF SOUP items. Reports new packages, version-drifted items,
  and orphaned SOUP records. `--write` applies creates/updates via `dhfkit.api`.
  Duplicate package names across manifests are deduplicated (first occurrence wins)
  to prevent multiple SOUP records for the same dependency.

- **`ci release-baseline` command** — IEC 62304 §9 release record automation.
  Verifies all included CRs are in `completed` state (cancelled/rejected fail the
  gate), auto-collects completed unreleased CRs when `--cr` is omitted, builds a
  software BOM from DHF SOUP items and package manifests, and writes
  `release-baseline.json` and `software-bom.json` to `--out-dir`. `--write`
  creates a REL item in the DHF. Manifest parse failures propagate as errors so
  an incomplete BOM never silently looks successful.

## [0.6.4] — 2026-05-16

### Bug Fixes

- **`ci advance-stage` exits 1 when `add_label` fails** — previously the
  command printed `WARN` and exited 0 when `gh api` calls failed (invalid
  token, missing label, wrong repo context), silently leaving the PR on the
  wrong stage. Now exits 1 with a `FAIL` message when adding the to-stage
  label fails. `remove_label` remains non-fatal (idempotent).

## [0.6.3] — 2026-05-16

### New Features

- **`ci advance-stage` command** — replaces multi-step `gh api` label management
  bash in CR lifecycle workflows. Takes `--pr N --from-stage STAGE --to-stage STAGE`
  (optionally `--issue N` to mirror the advance on a linked issue) and
  `--label-prefix PREFIX` (default `cr:stage/`). Idempotent: a missing from-stage
  label is silently ignored.

- **Auto-post PR comments on warnings and errors** — `generate-dhf` and
  `develop-cr` now automatically post a PR comment when warnings are present or
  when the outcome is `completed_with_errors`, eliminating the "Surface warnings"
  and "Gate on X validation" workflow steps that previously duplicated this logic.
  Auto-posting only occurs when `--pr N` is supplied. The posted comment URLs
  are returned in the `pr_comments` field of the JSON response.

- **`ci generate-dhf` and `ci develop-cr` exit non-zero on `completed_with_errors`**
  — previously these commands exited 0 even when deterministic validation found
  residual errors, requiring the caller to parse JSON and check the `outcome`
  field. They now exit 1 for both `tool_error` and `completed_with_errors`,
  allowing workflows to gate on exit code alone.

- **`medharness/services/github_pr.py`** — new internal service providing
  `post_pr_comment`, `add_label`, and `remove_label` helpers used by the above
  features and available for custom tooling.

---

## [0.6.2] — 2026-05-16

### Bug Fixes

- **`get_session` returning `"null"` on first revision run** — the `jq` query
  used `[] | last` which emits the literal string `null` when no session marker
  comment exists yet. Added `// empty` to the jq pipeline and a defensive
  `!= "null"` filter on the return value so the first `--pr` rerun on a PR
  with no stored marker correctly starts a fresh Claude session instead of
  passing `--resume null`.

- **`_run_claude` discarding empty `result` field** — `data.get("result") or
  result.stdout` fell back to the raw JSON envelope when Claude returned an
  empty-string result. Changed to an explicit `None`-check so an intentional
  empty output is preserved.

### Changes

- **Session ID threading** — `generate_dhf` and `generate_code` now capture
  the `session_id` from Claude's `--output-format json` envelope and thread it
  through the full step chain: initial generation → fix pass → (for
  `generate_code`) review step all share one continuous Claude session.
  On revision runs the prior session stored in the PR comment via
  `github_session.get_session` / `put_session` is automatically resumed.
  Session IDs are recorded in `diagnostics.session_id` and
  `diagnostics.resumed_session_id` for observability.

---

## [0.6.1] — 2026-05-15

### Changes

- Test cleanup: extracted `_init_dhf_repo()` helper to eliminate duplicated
  git setup across E2E test fixtures; added `check=True` to subprocess calls
  inside the fix-pass stub so silent failures raise immediately.

---

## [0.6.0] — 2026-05-15

### Breaking Changes

- **`workflow_intake_github_issue` and `workflow_intake_github_issue_ci` drop the spec compatibility stubs**
  - 0.5.0 removed spec generation but kept `spec_generated`, `spec_status`,
    `spec_validation`, `spec_path`, `spec_json_path`, and `spec_error` in
    both return dicts as `false`/`null` stubs "for API compatibility."
    Those stubs are now removed. Callers that read these keys from the Python
    API or parse them from CLI JSON output must drop those references.

### Changes

- Removed unused `_get_document_with_legacy_fallback` helper from `_helpers.py`
  (legacy `docs/cr-specs/` fallback path, no callers).
- `ci generate-dhf` and `ci develop-cr` now emit per-error `field`/`issue`/`Fix:`
  detail lines to stderr when validation errors remain after generation, matching
  the existing pattern in `ci validate-code` and `ci validate-branch`.
- `cr_review_code.md` prompt updated: references CR item via
  `medharness --dhf DHF dhf item get {{cr_id}}` instead of the removed
  `docs/cr-specs/` file path; review output written to `docs/reviews/`.
- DHF scaffold now creates `docs/reviews/` so the code-review output path
  exists in newly initialised repos.
- Added golden E2E integration tests (`test_generate_dhf_e2e.py`) covering
  `generate_dhf` and `generate_code` orchestration with a stubbed Claude CLI,
  including the full validate→fix→validate cycle.

---

## [0.5.0] — 2026-05-14

### Changes

- **Remove cr-spec phase; collapse design+dev into single generate-dhf → develop-cr flow**
  - `ci analyze-cr` and `ci design-cr` commands removed. The new two-phase flow is
    `generate-dhf` (design + DHF items + implementation plan) followed by `develop-cr` (code).
  - `generate-dhf` now includes triage (duplicate / out-of-scope / too-large /
    architecture-conflict), V-model DHF cascade, and writes a structured
    implementation plan into `implementation_notes` on the CR item.
  - `generate-dhf` reads relevant source modules before writing SWDD items so
    the reviewed design reflects the actual codebase. SWDD is only created when
    a genuine design decision exists (threshold rule baked into prompt).
  - `develop-cr` reads `implementation_notes` as its primary implementation spec;
    runs `medharness ci test-coverage` after tests to verify requirement coverage;
    reconciles `implementation_notes` and SWDD items if implementation deviated.
  - CR lifecycle simplified: `new → design → develop → completed` or `new/design → rejected`.
    State transitions are recorded for traceability but not enforced as CI gates.
  - `validate-spec` and `validate-design` commands removed; `validate-code` and
    `validate-branch` retained.
  - `validate-branch` now enforces DHF item changes unconditionally (previously
    only when a spec file was present).
  - `--generate-spec` flag removed from `cr workflow intake-github-issue` and
    `intake-github-issue-ci`. Intake payloads still include `spec_generated`,
    `spec_status`, `spec_validation`, `spec_path`, `spec_json_path`, `spec_error`
    as `false`/`null` for API compatibility.
  - `implementation_notes` is now LLM-authored; the harness no longer writes a
    "Design Impact Snapshot" block to it.
  - `check_status` gate accepts `new`, `design`, and `develop` as valid states.
  - `ItemType` enum V-model defaults: traceability summary now includes an
    opt-out hint when V-model defaults are applied
    (`required_traceability: []` in `global.yaml` to disable).
  - `_item_type_dict` now returns `dt.name` (human-readable) for the `name`
    field instead of `dt.code`.

## [0.4.0] — 2026-05-13

### Changes

- **Breaking CR generation response contract redesign**
  - `ci analyze-cr`, `ci design-cr`, and `ci develop-cr` no longer emit the
    legacy `status` / `validation` / `corrections` / top-level artifact fields.
    They now return a client-facing contract built around `outcome`,
    `summary`, `timing`, `inputs`, `progress`, `steps`, `artifacts`,
    `diagnostics`, `warnings`, and `errors`.
  - `tool_error` is now a first-class outcome for hard generation failures,
    and the CI CLI exits non-zero for those runs instead of printing a false
    success summary.
  - Workflow intake adapters preserve legacy `spec_status` /
    `spec_validation` semantics so existing intake automation can continue to
    branch on those fields while the generation JSON itself moves to the new
    contract.
  - Migration: any client parsing `ci analyze-cr` / `design-cr` /
    `develop-cr` JSON must switch to the new top-level fields and read
    generated paths, change buckets, and analysis data from `artifacts`.

- **CI contract hardening for CR validation**
  - `validate-branch` now normalizes relative `--spec` paths against the repo
    root instead of assuming an already-absolute path.
  - `validate-code` now enforces `@links:` only for `test_plan.needs_new_tc`
    entries that are actual DHF item IDs, and only when the annotation appears
    on an added comment line. Free-form prose entries remain valid analysis
    output but are no longer forced through brittle exact-text annotation
    matching.
  - `validate-spec` now rejects `doc-only` specs that still list DHF impact and
    rejects `test-only` specs that propose new DHF items.
  - The CR analysis prompt now tells the model to keep `standard` when product
    code changes are needed but no DHF item updates are required, and to prefer
    real item IDs in `needs_new_tc` whenever possible.
  - Contract and unit tests now lock the help-surface for `--dhf`, the
    comment-only annotation rule, and the relative-spec-path behavior.
- **Design-phase CR impact recording**
  - `generate_design` now writes successful DHF impact back onto the CR item
    automatically: `affected_items` is updated from the validated design delta,
    and `implementation_notes` gains a managed "Design Impact Snapshot" section
    that records spec-declared new items plus actual created/updated/deleted
    DHF item IDs.
  - Generated Change Request specification documents now render
    `implementation_notes`, so the recorded design impact is visible in CR
    output without re-parsing CI logs.
- **Combined issue intake + initial spec drafting**
  - `cr workflow intake-github-issue` and `intake-github-issue-ci` now
    generate the initial spec draft by default whenever they create a new CR
    with `--write`.
  - This adds one Claude/spec-generation pass to default intake behavior.
    Use `--no-generate-spec` to opt out when a client repo wants the older,
    cheaper CR-only intake path.
  - Intake JSON now includes `spec_generated`, `spec_status`,
    `spec_validation`, `spec_path`, `spec_json_path`, and `spec_error`, so
    client repos can treat spec review as the first real approval gate without
    re-running `ci analyze-cr`.

## [0.3.7] — 2026-05-12

### Changes

- **CR triage routing** — `ci analyze-cr` now classifies CRs before writing a
  full spec, replacing the blunt `direction_fit` field with three dedicated
  front-matter fields:

  - `disposition` — required on every spec. Values: `approve`,
    `decline:out-of-scope`, `decline:duplicate`, `decline:architecture-conflict`,
    `decline:too-large`, `hold:scope-expansion`.
  - `pipeline_route` — required when `disposition: approve`. Values:
    `standard` (analyze → design → develop), `dhf-only` (no code),
    `doc-only` (no design/develop), `test-only` (no new DHF items).
  - `decline_rationale` — required string when disposition is not `approve`.
    Provides an auditable reason for the decline or hold (IEC 62304 evidence).

  For declined/held CRs only `cr_id`, `disposition`, and `decline_rationale`
  are populated; all other spec fields are skipped and not validated.

  `direction_fit` is removed. Existing specs with `direction_fit` are migrated
  transparently by `validate_spec` (legacy values map to the nearest
  `disposition`), so no manual spec updates are required. Specs that contain
  neither field fail validation and trigger the self-correction loop.

- **Enriched `proposed_new_items`** — each entry in the `proposed_new_items`
  front-matter list now supports optional `parent` and `verification_method`
  fields:

  - `parent` — ID of the existing DHF item this new item traces to (e.g.
    `SYS-012`). Validated by `validate_spec` against live DHF item IDs.
  - `verification_method` — `Inspection` or `Demonstration`; only valid for
    item types that carry a verification method in the dhfkit schema (`SYS`,
    `SOUP`). `validate_spec` rejects the field for other types.

  The `ci design-cr` prompt now receives this richer structured data so Claude
  can wire parent links and verification methods at item-creation time.

- **`validate-branch` code-change check is now opt-in** — `--code-path` must
  be passed explicitly to require that implementation files were modified. When
  omitted, the command checks only that the spec file and DHF item changes are
  present. This removes a WebTPS-specific default (`apps/`, `packages/`) that
  was incorrect for all other project layouts.

  Migration: update CI invocations that relied on the implicit default to pass
  `--code-path <dir>` explicitly, or drop the check for doc/DHF-only CRs.

---

## [0.3.6] — 2026-05-11

### Changes

- `ci analyze-cr` now emits a companion `CR-NNN-Spec.json` alongside the
  Markdown spec. The JSON contains every machine-readable front-matter field
  and is read by downstream validators in preference to re-parsing Markdown.
  The `ci analyze-cr` stdout payload gains `spec_json_path` (absolute path
  to the JSON file, or `null` if Claude wrote no spec file).

- Two new required front-matter fields are added to CR specs:
  - `proposed_new_items` — list of `{type, title}` dicts describing DHF items
    the design stage should create. `[]` is valid when no new items are needed.
  - `design_impact_summary` — a non-empty string (1–2 sentences) summarising
    the overall design impact. Required so the summary is machine-readable
    rather than buried in Markdown prose.

  Existing specs that lack these fields will fail `validate_spec` and trigger
  the self-correction loop, prompting Claude to add them.

- `ci design-cr` injects the full `CR-NNN-Spec.json` content as a structured
  block at the top of the design prompt (non-revision mode only). Claude no
  longer needs to re-parse the Markdown spec to identify affected or proposed
  items — the structured data is explicit in the prompt.

- `validate_spec`, `write_spec_json`, and `read_spec_json` are now public
  symbols in `medharness.services.spec_validation`.
- `ci analyze-cr` now also emits a structured `analysis` object in stdout,
  with `direction_fit`, `affected_items`, `proposed_new_items`,
  `design_impact_summary`, and `test_plan`, so clients do not need to
  re-parse the spec file for the most common CR-analysis fields.

- Bundled GitHub workflow templates were removed from the shipped scaffold.
  MedHarness now treats the CLI and Python services as the stable product
  surface, while repository automation is left to client repos.

- `medharness init` no longer generates `.github/workflows/*`. It still
  scaffolds DHF content and `.github/prompts/` for repo-local automation.

  Migration:
  - existing repos that previously copied bundled workflow templates should
    delete or replace those stale `.github/workflows/*` files explicitly
  - new or existing repos should move automation logic to thin repo-local
    wrappers around the CLI (`ci github-event`, `ci validate-design`,
    `ci validate-code`, `ci validate-branch`, `ci cr-status`)

- `ci github-event` now supports configurable event-to-stage and
  event-to-action mapping via CLI flags so client repos can layer their own
  automation without hardcoded MedHarness workflow assumptions.

- New `ci cr-status` command reports machine-readable CR stage and approval
  status in one JSON payload, so client automation can query whether a PR is
  approved for its current stage without re-implementing MedHarness label and
  branch conventions.

- New `ci validate-design` and `ci validate-code` commands expose the existing
  deterministic design and implementation checks as standalone CLI preflight
  steps, so client automation can catch schema, traceability, affected-item,
  and test-annotation issues before opening a PR.

- New `ci validate-branch` command checks that a single branch carries the
  expected coupled CR change set: the approved spec, product code changes, and
  DHF item YAML changes when the spec says DHF impact is expected.

---

## [0.3.5] — 2026-05-10

### Changes

- `ci design-cr` and `ci develop-cr` now run **deterministic structural
  checks before** the LLM review pass, matching the pattern already used
  by `ci analyze-cr`:
  - **design**: schema validation, required-traceability rules, orphans,
    coverage gaps, and presence of every spec `affected_items` ID — all
    via `dhfkit.api`. On failure, a fix-only LLM prompt with structured
    error lines runs once before the soft review.
  - **develop**: presence of `@links:<ID>` annotations in the diff for
    every item in the spec's `test_plan.needs_new_tc`. On failure, a
    fix-only LLM prompt asks for the missing colocated tests.
- The soft-review prompts (`cr_review_design.md`, `cr_review_code.md`)
  are trimmed to judgment questions only — schema, traceability, and
  test-annotation presence are no longer re-asked of the model. The
  prompts are augmented at runtime with a "Deterministic Checks" section
  that tells the reviewer not to re-derive what the harness already
  proved.
- `generate_design` and `generate_code` now return `corrections` and
  `validation` fields (matching `generate_spec`); `validation` is one of
  `"passed"` or `"residual_errors"` (replacing the prior placeholder
  `"not_checked"` value — consumers that string-matched the old value
  will see the new domain).
- `ci design-cr` and `ci develop-cr` stderr summaries now include the
  correction count and validation outcome, matching `ci analyze-cr`.
- `validate_code` now distinguishes git-environment failures (missing
  binary, unfetched ref, non-zero exit) from a legitimately-empty diff:
  the former emits one `field: "environment"` error so the fix-only LLM
  prompt does not waste a call asking for tests the model cannot add;
  the latter still flags missing `needs_new_tc` annotations.

### Enhanced response payload (`generate_spec` / `generate_design` / `generate_code`)

The dict returned by all three functions (and echoed as JSON by the
matching `ci analyze-cr` / `design-cr` / `develop-cr` commands) now
carries a uniform, richer shape so clients can render outcomes without
re-running validators or shelling out to git. New / changed keys:

- `stage` — one of `"spec"` / `"design"` / `"develop"`.
- `status` — `"ok"` when no residual errors remain, `"completed_with_errors"`
  otherwise (previously hard-coded `"ok"`).
- `errors` — list of structured `{field, issue, fix}` dicts surfacing the
  residual deterministic-check failures. Empty when validation passed.
- `items_changed` (design) / `files_changed` (develop) — `{created, updated,
  deleted}` lists derived from `git diff --name-status origin/main`. Item
  IDs are extracted from the YAML stem (`SYS-001` etc.).
- `started_at` (ISO 8601 UTC) and `elapsed_ms` (wall time).

Removed (placeholder fields that always returned `null` / `[]`):
`items_created`, `items_updated`, `files_written`. Use `items_changed.*`
or `files_changed.*` instead.

The `ci design-cr` / `ci develop-cr` / `ci analyze-cr` stderr summaries
now surface correction count, validation outcome, residual error count,
elapsed time, and changed-DHF / changed-files counts via a single shared
formatter.

### New helpers (`medharness.services.git`)

- `collect_path_changes(repo_root, since_ref, *paths)` —
  `{created, updated, deleted}` of file paths.
- `collect_dhf_item_changes(repo_root, since_ref)` — same shape but with
  DHF item IDs extracted from `DHF/items/.../<ID>.yaml`.

### New modules

- `medharness.services.design_validation` — `validate_design(cr_id,
  dhf_path, spec_path) -> list[dict]`
- `medharness.services.code_validation` — `validate_code(cr_id,
  dhf_path, spec_path, since_ref="origin/main") -> list[dict]`

---

## [0.3.4] — 2026-05-09

### Fixes

- `ci artifacts generate` raised `TypeError: sequence item 0: expected str
  instance, dict found` when the JUnit feed populated requirement coverage
  with test entries — `MedHarnessCore.inject_junit_results` stores each test
  as `{"name", "status"}`, but the 0.3.3 PDF formatter joined them as
  strings. The formatter now renders dicts as `"<name> [<status>]"` and
  still accepts plain strings.

---

## [0.3.3] — 2026-05-09

### Features

- `ci artifacts generate` now emits a PDF traceability matrix
  (`Requirements_Traceability_Report.pdf`) alongside the existing JSON report
  when WeasyPrint is installed (`pip install medharness[docs]`). The PDF
  renders the full UC → CRS → SYS → SRS → SWDD chain with per-level coverage
  statistics, per-item verification status, and a JUnit-derived test result
  summary. JSON output is unchanged so compliance gates continue to work.

### Fixes

- `_write_traceability_report` previously discarded the caller-supplied
  `.pdf` extension and wrote JSON only. The path is now honored: a `.pdf`
  output produces a PDF (with JSON written next to it as `.json`).

---

## [0.3.2] — 2026-05-08

### Features

- `ci design-cr` now runs a second LLM pass after DHF item generation to review the output
  against the approved spec. The review is written to
  `docs/cr-specs/<CR_ID>-Design-Review.md` and committed alongside the design artifacts.
- `ci develop-cr` now runs a second LLM pass after code generation to review the
  implementation against the approved spec. The review is written to
  `docs/cr-specs/<CR_ID>-Code-Review.md` and committed with the implementation.
- Both reviews check completeness, traceability, test annotations, and coding conventions.
  They are non-blocking — the stage advances regardless of the verdict.

---

## [0.3.1] — 2026-05-07

### Changes

- `cr_analyze.md`: removed redundant step; analyze phase now identifies DHF items that will
  need creation but does not create them (creation is design phase only)
- `req_manage.md`: removed "do not edit" restriction (skill is also used in design phase);
  added explicit "no change > update > create" preference
- All impact skills (`product_impact.md`, `architecture_impact.md`, `risk_impact.md`,
  `soup_impact.md`, `test_impact.md`): added "no change > update > create" preference
  to Design Updates sections
- Removed `AI-harness` template directory and `.claude/skills` scaffolding from `medharness init`

---

## [0.3.0] — 2026-05-06

### Features

- CI CR lifecycle commands: `ci analyze-cr`, `ci design-cr`, `ci develop-cr` for LLM-driven
  spec generation, DHF design, and code implementation
- Single-repo CR lifecycle: analyze → design → code phases driven by GitHub Actions
- `ci validate-spec` validates spec YAML front-matter (cr_id, direction_fit, affected_items,
  test_plan) with self-correction loop on failure
- `ci dhf-validate` structural gate: schema + traceability checks for CI pipelines
- `ci test-coverage` requirement-to-test coverage gate using JUnit XML evidence
- `ci evidence bundle` and `ci evidence import` for DHF artifact bundling

---

## [0.2.1] — 2026-05-06

### Fixes

- `medharness cr workflow intake-github-issue-ci --open-pr` now passes `--repo`
  explicitly to `gh` PR commands and fails with the actual CLI error when PR
  lookup or creation fails, instead of silently returning an empty `pr_url`

---

## [0.2.0] — 2026-05-05

### Breaking Changes

- `medharness init` now scaffolds into the **current directory** (single-repo layout); the
  separate DHF repo is gone — DHF lives at `DHF/` alongside product source code
- `medharness init` is now **zero-prompt** — no questions about org, repo name, or project name;
  everything is derived from the current directory name
- `_replace_placeholders` no longer accepts a `product_repo` argument
- Generated `cr-complete.yml` uses `GITHUB_TOKEN` only — `DHF_REPO_TOKEN` is no longer required

### Features

- `engineering-control.yml` now has four explicit CI phases: CR validation, DHF schema +
  traceability validation, test coverage gate, evidence bundle (post-merge)
- Test step is language-agnostic with commented examples for pytest, Jest, Maven, and Go;
  only contract is JUnit XML output to `test-results/`
- `.gitignore` is scaffolded automatically

### Changes

- `cr-analyze.yml` and `cr-develop.yml` updated for single-repo: use `github.repository`
  and `GITHUB_TOKEN` instead of cross-repo `PRODUCT_REPO_TOKEN`
- DHF README placed at `DHF/README.md` instead of the repo root
- `AI-harness/context.md` removed from scaffold — `CLAUDE.md` covers the same purpose

### Fixes

- `engineering-control.yml` install step now uses `pip install medharness` (was broken
  `gh release download` with unfilled `{github_org}/{dhf_repo_name}` placeholders)

---

## [0.1.0] — 2026-05-03

### Breaking Changes

- Merged `MedHarness-DHF` into `MedHarness` — single-repo tooling model
- `medharness init` no longer fetches from a remote repo; scaffolds from bundled templates
- `dhfkit` is no longer a separate `pip install dhfkit` package; included in `medharness`
- `medharness init` no longer accepts `--template-ref` (templates are bundled)
- Removed `pip install -e dhf/` dependency from generated CI workflows
- Generated DHF repos no longer contain `dhfkit/`, `pyproject.toml`, or `.github/prompts/`

### Features

- All DHF operations unified under `medharness dhf` (item, validate, doc, test, config, context)
- `dhfkit/templates/` — starter DHF scaffold with 12 sample items
- `docs/architecture.md` — stable architecture documentation
- `docs/adr/` — architecture decision records for major design choices
- Scaffold generates item subdirectories from doc type configs

### Fixes

- Template docs (j2) updated to reflect single-repo model
- Scaffolded GitHub Actions workflows updated for new install flow
- Example project items reflect current architecture
- Removed stale `MedHarness-DHF` references from code, docs, and fixtures

### Migration Notes

See [docs/adr/ADR-001-single-repo-tooling-model.md](docs/adr/ADR-001-single-repo-tooling-model.md) for the migration rationale.

---

## Version History Legend

- **Breaking Changes** — incompatible changes requiring user action
- **Features** — new backward-compatible capabilities
- **Fixes** — bug fixes and corrections
- **Migration Notes** — steps required to upgrade

---

*Changelog format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).*
