# MedHarness

**Build medical software at the speed of AI, safely.**

Your team already writes code with AI. MedHarness brings AI to the quality work that comes with every change,
so your engineers can focus on the design.

[![PyPI](https://img.shields.io/pypi/v/medharness)](https://pypi.org/project/medharness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/itercharles/MedHarness/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)

![An engineer asks for a change; MedHarness has the agent draft the design records, checks them against the code and tests, and generates the release documents](https://raw.githubusercontent.com/itercharles/MedHarness/main/docs/assets/pump-demo.gif)

## The problem

AI writes the code in minutes. Then the quality system (QMS) slows you down: every change needs its requirements,
design, tests and change request updated, and IEC 62304 asks you to show that they agree.

MedHarness has your AI agent do that work too, and checks the result.

## How it works

1. **Your engineer** says what should change.
2. **MedHarness and your agent** draft the requirements, design and test points.
3. **Your engineer** corrects and approves the design, and decides on risk.
4. **MedHarness and your agent** write the code and tests.
5. **MedHarness** checks that it all agrees, with ordinary code and no AI, and generates the release documents.

Run it in either place:

- **At your desk,** with the coding agent you already use.
- **In CI.** Label an issue, and CI drafts the design and opens a pull request. Your engineer reviews it there, and CI writes the
  code the same way. [Set it up](https://github.com/itercharles/MedHarness/blob/main/docs/ai-workflow.md#wiring-it-into-github-actions) with GitHub Actions, and read
  [what the agent can do](https://github.com/itercharles/MedHarness/blob/main/docs/ai-security.md) first.

Whichever you choose, the [checks run in CI](https://github.com/itercharles/MedHarness/blob/main/docs/ci.md) before a change can merge.

## Where your records live

You choose:

- **In MedHarness.** Storage for the design history file (DHF) is built in, using git. Already have requirements in Jira, a
  spreadsheet or a QMS? [Import them](https://github.com/itercharles/MedHarness/blob/main/docs/importing.md) from a CSV export and keep their IDs.
- **In your own system.** An [adapter](https://github.com/itercharles/MedHarness/blob/main/docs/architecture.md#item-adapters) can connect MedHarness to Jira or a QMS.
  This is early: no ready-made adapter ships yet, and some commands still need git.
  [Tell us which system you use](https://github.com/itercharles/MedHarness/discussions).

Either way, release documents come out as HTML or PDF, ready to file wherever you need them.

## Quick start

You need Python 3.11 or newer, and git.

```bash
pip install medharness
mkdir my-device && cd my-device && git init -b main
medharness init
git add -A && git commit -m "Start the design records"
```

Then ask your coding agent: *"open a CR for PDF export and implement it"*. A CR is a change request.

To see it first, take the [ten-minute tutorial](https://github.com/itercharles/MedHarness/blob/main/docs/tutorial.md).

## What keeps it safe

- **AI drafts, people decide.** Do not rely on an agent to judge risk. That stays with your engineers.
- **Every change is checked.** Here an agent changed a pump's rate limit and left out the risk control that depends on it:

  ```
  FAIL [impact] CR-001: RCM-001 controls SYS-001, which changed, but RCM-001 is not in `affected_risk_items`.
  ```

- **Everything can be traced, down to the code.** Linking requirements to tests is common. Linking them to code is the hard part.
  Here you can start anywhere: from a requirement to its risks, design, code and tests, or from a line of code back to the
  change request and the requirement behind it.

<!-- BEGIN GENERATED: seeded-count — python scripts/generate_interface.py -->
The seeded-omission set stops 13 of 18 ways of leaving something out of a change.
<!-- END GENERATED: seeded-count -->
[See what gets through](https://github.com/itercharles/MedHarness/blob/main/docs/trust.md).

## Status

Early. Built for small teams, developed against one project
([ContourLab](https://github.com/itercharles/ContourLab)), and not yet used by an outside team. It covers the
design records of each change, not the rest of a QMS, and does not make you compliant by itself. Want to try it?
[Start a discussion](https://github.com/itercharles/MedHarness/discussions).

## Documentation

- **Start:** [tutorial](https://github.com/itercharles/MedHarness/blob/main/docs/tutorial.md) · [first project](https://github.com/itercharles/MedHarness/blob/main/docs/first-project.md) · [adopting it](https://github.com/itercharles/MedHarness/blob/main/docs/adopting.md) ·
  [importing what you have](https://github.com/itercharles/MedHarness/blob/main/docs/importing.md)
- **Every day:** [working with your agent](https://github.com/itercharles/MedHarness/blob/main/docs/agents.md) · [from design to code](https://github.com/itercharles/MedHarness/blob/main/docs/ai-workflow.md) ·
  [CI and signing a release](https://github.com/itercharles/MedHarness/blob/main/docs/ci.md) · [third-party components](https://github.com/itercharles/MedHarness/blob/main/docs/soup.md)
- **Quality and trust:** [for quality and regulatory](https://github.com/itercharles/MedHarness/blob/main/docs/for-quality.md) · [how far to trust the checks](https://github.com/itercharles/MedHarness/blob/main/docs/trust.md) ·
  [the tool's own validation](https://github.com/itercharles/MedHarness/blob/main/docs/validation.md) · [what the AI stages can do](https://github.com/itercharles/MedHarness/blob/main/docs/ai-security.md)
- **Reference:** [commands and reports](https://github.com/itercharles/MedHarness/blob/main/docs/interface.md) · [configuration](https://github.com/itercharles/MedHarness/blob/main/docs/configuration.md) ·
  [architecture](https://github.com/itercharles/MedHarness/blob/main/docs/architecture.md) · [changelog](https://github.com/itercharles/MedHarness/blob/main/CHANGELOG.md)

## License

MIT. See [LICENSE](https://github.com/itercharles/MedHarness/blob/main/LICENSE).
