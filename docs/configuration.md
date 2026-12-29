# Configuration

What you can change in `DHF/config/`, and what each change reaches.

## Changing the defaults

MedHarness ships defaults: 13 item types (CRS, UC, SYS, SYSARCH, MODULE, SRS, SWDD, RISK, RCM, SOUP, CR, DEF, REL), the links that are required, and the specification templates. Your project overrides any of them by adding a file under `DHF/config/` or `DHF/documents/specs/`. Where you have a file it is used instead; where you have none, the default applies, so upgrading `medharness` upgrades everything you have not overridden.

An override **replaces** the default it names, never merges into it. The one exception is `document_specifications`, which is merged per type code. Start from a copy of the default (in [`dhfkit/templates`](../dhfkit/templates)) and edit.

| To change | Do this |
|---|---|
| A setting, such as which links are required | Write that key in `DHF/config/global.yaml`. Your value is the whole value |
| The fields or lifecycle of an item type | Add `DHF/config/doc_types/srs.yaml` with `code: SRS` |
| An item type of your own | Add a file there with a new `code`, and its specification under its code in `document_specifications` |
| An item type you do not use | List it in `omit_doc_types` in `global.yaml`; its entry in `document_specifications` goes with it |
| A specification template | Add a file of the same name in `DHF/documents/specs/` |

An overridden type stops following the package's changes to it, so override only what you change.

A lifecycle transition's `criteria` use one of four `check_type`s: `field_present` (set, possibly empty), `field_not_empty`, `field_written` (prose: not a placeholder, at least three words), and `not_listed_in`. Any other value blocks the transition.

### Your own types and relationships

A relationship is a field on the child item, with the types it may point at. This adds hardware requirements that refine a SYS:

```yaml
# DHF/config/doc_types/hwr.yaml
code: HWR
name: Hardware Requirement
prefix: HWR-
directory: hwr
properties:
- id
- name: title
  format: short_text
- name: content
  format: long_text
- name: refines
  format: relationship        # or item_multiselect; both hold item IDs
  description: Hardware requirement refines a system requirement
  target_types: [SYS]         # a link to anything else is refused
```

```yaml
# DHF/config/global.yaml
required_traceability:        # replaces the default list: copy the rules you keep
- source_type: HWR
  direction: upstream
  field: refines
  target_type: SYS
  min_count: 1
traceability_matrices:        # the chains coverage is checked along
- name: Hardware chain
  description: SYS to HWR
  path: [SYS, HWR]
```

An `upstream` rule must name a non-blank `field` on the source item. If it does not, MedHarness rejects the configuration before checking any items. A `downstream` rule may omit `field`.

`required_traceability: []` turns every rule off. A rule may add `or_covered_by: <type>` as a second way to be satisfied; the default `SYS satisfies CRS` has `or_covered_by: RCM`.

Everything reads this: `verify dhf`, `item create|update` (they refuse a link to a missing item or the wrong type), the release's traceability reports, and `build plan`. Only what is configured is checked.

**Say what belongs at each level.** A type's `description` is your definition of its tier: what belongs there, what does not, one example. `build plan` gives it to the model, which decides from it where a new item sits. The defaults say it for a typical product; in your own copy of a type, write it in your words.

**Severity and probability of a risk.** The shipped RISK type uses two five-step scales, where 1 is the least and 5 the worst: `S1` negligible to `S5` catastrophic, and `P1` improbable to `P5` frequent. `_pre` is before the risk controls, `_post` with them. MedHarness attaches no more meaning to a step than its order and does not derive `risk_acceptability` from them: define each step and your acceptance criteria in your risk management plan. To use other scales, override the RISK type and change the `options`. `verify dhf` warns about a risk with a blank hazard, effect, severity, probability or acceptability.

## Item fields

The fields of the default types, for `item create|update --data`. A type you override has the fields you give it. A list is
written `["SYS-001"]`, also with one entry. Beside these an item may have a `status`, which `item transition` moves. `verify impact` prints the form
of a CR's `impact_analysis`.

<!-- BEGIN GENERATED: item-fields — python scripts/generate_interface.py -->
#### CR: Change Request

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `description` | text |
| `justification` | text |
| `impact_assessment` | text |
| `priority` | one of `High`, `Medium`, `Low` |
| `requested_by` | text |
| `assigned_to` | text |
| `affected_items` | a list of item IDs |
| `reviewed_items` | a list of item IDs |
| `affected_risk_items` | a list of RISK or RCM IDs |
| `target_version` | text |
| `category` | text |
| `implementation_notes` | text |
| `triage_result` | structured data |
| `impact_analysis` | structured data |
| `ai_runs` | structured data |
| `target_release` | a list of REL IDs |

#### CRS: Customer Requirement

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `user_group` | text |
| `source` | text |
| `derives_from` | a list of UC IDs |
| `rationale` | text |
| `stakeholder` | text |
| `priority` | one of `Critical`, `High`, `Medium`, `Low` |
| `testing` | text |
| `verification_criteria` | text |
| `verification_method` | a list of `Test`, `Inspection`, `Analysis`, `Demonstration` |

#### DEF: Defect

| Field | Holds |
|---|---|
| `title` | text |
| `description` | text |
| `steps_to_reproduce` | text |
| `severity` | one of `Critical`, `High`, `Medium`, `Low` |
| `priority` | one of `High`, `Medium`, `Low` |
| `reported_by` | text |
| `assigned_to` | text |
| `violated_requirements` | a list of CRS or SYS or SRS or SWDD IDs |
| `affected_items` | a list of item IDs |
| `root_cause` | text |
| `resolution` | text |
| `found_in_release` | a list of REL IDs |
| `release_rationale` | text |
| `fixed_in_release` | a list of REL IDs |

#### MODULE: Software Module

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `safety_class` | text |
| `segregation_rationale` | text |
| `paths` | a list |

#### RCM: Risk Control Measure

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `mitigates` | a list of RISK IDs |
| `implements` | a list of SYS or SRS IDs |
| `control_type` | one of `Inherently Safe Design`, `Protective Measure`, `Information for Safety` |
| `implementation_status` | one of `Planned`, `Implemented` |

#### REL: Release

| Field | Holds |
|---|---|
| `title` | text |
| `version` | text |
| `content` | text |
| `included_items` | a list of CR IDs |
| `known_anomalies` | a list |
| `release_notes` | text |

#### RISK: Risk Analysis

| Field | Holds |
|---|---|
| `title` | text |
| `hazard` | text |
| `cause` | text |
| `effect` | text |
| `severity_pre` | one of `S1`, `S2`, `S3`, `S4`, `S5` |
| `probability_pre` | one of `P1`, `P2`, `P3`, `P4`, `P5` |
| `severity_post` | one of `S1`, `S2`, `S3`, `S4`, `S5` |
| `probability_post` | one of `P1`, `P2`, `P3`, `P4`, `P5` |
| `risk_acceptability` | one of `Acceptable`, `ALARP`, `Unacceptable` |
| `risk_benefit` | text |

#### SOUP: Software of Unknown Provenance

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `name` | text |
| `version` | text |
| `manufacturer` | text |
| `license` | text |
| `purpose` | text |
| `homepage` | text |
| `source` | text |
| `ecosystem` | text |
| `cve_count` | text |
| `accepted_vulns` | a list |
| `risk_rating` | text |
| `safety_class` | text |
| `verification_method` | text |

#### SRS: Software Requirement

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `derives_from` | a list of SYS IDs |
| `performance` | text |
| `testing` | text |
| `verification_criteria` | text |
| `verification_method` | a list of `Test`, `Inspection`, `Analysis`, `Demonstration` |

#### SWDD: Software Detailed Design

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `implements` | a list of SRS or SYS IDs |
| `module` | a list of MODULE IDs |
| `paths` | a list |

#### SYS: System Requirement

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text (required) |
| `category` | one of `Functional`, `Performance`, `Security`, `Usability`, `Reliability`, `Maintainability`, `Change Control`, `Document Management` (required) |
| `verification_method` | a list of `Test`, `Inspection`, `Analysis`, `Demonstration` |
| `critical_safety` | `true` or `false` |
| `satisfies` | a list of CRS IDs |
| `testing` | text |
| `verification_criteria` | text |

#### SYSARCH: System Architecture

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
| `design` | a list of SYS IDs |

#### UC: Use Case

| Field | Holds |
|---|---|
| `title` | text |
| `content` | text |
<!-- END GENERATED: item-fields -->

## What `verify impact` reads

- The CR's `affected_items`: the branch's DHF changes must be exactly that list, apart from the CR itself. `--code-path PATH` also requires a change under PATH.
- `impact_depth` in `global.yaml`: how many typed links out from a changed item it looks for an item that depends on it and was neither changed nor listed in the CR's `reviewed_items`. `0` turns it off.
- A MODULE lists the paths it owns in `paths` (a trailing `/` is a directory), from the top of the project, with `/` and in the letter case of the files; `verify dhf` names an entry that matches no file. A changed file then reaches the SWDD items that name that module, and the requirements they implement, which must be changed or listed in `reviewed_items`.
- Point a module at its source folder (`gui/src/`), not at the folder of the whole component (`gui/`). Everything under an owned path is product code, so a README, a test or a build script there asks for the same review as the code: `unowned_paths` does not take a file back from a module.
- When a module has several SWDD items, list in each one's `paths` the files it describes. A changed file then reaches only the SWDD items that name it and those that name none; a file no SWDD of its module names still reaches them all. An SWDD may also list a file of another module whose behaviour it describes, and is then asked about when that file changes; one that lists only such files still describes the whole of its own module. `verify dhf` warns about an entry no module owns or that matches no file, and about an SWDD that lists `paths` and links to no module. Narrowing `paths` in the branch that changes the code does not hide anything: `verify impact` names what the code reached before. List a file that serves two designs in both: `verify impact` warns when a changed SWDD names none of the files changed in its module.
- When changed code reaches a requirement that a risk control is linked to, or one below it, and the CR names none of those controls or their risks, `verify impact` warns. List those the change touches in `affected_risk_items`, or a control in `reviewed_items` with the reason it still holds.
- `verify impact` warns when the text of an SWDD names a changed file (`dose.py`, or `DicomRepoPanel` for `DicomRepoPanel.tsx`) and nothing else asks about it. List the file in that SWDD's `paths` if it describes it.
- When a branch changes an SWDD but none of its module's files yet, a warning says what the code will reach, so that the impact record can be settled with the design.
- Once any module declares `paths`, a changed file no module owns fails too, unless `unowned_paths` in `global.yaml` exempts it (by default `tests/`, `Tests/` and `test/` at the top of the repository, docs, CI workflows, Markdown, licences and lockfiles). Until then the code check is off.
- Without `--cr`, it decides whether the branch needs one: a changed item other than a CR or release, or a changed file a module owns (so none until a module declares `paths`), fails with the CR to name.

## Items from another system

Every command reads one YAML file per item under `DHF/items/`. A team whose requirements live in another tool exports them into that format and runs the same commands. `medharness verify dhf` checks the export.

- The file is any name ending `.yaml`; the folder does not matter.
- `id` is required, and its prefix (`SRS-`) picks the type.
- Only fields the type declares are allowed; declare an extra one by overriding the type first.
- A link is a field of format `relationship` or `item_multiselect`: IDs of a type its `target_types` accepts.

To read a tool directly instead, an installed adapter is chosen with `store:` in `global.yaml` ([architecture.md](architecture.md#item-adapters)). The commands that read the branch's diff or sign releases need the items in Git and refuse another store; that page lists them.

## Reference

Every key the engine reads, generated from the configuration models. A key not listed here is ignored, and `verify dhf` warns about it. The files are YAML; where a file is absent, the [default](#changing-the-defaults) applies. What is stable about them is stated in [interface.md](interface.md#stability).

<!-- BEGIN GENERATED: config — python scripts/generate_interface.py -->
#### `global.yaml`

| Key | Type | Meaning |
|---|---|---|
| `project_name` | string | Product name, shown on generated documents |
| `global_lifecycle` | `GlobalLifecycle` or null | Global lifecycle configuration |
| `traceability_matrices` | list of `TraceabilityMatrix` | The chains coverage is checked along; none means no coverage is checked |
| `required_traceability` | list of `RequiredTraceabilityRule` | Required traceability rules; none means no link is required |
| `document_specifications` | object | Per item type code, the specification rendered for it: `source` (a template file) and `doc_type_name` |
| `impact_depth` | integer | How many links from a changed item `verify impact` looks for dependents that were not reviewed; 0 turns it off |
| `approval_roles` | object | Per item type code, the roles whose signature the release's specification of that type needs, and under `PLAN` the plans in documents/plans/; a type with no entry needs none. Read only when DHF/config/approvers.yaml exists |
| `release_role` | string | The role whose signature the release as a whole needs, over its manifest. Read only when DHF/config/approvers.yaml exists |
| `unowned_paths` | list of strings | Paths no MODULE has to own (docs, CI, lockfiles): a directory ends in '/', anything else is a file or glob |
| `placeholder_patterns` | list of strings | Regular expressions for text that stands in for content (TBD, the starter items' 'Replace with your own') |
| `store` | object | Where items are kept: `type`, and that adapter's settings |
| `omit_doc_types` | list of strings | Item type codes of the defaults this project does not use |

#### `global.yaml`, `global_lifecycle`

| Key | Type | Meaning |
|---|---|---|
| `states` | list of `LifecycleState` | All available lifecycle states |

#### `global.yaml`, each of `global_lifecycle.states`

| Key | Type | Meaning |
|---|---|---|
| `id` | string | Unique state identifier (e.g., 'draft', 'approved') |
| `label` | string | Human-readable label |
| `action_label` | string or null | Label for action to reach this state |
| `is_initial` | boolean | Whether this is an initial state for new items |
| `is_stable` | boolean | Whether items in this state are stable/locked |

#### `global.yaml`, each of `traceability_matrices`

| Key | Type | Meaning |
|---|---|---|
| `name` | string | Matrix name |
| `description` | string | Matrix description |
| `path` | list of strings | List of doc type codes in trace order |

#### `global.yaml`, each of `required_traceability`

| Key | Type | Meaning |
|---|---|---|
| `source_type` | string | Source document type code (e.g., 'SRS') |
| `direction` | string | 'upstream' (source links to target) or 'downstream' (target links to source) |
| `field` | string or null | Field name on source item (required for upstream) |
| `target_type` | string | Target document type code (e.g., 'SYS') |
| `min_count` | integer | Minimum required links |
| `or_covered_by` | string or null | Another type code: an item of that type linking to the source also satisfies this rule |
| `or_target_type` | string or null | Another type code: for an upstream rule, a link in `field` to an item of that type also counts |

#### `doc_types/*.yaml`

| Key | Type | Meaning |
|---|---|---|
| `code` | string | Document type code (e.g., 'SYS') |
| `name` | string | Human-readable name |
| `description` | string or null | What belongs at this type's level, in the project's own words |
| `prefix` | string | ID prefix (e.g., 'SYS-') |
| `directory` | string or null | Storage directory name |
| `role` | string or null | Semantic role: a type whose role ends in `_requirement` is a requirement |
| `properties` | list of object or null | Project-specific field schema |
| `lifecycle` | object or null | `transitions`: each has `from_states`, `to_state`, an optional `label` and `criteria`; one starts `from_states: [null]`, the initial state; each criterion an `id`, `name`, `check_type` (see the check types below), `field` and `required`; `not_listed_in` also takes the `role` (or `type` code) of the items that must not list it. Without a lifecycle the type follows `global_lifecycle` |
| `has_verification` | boolean | Whether items of this type carry a verification status |

#### `doc_types/*.yaml`, each of `properties`

| Key | Type | Meaning |
|---|---|---|
| `name` | string | Property name (field name in data) |
| `format` | `short_text` · `long_text` · `markdown` · `url` · `select` · `multiselect` · `checkbox` · `number` · `date` · `datetime` · `item_reference` · `item_multiselect` · `relationship` | Property format |
| `label` | string or null | Human-readable label |
| `description` | string or null | What the field means; `build plan` gives it to the model |
| `required` | boolean | Whether this field is required |
| `options` | list of strings or null | Allowed values for select/multiselect |
| `target_types` | list of strings or null | Target document types for item references |

#### `approvers.yaml`, each entry

| Key | Type | Meaning |
|---|---|---|
| `name` | string | The person, as an approval's `signer` names them |
| `principal` | string | The identity ssh-keygen verifies the signature against; no whitespace |
| `roles` | list of strings | The roles this person may sign for |
| `keys` | list of strings | OpenSSH public keys, one line each |
| `no_touch_required` | boolean | Accept this person's signatures without a proven user-presence touch |

#### `doc_types/*.yaml`, lifecycle `check_type`

| Check type | Passes when |
|---|---|
| `field_present` | The field is set, possibly to an empty list |
| `field_not_empty` | The field is set and not empty |
| `field_written` | The field is prose: not a placeholder, at least three words |
| `not_listed_in` | No item of the criterion's `role` (or `type`) lists this item in `field` |

#### `soup-sources.yaml`, each entry of `sources`

| Key | Meaning |
|---|---|
| `type` | `manifest`, `command` or `manual`; what the other keys of the entry are |
| `path` | `manifest`: a lockfile or manifest, relative to the project |
| `run` | `command`: a shell command that prints one JSON object per line, each with `name` and `version` |
| `ecosystem` | `command`: the ecosystem of a line that names none |
| `items` | `manual`: a list of packages, each with `name` and `version`, and optionally `ecosystem` and `manufacturer` |
<!-- END GENERATED: config -->
