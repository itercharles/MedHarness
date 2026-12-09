# Summary

Describe the change concisely.

## DHF Updates

- List exact DHF item files changed
- Or state explicitly: `No DHF update required`

## Automated Validation

List the commands actually run:

- `.venv/bin/pytest dhfkit/tests/ tests/ -q -n auto`

## Manual Testing Required

Describe the manual testing still required, with concrete steps.

Example:
1. `pip install dist/*.whl`
2. `medharness init` in a temp directory
3. `medharness verify dhf` passes on what it wrote

## Remaining Risk / Follow-up

List any residual risk, known gaps, or follow-up items.
