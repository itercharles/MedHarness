# MedHarness

**Medical software needs design records for every change. Let your AI agent draft them, so your engineers can stay on the code.**

Your coding agent drafts the design history file (DHF) that IEC 62304 asks for. Ordinary code, never a
model, checks that the records, the code and the tests agree. You review and decide.

[![PyPI](https://img.shields.io/pypi/v/medharness)](https://pypi.org/project/medharness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)

![A change is asked for in one sentence; the agent drafts the requirement, design and change request; the checks confirm they agree with the code and tests; the release documents are generated](https://raw.githubusercontent.com/itercharles/MedHarness/main/docs/assets/pump-demo.gif)

## The problem

Change one line of medical-device software, and IEC 62304 wants the requirements, design, risks and tests
it touched, each traced to the next. That leaves two bad choices:

- **Engineers write the records.** It is slow, it takes them away from the code, and the records drift from it.
- **An AI agent writes them.** It is quick, but nobody can be sure they are complete or true.

MedHarness makes the second one usable.

## How it works

| Step | Who |
|---|---|
| Ask for a change, in a sentence | **You** |
| Draft the requirements, design, test points and change request, linked to each other | Your agent |
| Review the draft, and decide on risk | **You** |
| Write the code and tests | Your agent, or you |
| Check that records, code and tests agree, before the merge | MedHarness |
| Generate the release documents: specifications, traceability reports, list of components, test evidence | MedHarness |

It works with the coding agent you already use. The DHF lives in your git repository, one small YAML
file per item, so a change and its records are reviewed together.

**Risk stays with people.** An agent may draft a risk record, but do not rely on it to judge what is safe.
MedHarness only points the reviewer to the risks linked to the change.

## Quick start

You need Python 3.11 or newer, and git.

```bash
pip install medharness     # in the environment that runs your tests
mkdir my-device && cd my-device && git init -b main
medharness init            # writes DHF/ with sample items, and AGENTS.md for your agent
git add -A && git commit -m "Start the DHF"
```

Then ask your coding agent: *"open a CR for PDF export and implement it"*. A CR is a change request.

- **Ten minutes:** the [tutorial](docs/tutorial.md) takes one change through the checks. It needs no AI.
- **Longer:** [your first project](docs/first-project.md) goes from an empty DHF to a signed release.
- **Unattended:** CI can [draft from an issue](docs/ai-workflow.md#wiring-it-into-github-actions). That runs an agent
  with a shell, so read [ai-security.md](docs/ai-security.md) first.

## You do not have to take the agent's word for it

In the demo project, one agent raises an infusion pump's
rate limit and forgets a record that depends on it. The check names it, and says how to fix it:

```
FAIL [impact] CR-001: RCM-001 controls SYS-001, which changed, but RCM-001 is not in `affected_risk_items`.
```

It also stops code that no change request explains, a requirement with no passing test, and a link that leads
nowhere. See for yourself, with no AI and nothing to configure:

```bash
curl -fsSLO https://raw.githubusercontent.com/itercharles/MedHarness/main/examples/pump-demo.sh
bash pump-demo.sh          # builds ./pump-demo and prints the commands to run
```

It does not catch everything, and we measure that too.
<!-- BEGIN GENERATED: seeded-count — python scripts/generate_interface.py -->
The seeded-omission set stops 13 of 18 ways of leaving something out of a change.
<!-- END GENERATED: seeded-count -->
[How far to trust the checks](docs/trust.md) lists the five it misses, and what a reviewer should read.

## Who it is for

Small teams (one to ten people) building medical software with AI coding agents, with little quality or
regulatory capacity of their own. It covers IEC 62304 and the part of ISO 14971 that a change touches.

It is not a quality management system, it does not judge whether a clinical or risk conclusion is right, and
using it does not make you compliant. The [charter](docs/charter.md) has the promises and the limits.

**Status: early.** It is developed against one project, [ContourLab](https://github.com/itercharles/ContourLab), a
contouring workspace for radiation oncology. No outside team has used it yet. If you would try it on a real
repository, [start a discussion](https://github.com/itercharles/MedHarness/discussions).

## What a record looks like

```yaml
id: SRS-012
title: Password must be at least 12 characters
derives_from: [SYS-004]
verification_method: [Test]
testing: |
  T1: an 11-character password is rejected
```

`item` commands read and change records, `verify` checks and writes nothing, `build` drafts and generates, and
`init` sets up a project.

## Documentation

- **Start:** [tutorial](docs/tutorial.md) · [first project](docs/first-project.md) · [adopting it](docs/adopting.md) ·
  [importing what you have](docs/importing.md)
- **Every day:** [working with your agent](docs/agents.md) · [from design to code](docs/ai-workflow.md) ·
  [CI and signing a release](docs/ci.md) · [third-party components](docs/soup.md)
- **Quality and trust:** [for quality and regulatory](docs/for-quality.md) · [how far to trust the checks](docs/trust.md) ·
  [the tool's own validation](docs/validation.md) · [what the AI stages can do](docs/ai-security.md)
- **Reference:** [commands and reports](docs/interface.md) · [configuration](docs/configuration.md) ·
  [architecture](docs/architecture.md) · [changelog](CHANGELOG.md)

## License

MIT. See [LICENSE](LICENSE).
