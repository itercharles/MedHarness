
## Before you stop: an independent design review

Run from `--prompt`, nothing reviews your design after you. Once `verify dhf` and
`medharness --dhf {{dhf}} verify impact --cr {{cr_id}}` are clean, have it reviewed by an
agent that did not write it: start a fresh subagent and have it run and follow

    medharness --dhf {{dhf}} build plan --cr {{cr_id}} --review --prompt

It writes `docs/reviews/{{cr_id}}-Design-Review.md`. When the verdict is Needs Revision,
fix each issue it lists with `medharness item update`, run the checks again, and start a
new subagent for the review, at most twice more. If the last review still says Needs
Revision and you fix what it lists, record that under `## Author's resolution` at the end of
the review file, one line per issue; never edit the reviewer's verdict or issues. Then stop
and show the design and the review. An agent that cannot start a subagent runs the review itself and says so.
