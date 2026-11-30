# Design: T6d, what 1.0 promises and when it ships

Task T6d of [the positioning-gaps plan](2026-11-19-positioning-gaps-plan.md). T6a's interface items are settled and shipped (0.93.1). ContourLab runs 0.93.1 with the N1 rule. What remains before outreach is to say what a caller may rely on, and when the tool is ready to promise it.

## Who is promised what

A 1.0 promise is for a team that pins `medharness==1.x` in CI and in its tool-validation record. A minor upgrade must not turn its green build red, or make a script that reads the JSON wrong, unless the changelog says why.

## What is stable today, and what is missing

`docs/interface.md` already has a `## Stability` section. It lists:
- the envelope keys;
- the exit codes;
- the commands and their options;
- the report fields;
- the item file format.

It says stderr and message wording are not stable. Three things are missing or wrong:

1. **The subject of a message.** Since 0.92, the envelope section says the subject before the first colon is stable. The Stability section still says all wording is unstable. The two disagree.
2. **The configuration format.** A project writes these files:
   - `global.yaml` (chains, `required_traceability`, `impact_depth`, `unowned_paths`);
   - `doc_types/*.yaml` (fields and lifecycle checks such as `field_written`);
   - `approvers.yaml` and `soup-sources.yaml`.

   A renamed key breaks a project as surely as a renamed flag. None of it is listed.
3. **The defaults.** A project reads every default it has not overridden from the package ([configuration.md](../configuration.md#changing-the-defaults)). So a new required link or a new lifecycle check in a default type fails a project that passed, with nothing in the project changed.

Items 2 and 3 lead to the question that matters most for a gate.

## The hard question: is a stricter check a breaking change?

Every gate improvement fails some project that used to pass. 0.83 (3-word impact reasons), 0.88 (a PR names its CR) and 0.90 (`verify approval` needs a list) each did. Before 1.0 that is free. After 1.0 it is exactly what a pinned team fears.

**A. Stricter is breaking: major version only.** This is safe for adopters, but improvements wait for a major, and the tool's purpose is to catch more.

**B. Stricter is allowed in a minor and called out.** The changelog gets a `Stricter` heading. This is simple, but a minor upgrade can still turn a build red.

**C. A new check enters as a warning, and becomes an error in the next major (recommended).** One exception: when a check the docs already promise fails to fire, that is a bug. Its fix fails immediately, in a patch. For example, a missed link that `verify dhf` claims to check.

C gives a team a release of notice, in the CI log, without code that keeps old behaviour alive. The severity is one value per finding, which is not a compatibility shim. The exception keeps the tool honest: a gate that lets through what it promised to block is not something to give notice about.

The same rule covers the defaults. A new required link or lifecycle check in a default type warns until the next major.

## Breaking changes after 1.0

- **Only in a major version.** The changelog names each one under `Breaking`, with what to change.
- **No deprecation shims.** CLAUDE.md's rule stays: a renamed flag or key is renamed, not aliased. A regulated team re-validates a tool on a major upgrade anyway, and an alias would be one more behaviour to validate.
- **A major release gets an `Upgrading` section** in its changelog entry: the list of renamed or removed flags, keys and config fields, and the new checks that become errors.
- **Additions are free in a minor.** A new command, option, report key, subject word, config key or warning is not breaking.

## What stays out of the promise

- **stderr, and the sentence after the subject.** These are written for a person.
- **`dhfkit`'s Python API.** It is the engine behind the CLI. CLAUDE.md keeps it usable standalone, but no caller exists, and promising it would freeze internals. The CLI is the interface; say so.
- **Prompts, skills, `AGENTS.md`, sample items, and the starter text `init` writes.** Their output is the project's from then on.
- **The CI recipe.** It is an example to copy. It may change in a minor, as long as the commands it calls keep their promise.
- **What `build plan` and `build code` decide.** These are model output. Their report shape is stable; their content is not.

## Catching an accidental break

`docs/interface.md` is generated from the CLI and the report models, and a guard keeps it current. So every change to a command, an option or a report field already shows up in its diff.

**Recommended:** one guard. When a generated section of `docs/interface.md` loses or changes a line relative to the last release tag, the release preflight requires the version to be a major. A mistake then cannot ship as a minor. Additions pass.

The configuration format has no generated reference today. I would generate one the same way, from the pydantic models in `dhfkit/models/config.py`: keys, types and allowed values. That brings config into the same guard. It is the largest piece of work here.

One more hole: a config key the engine does not know is silently ignored (`dhfkit/tests/test_retired_config_keys_are_ignored.py`). After a rename, a project's old key would stop working with no message. **Recommended:** `verify dhf` warns on an unknown config key, naming the file and the key. A rename is then loud.

## When 1.0 ships

The plan proposed: ContourLab completes N CRs on one version without needing a tool change. Concretely:
- **5 CRs, merged on one minor version**, over at least two weeks. They should cover:
  - a requirement change with code and tests;
  - a SOUP bump (now under a CR);
  - a defect fix;
  - a design-only change;
  - a release with `build release`.
- **"Without a tool change"** means no MedHarness release was needed to get any of them through. A patch for an unrelated bug does not reset the count. A fix the CR needed does.
- **The Stability section and the guard above have shipped.**

Whether the mock audit (G7) gates 1.0 is a separate question. I recommend it does not: 1.0 is a promise about the interface, and G7 tests the evidence. Both come before outreach.

## Work, if accepted

1. **The Stability section** in `docs/interface.md`:
   - add the subject, the config format and the defaults;
   - add the stricter-check rule (C) with its exception;
   - add what is out of scope.

   CLAUDE.md gets one line pointing to it.
2. **Severity per check.** Where a check is new, it must be possible to ship it as a warning. Today each check decides severity in its own code, which is enough. No mechanism is needed until the first post-1.0 check.
3. **A generated config reference** (`docs/configuration.md` tables, from `dhfkit/models/config.py`), checked like `interface.md`. `verify dhf` warns on an unknown config key.
4. **The release-preflight guard** comparing the generated sections with the last tag.
5. **The criterion is tracked** in the plan doc, not in code: CRs counted from ContourLab's history.
6. **At 1.0:** `pyproject` 1.0.0, the `Upgrading` convention, and the README badge or line.

Items 1 and 5 are documents. Items 3 and 4 are code, about two PRs.

## Open questions for the owner

1. **Stricter checks:** A, B or C? I recommend C: warn first, error in the next major, and a broken promise is fixed at once.
2. **`dhfkit`'s Python API** stays out of the promise. Agreed?
3. **The 1.0 criterion:** 5 CRs of the listed kinds on one minor version, over two or more weeks, without a needed tool change. Agreed, or a different N?
4. **The guard, the generated config reference and the unknown-key warning:** build them now, before 1.0? I recommend yes.
5. **G7 does not gate 1.0.** Agreed?

## Decided (owner, 2026-11-30)

1. Stricter checks: C. A new check warns first and becomes an error in the next major; a check the docs already promise that fails to fire is a bug, fixed at once.
2. `dhfkit`'s Python API is outside the promise.
3. 1.0 criterion: 5 CRs of the listed kinds on one minor version, over two or more weeks, without a needed tool change.
4. The guard, the generated config reference and the unknown-key warning are built before 1.0.
5. G7 does not gate 1.0.
