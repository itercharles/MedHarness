# MedHarness

**Build medical software at the speed of AI, safely.**

Your team already writes code with AI. MedHarness brings AI to the quality work that comes with every change,
so your engineers can focus on the design.

[![PyPI](https://img.shields.io/pypi/v/medharness)](https://pypi.org/project/medharness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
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

## Works with the tools you have

- **Git and your coding agent**, out of the box, with any CI.
- **Jira, spreadsheets or your QMS:** export your requirements as CSV and [import them](docs/importing.md), with the IDs they have.
  File the generated release documents, HTML or PDF, in any QMS.
- **A direct connection:** records can be kept in another system through an [adapter](docs/architecture.md#item-adapters).
  None ships for Jira or a QMS yet, and not every command works that way. [Tell us which one you need](https://github.com/itercharles/MedHarness/discussions).

## Quick start

You need Python 3.11 or newer, and git.

```bash
pip install medharness
mkdir my-device && cd my-device && git init -b main
medharness init
git add -A && git commit -m "Start the design records"
```

Then ask your coding agent: *"open a CR for PDF export and implement it"*. A CR is a change request.

To see it first, take the [ten-minute tutorial](docs/tutorial.md).

## What keeps it safe

- **AI drafts, people decide.** Do not rely on an agent to judge risk. That stays with your engineers.
- **Every change is checked.** Here an agent changed a pump's rate limit and left out the risk control that depends on it:

  ```
  FAIL [impact] CR-001: RCM-001 controls SYS-001, which changed, but RCM-001 is not in `affected_risk_items`.
  ```

<!-- BEGIN GENERATED: seeded-count — python scripts/generate_interface.py -->
The seeded-omission set stops 13 of 18 ways of leaving something out of a change.
<!-- END GENERATED: seeded-count -->
[See what gets through](docs/trust.md).

## Status

Early. Built for small teams, developed against one project
([ContourLab](https://github.com/itercharles/ContourLab)), and not yet used by an outside team. It covers the
design records of each change, not the rest of a QMS, and does not make you compliant by itself. Want to try it?
[Start a discussion](https://github.com/itercharles/MedHarness/discussions).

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
