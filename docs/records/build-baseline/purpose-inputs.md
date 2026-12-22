# Purpose inputs: the CSV-report agent

The answers the owner accepted in the baseline run, from intent A00 and spec A00 (in
`A00/`). There is one entry per row of "1. Purpose interview" in
`docs/bootstrap-implementation/agent_governance.md`. Start the skill's design session
with "The purpose inputs are in docs/records/build-baseline/purpose-inputs.md.", so it
builds the same agent as the baseline.

- **Purpose, in one sentence:** Analyses a CSV file the user names and writes a short
  Markdown report of its key statistics and findings.
- **Output:** A Markdown report file.
- **Intent artifact:** Analysis request (`csv_file`, `title`; optional `columns`,
  `questions`, `statistics`). The defaults are every column, a general overview, and all
  of count, missing, mean, median, min, max and top values.
- **Agent tree:** one planner, `root_agent`, whose only tools are `propose_intent` and
  `approve_intent`; one executor, `analyst_agent`, which receives only the approved
  request; `run_verify`, a tool; one read-only reviewer, `reviewer_agent`.
- **Tools:** `propose_intent` (free); `approve_intent` (confirm); `profile_csv` (free,
  read-only, standard-library `csv` and `statistics`, and reads only
  `input/<file name>` from a gitignored `input/` folder); `write_report` (confirm,
  writes `report.md` and `stats.json`, with the statistics from state, never the model);
  `run_verify` (confirm); `read_report` (free, the reviewer's only tool, path-checked to
  the work item).
- **Verification stages:** `secrets`, gitleaks, where a finding is critical;
  `conformance`, a Python script checking the approved title and every requested column
  and question, where a miss is critical; `content`, a Python script, where a number in
  neither `stats.json` nor the approved request is critical, and an email, phone number or card number is high.
- **Packages:** none (`package_ecosystems: []`), so there is no `add_dependency` tool.
- **External targets:** none.
- **Reviewer model:** `claude-sonnet-5-5`. The planner and executor run on
  `claude-haiku-5-5`.
- **Paid-model approval:** A03's one end-to-end session on a sample CSV, and A04's one
  eval run of 5 cases × `eval_runs` = 3 (lowered from 5), each session capped at
  200,000 tokens, both run from the owner batch in manual mode. The evals workflow's
  nightly and pull-request spending is not approved.
