# CI and releases

The CI recipe is the whole deployment; a release is cut from it. The AI stages in CI are in [the AI-assisted CR workflow](ai-workflow.md#wiring-it-into-github-actions).

## Setting up CI

`init` does not write a CI workflow, because the pipeline references your branch names, runner labels and secrets. You own it.

Copy the recipe into `.github/workflows/dhf.yml`. Replace `{{medharness_version}}` with the version you pin, and `{{test_command}}` with the command that runs your tests and writes JUnit XML into `test-results/` (for pytest, `pytest --junit-xml=test-results/junit.xml`). Three jobs, no server, no database, no account:

<details>
<summary><code>.github/workflows/dhf.yml</code></summary>

```yaml
name: DHF

on:
  pull_request:
  push:
    branches:
      - main
    tags:
      - 'v*'

jobs:
  dhf-validate:
    name: Validate DHF
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - run: pip install medharness=={{medharness_version}}

      # --strict makes a requirement with no downstream design or test
      # block the build. Drop the flag while backfilling an existing DHF; coverage
      # gaps then report as WARN and only schema, required links, and dangling
      # links block.
      - name: Schema and traceability check
        run: medharness --dhf DHF verify dhf --strict

  change-check:
    name: Check the change request
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - run: pip install medharness=={{medharness_version}}

      # The CR is named by the branch: design/CR-012, develop/CR-012, cr/CR-012.
      # A branch that does not end in one names none, and is still checked below.
      - name: Find the change request
        id: cr
        env:
          BRANCH: ${{ github.head_ref }}
        run: echo "id=$(echo "$BRANCH" | grep -oE 'CR-[0-9]+$' || true)" >> "$GITHUB_OUTPUT"

      # A squash merge commits the PR title to main, so the CR ID in it is how
      # main's history says which change request a commit belongs to.
      - name: The pull request title names the change request
        if: steps.cr.outputs.id != ''
        env:
          CR: ${{ steps.cr.outputs.id }}
          TITLE: ${{ github.event.pull_request.title }}
        run: |
          if ! printf '%s' "$TITLE" | grep -qwF "$CR"; then
            echo "::error::Start the pull request title with '$CR: ' - the squash commit on main carries the title."
            exit 1
          fi

      - name: Impact record against the branch
        if: steps.cr.outputs.id != ''
        env:
          CR: ${{ steps.cr.outputs.id }}
          BASE: ${{ github.base_ref }}
        run: medharness --dhf DHF verify impact --cr "$CR" --since-ref "origin/$BASE"

      # With no CR, this fails a branch that changes a DHF item or a file a module owns.
      - name: A branch with no change request changes no DHF
        if: steps.cr.outputs.id == ''
        env:
          BASE: ${{ github.base_ref }}
        run: medharness --dhf DHF verify impact --since-ref "origin/$BASE"

      - name: Run the tests
        if: steps.cr.outputs.id != ''
        run: "{{test_command}}"

      # A design pull request has no code to verify yet, and its CR cannot close: the develop one is held to this.
      - name: What the CR changed is verified, and the CR can close
        if: steps.cr.outputs.id != '' && !startsWith(github.head_ref, 'design/')
        env:
          CR: ${{ steps.cr.outputs.id }}
        run: medharness --dhf DHF verify tests --cr "$CR" --junit test-results

  release:
    name: Release
    if: startsWith(github.ref, 'refs/tags/v')
    needs: dhf-validate
    runs-on: ubuntu-latest
    permissions:
      contents: write
      pull-requests: write
    steps:
      # The tag, not main: the tests and the evidence must be of the commit the
      # tag names, and main may have moved past it. The REL pull request below
      # comes from a branch made at the tag.
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.ref }}
          fetch-depth: 0   # what changed since the previous release is read from the history
          token: ${{ secrets.GITHUB_TOKEN }}

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - run: pip install medharness=={{medharness_version}}

      - name: Extract version from tag
        id: ver
        run: echo "version=${GITHUB_REF_NAME#v}" >> "$GITHUB_OUTPUT"

      # Every requirement must be verified by this run's JUnit: the release is cut
      # from the tests of the commit it ships, not from a result produced elsewhere.
      - name: Run the tests
        run: "{{test_command}}"

      - name: Build the release
        env:
          VERSION: ${{ steps.ver.outputs.version }}
        run: |
          medharness --dhf DHF build release \
            --release "$VERSION" \
            --out-dir artifacts \
            --junit test-results \
            --write

      # Through a pull request, not a push to main: a branch protection rule
      # requiring review is the normal configuration for a controlled repo, and
      # a REL item is a DHF record like any other. The branch starts at the tag,
      # so the REL commit sits on the commit that was released.
      - name: Open a pull request for the REL item
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          VERSION: ${{ steps.ver.outputs.version }}
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add DHF/
          if git diff --cached --quiet; then
            echo "No DHF change to record for $VERSION."
            exit 0
          fi
          BRANCH="chore/release-$VERSION"
          git checkout -b "$BRANCH"
          git commit -m "ci: release $VERSION"
          git push origin "$BRANCH"
          gh pr create --base main --head "$BRANCH" \
            --title "ci: release $VERSION" \
            --body "REL item and software BOM for version $VERSION, written by the release job. Artifacts are attached to the workflow run."

      - uses: actions/upload-artifact@v4
        with:
          name: release-${{ steps.ver.outputs.version }}
          path: artifacts/
```

</details>

GitHub lets a workflow open a pull request, as the release job does, only when **Settings → Actions → General → Allow GitHub Actions to create and approve pull requests** is on.

| Job | Runs on | Purpose |
|-----|---------|---------|
| `dhf-validate` | PRs, pushes to `main`, `v*` tags | Schema, required links, dangling links, coverage |
| `change-check` | PRs | A branch ending in a CR's ID (`develop/CR-012`) must have that ID in its PR title, and `verify impact` and `verify tests --cr` check the CR's record of its impact against the branch and that what it changed is verified (the second is skipped on a `design/` branch, whose code comes later). Any other branch runs `verify impact` with no CR, which fails it if it changes a DHF item or a module's file |
| `release` | `v*` tags | Checks out the tag, runs the tests and `build release` on it: the evidence bundle as a workflow artifact, and the REL item back to `main` through a pull request from a branch made at the tag |

Merge with squash, so the title, and the CR ID in it, becomes the commit on `main`; a rebase merge drops it.

Adopt it incrementally: `dhf-validate` alone is useful from day one. Add `change-check` when changes go through change requests, and `release` when you start cutting versions.

Writing your own pipeline instead? [interface.md](interface.md) is the contract: the shape every gate returns, exit codes, and what may change between versions.

## Cutting a release

```bash
medharness --dhf DHF build release --release 1.2.0 --out-dir artifacts --junit test-results
```

One command builds everything a release needs into one directory: the release baseline, the software BOM, a CycloneDX SBOM, the specifications, a traceability report per matrix, test evidence, and `evidence-manifest.json` hashing every file, and a `README.md` that says what each file is. `--junit` is required: every requirement must be verified by it.

Run it on `main` before you push the tag. Without `--write` it records nothing, and it is the first check that holds the tests against every requirement: `verify tests --cr` looks only at what one CR changed. A problem found in the release job means moving the tag.

Before it writes anything to the DHF, it checks that (`verify dhf --strict` and `verify tests --strict` print the fix for what they find):

- the DHF passes `verify dhf`, with coverage gaps failing;
- every included CR is `completed` (by default every completed CR not yet in a release; `--cr` chooses) **and still closes**: it meets the criteria of its move to `completed` and what it changed has passing tests. `completed` is a status anyone can write, so this is asked again, with your `--junit` evidence;
- every open defect carries a `release_rationale` (IEC 62304 §9.7).
- no change in the release belongs to an unfinished CR: an item changed since the previous release that a CR outside the release lists, while that CR is neither `completed`, `rejected` nor `cancelled`, fails it. An item changed that no CR lists is a warning (CRs and defect reports, records of the process, are not counted). So is a file a MODULE owns that changed since the previous release's commit and reaches an item no CR in the release lists, as after a fix made straight on `main`; this needs the history back to that commit (`fetch-depth: 0`). And so, on the first release, when nothing can be compared, is an unfinished CR whose items the release carries.

The evidence must be of the commit it names. With `--write`, a tracked file that differs from `HEAD` (modified, staged or deleted), or an untracked file under the DHF folder, fails the release: commit it, or run without `--write` to preview. Without `--write` the same finding is a warning, and `release-baseline.json` records `tree_clean`. Paths under `--out-dir` and `--junit` are not counted. On a tag event (`GITHUB_REF_TYPE=tag`), a warning says when `HEAD` is not the commit the tag points at, which is why the release job checks out the tag and not `main`. The tool cannot see which commit the test results came from; the job runs the tests and `build release` on one checkout, and the hash of the results in the manifest ties the two.

`--write` records the REL item, **only when every check passed**. A failing release still writes its evidence so you can read why, and leaves the DHF unchanged.

## Signing a release

When the project keeps `DHF/config/approvers.yaml` (each person with their roles and public keys), a release is signed before it is issued. `approval_roles` and `release_role` in `global.yaml` say which role owns which specification. Without that file none of this applies ([ADR-004](adr/ADR-004-signed-approvals.md)).

```yaml
# DHF/config/approvers.yaml
- name: Ada Example
  principal: ada              # one word: the identity the signature is checked against
  roles: [quality-lead, software-lead]
  keys:
  - sk-ssh-ed25519@openssh.com AAAA… ada@example.com      # the .pub file, one line
```

By default the documents are signed by `product-manager` (CRS, UC), `system-architect` (SYS, SYSARCH), `software-lead` (SRS, SWDD, MODULE, SOUP), `risk-manager` (RISK, RCM) and `quality-lead` (CR, the plans, and the release itself). One person may hold several roles. `ssh-keygen -t ed25519-sk` makes a key on a hardware token that asks for a touch. A signature with an ordinary key (`ssh-keygen -t ed25519`), or from someone marked `no_touch_required: true`, is as valid, and the check and the approval sheet say that it was made without proven presence.

```bash
medharness --dhf DHF build release --release 1.2.0 --out-dir artifacts --junit test-results --write
medharness --dhf DHF item approve --release 1.2.0 --key ~/.ssh/id_ed25519_sk
medharness --dhf DHF verify approval --release 1.2.0
medharness --dhf DHF build approvals --release 1.2.0 --out-dir artifacts
```

1. **Run the release.** `--write` also writes `DHF/releases/1.2.0/manifest.yaml` (the roles each document needs, by which an issued release is judged even after `approval_roles` or its defaults change; the commit the release was built from, which the signatures therefore cover; the item hashes each specification consists of, and under `PLAN` the hash of each plan in `documents/plans/`) and `changes.md` (what changed in each since the previous release). Commit both.
2. **Each signer approves.** `item approve --release` shows the changes to the documents the signer's roles own, asks for confirmation, and writes one signed record under `DHF/approvals/release-1.2.0/`. Commit it; the record proves itself, so who commits it does not matter.
3. **Check it.** `verify approval --release` passes when every document has a valid signature from its role over its current content, and the release has the release role's. An item edited after the manifest was written fails it: run `build release --write` again, which rewrites the release's REL item and manifest while the REL is still a draft, and sign the affected documents again. A signer who signs again is shown what changed since their own signature, provided the manifest they signed was committed.
4. **Issue it.** Move the REL from `draft` with `item transition REL-… approved`, then `item transition REL-… released`. The second refuses until that check passes, and `verify approval` fails a branch on which a REL reached `released` unsigned, so hand-editing the status does not get around it. A REL released before the branch is not judged again; re-verify a past release on its own commit. The gate keys on the state name `released`: a REL lifecycle that never reaches it fails `verify approval`, so renaming that state cannot switch the gate off.
5. **Render the sheet.** `build approvals` runs that check and, only if it passes, writes `approval-sheet.html` (`--doc-format pdf` for PDF): for each document its hashes and every signature over it. The sheet presents the records; they stay the evidence. Render it into the folder of the release's evidence (the job's `artifacts/`): the manifest records the hash of that bundle's `evidence-manifest.json`, so the release role's signature covers the test results and the rest of the evidence, and `build approvals` refuses a bundle that differs from it or is not there. To keep the bundle on a GitHub Release, attach the whole folder as one zip and unzip it before this step, so that no file is renamed.

A copy of a signed DHF carries its approval log, and `verify approval` judges every record in it against the copy's `approvers.yaml`. A test that copies the DHF and swaps in a throwaway signing key fails with "not on the approvers list" as soon as the first real release is signed. Such a test should leave out `DHF/approvals/`, or keep the real approvers list.
