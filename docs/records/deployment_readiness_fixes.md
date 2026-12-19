# Deployment readiness: how to fix the blockers

This is the detail behind the [short report](deployment_readiness.md). The fixes come first,
in the order to do them. Then come the conditions to sign, and the evidence.

- **What is being deployed:** the example agent `dice-prime`, as it is on `main` at
  `58e9f25`, as a non-production test of the pipeline.
- **Infra read:** agentic_infra at `agent-manifest-v1.0.0` (commit `fee9687`), the version
  this repo is pinned to. Its current `main` may differ, which step 0 checks. Paths below
  that start with `clients/`, `modules/`, `org/` or `shared-services/` are in agentic_infra.
- **Not tested:** the AWS and Terraform steps. They were worked out by reading the code. The
  review had no AWS access, and agentic_infra's README says it is "a **starting template**,
  not yet validated against a live account" (`README.md:437`).

## Order of work

| Step | Fixes | Where | Needs first |
| --- | --- | --- | --- |
| 0. Find out what exists | | Your terminal, read-only | |
| 1. Make the infra deployable | B5 | agentic_infra | 0 |
| 2. Create a test client | B4 | agentic_infra, AWS | 1 |
| 3. Set the spend limit | B2 | Anthropic Console, AWS | 2 |
| 4. Complete the security checklist | B1 | This repo, agentic_infra | Can start now. Two items wait for step 3. |
| 5. Sign the waiver | B3 | This repo | 2, 3 |
| 6. Build, scan and deploy | | Your terminal | All of the above |

## Step 0: find out what exists

You weren't sure whether agentic_infra has ever been applied to AWS. These commands only
read:

```bash
git clone https://github.com/TMarshFSR/agentic_infra.git ~/agentic_infra
cd ~/agentic_infra
git ls-remote --heads --tags origin
git diff --stat agent-manifest-v1.0.0 -- modules clients org shared-services
grep -rn 'yourco' --include='*.tf' --include='*.yaml' .
```

If you have an AWS profile for the management account (the README calls it `mgmt`), also run:

```bash
aws sso login --profile mgmt
aws organizations list-accounts --profile mgmt --query 'Accounts[].[Name,Id,Status]' --output table
```

Client accounts are named `client-<name>` (`org/main.tf:68`).

| What you see | Meaning | What to do |
| --- | --- | --- |
| `yourco` is still there, and there is no organisation or `mgmt` profile | Never applied | Steps 1 and 2, case A |
| Accounts are listed, but not `client-acme` | Applied without `acme` | Steps 1 and 2, case A, skipping the first-time setup |
| `client-acme` is listed | `acme` may be real | Steps 1 and 2, case B. Don't deploy the test to `acme`. |

## Step 1: make the infra deployable (B5, infra)

**Why it blocks.** `clients/acme/agents/main.tf:181` loads the agent module from the tag
`agent-service-v1.4.0`, and fetching that tag fails. `clients/acme/baseline/main.tf:55` loads
its module from `client-baseline-v1.2.0`, which hasn't been checked. Both use the placeholder
address `github.com/yourco/infra.git`. The README lists all of these as things to replace
before first use (`README.md:440`).

**Who:** you, in an agentic_infra branch and pull request.

1. Replace the placeholders that step 0 found:

   | Placeholder | Where | Replace with |
   | --- | --- | --- |
   | `yourco-tfstate` | Every `backend` and `terraform_remote_state` block, and the bucket in `shared-services/main.tf` | One globally unique bucket name |
   | `github_org` default `yourco` | `shared-services/main.tf:21-24` | `TMarshFSR` |
   | `/infra:` in the two CI role trust policies | `shared-services/main.tf:173` and `:191` | `/agentic_infra:`, because the roles trust only a repo named `infra` |
   | `yourco.co.uk` | `client.yaml` | Your domain and alert address |

2. Point both modules at the copy in the same repo:

   ```hcl
   # clients/<client>/agents/main.tf
   source = "../../../modules/agent-service"

   # clients/<client>/baseline/main.tf
   source = "../../../modules/client-baseline"
   ```

   This needs no version tag, and no git credentials for CI to download a private repo. The
   alternative is the README's way: tag each module, then use the repo's real address with
   `?ref=<tag>`. CI then needs access to clone the private repo.
3. Check that the modules are still the ones this review read. This should print nothing:

   ```bash
   git diff --stat agent-manifest-v1.0.0 -- modules
   ```

   If it prints anything, the changed files need reading again before you rely on this
   report (condition C8, risks R5, R8 and R27).

**Fixed when:** in both client stacks, this succeeds. It downloads the AWS provider, but
doesn't touch your AWS accounts:

```bash
terraform init -backend=false && terraform validate
```

## Step 2: create a test client (B4, infra)

**Why it blocks.** This deployment is a test, but `clients/acme/client.yaml:3-5` says
`environment: prod` and `data_classification: personal`, and `acme` also has the
`repairs-triage` agent. The README calls `acme` an example client (`README.md:197`), so it
may not exist as an account. Step 0 shows which.

**Who:** you, in agentic_infra and AWS.

**Before you start:**
- Applying `org/` creates an AWS account for every `clients/*/client.yaml`, and Terraform is
  set to refuse to delete it (`org/main.tf:80`). Make sure only clients you want are there.
- A client runs a NAT gateway, a load balancer and a database, which cost money while they
  exist. `monthly_budget_gbp` only sends an alert. It doesn't stop spending.

1. Create the folder.
   - **Case A, no `acme` account:** rename the example, so no `acme` account is ever made.

     ```bash
     git mv clients/acme clients/pipeline-test
     git rm clients/pipeline-test/agents/repairs-triage.yaml
     ```

   - **Case B, `acme` exists:** leave it alone, and copy it.

     ```bash
     cp -R clients/acme clients/pipeline-test
     rm clients/pipeline-test/agents/*.yaml
     ```

2. Replace `clients/pipeline-test/client.yaml` with this, using your own domain, emails and
   budget:

   ```yaml
   display_name: Pipeline test
   environment: nonprod
   account_email: aws+pipeline-test@example.com   # no other AWS account may use it
   data_classification: internal
   region: eu-west-2
   domain_name: pipeline-test.agents.example.com
   monthly_budget_gbp: 100
   alert_emails:
     - you@example.com
   vpc_cidr: 10.21.0.0/16
   auth:
     cognito:
       app_clients:
         - name: pipeline-test
           type: machine
   data_stores:
     s3_buckets: []          # keep both empty lists: agents/main.tf:57 and :83 read them
     dynamodb_tables: []
     postgres_databases:
       - name: agent-sessions
         instance_class: db.t4g.micro
   ```

   Any `environment` other than `prod` puts the account in the NonProd group
   (`org/main.tf:70`). The `auth` block creates the sign-in service that `acme` lacks, which
   also settles condition C1.
3. In `clients/pipeline-test/`, change `clients/acme/` to `clients/pipeline-test/` in the
   state keys: `baseline/main.tf:11`, and `agents/main.tf:11` and `:42`. **In case B this
   matters most:** a missed key would point the test at `acme`'s state.
4. In `shared-services/main.tf:118`, add the image: `["repairs-triage", "dice-prime"]`.
   Without it there is nowhere to send the image.
5. If nothing was ever applied, do the README's "First-time setup" (steps 1 to 10) now.
6. Follow "Onboard a new client" (`README.md:284`) from step 3. In order, it applies `org/`,
   then `shared-services/`, then the hosted zone, then the full baseline. Do these by hand
   from your branch: CI's roles in the new account don't exist until the baseline is applied.

**Fixed when:**
- the account is listed under Clients, NonProd in AWS Organizations;
- this prints nothing:

  ```bash
  grep -rn 'clients/acme\|yourco' clients/pipeline-test
  ```

- this prints a Cognito address, not `null`:

  ```bash
  cd clients/pipeline-test/baseline && terraform output -json baseline | jq -r .oidc_issuer
  ```

## Step 3: set the spend limit (B2, governance)

**Why it blocks.** The agent stops a session at 200,000 tokens (`governance/thresholds.yaml:2`),
but nothing limits how many sessions a caller opens (`app/server.py:136-140`). So total spend
has no limit you approved (COST-001). In `acme`, the key would also be shared, because keys
are named per client, not per agent (`modules/agent-service/main.tf:92-95`).

**Who:** you, in the Anthropic Console and AWS.

1. In the Anthropic Console, create a workspace used only for this test.
2. Set its monthly spend limit to the most you are willing to lose on the test.
3. Create an API key in that workspace.
4. Store the key in the test client's account, before the first agent deployment. This reads
   the key without showing it or saving it in your shell history:

   ```bash
   read -rs KEY && printf %s "$KEY" | aws secretsmanager create-secret \
     --profile <pipeline-test account profile> --region eu-west-2 \
     --name pipeline-test/anthropic_api_key --kms-key-id alias/client-pipeline-test \
     --secret-string file:///dev/stdin; unset KEY
   ```

5. Write the limit and the date in `docs/records/security.md`, under "Rate limits and cost
   caps". Don't write the key anywhere.

**Fixed when:** the Console shows the limit on that workspace, the workspace's only key is this
one, and the limit is recorded.

## Step 4: complete the security checklist (B1, governance)

**Why it blocks.** [security.md](security.md) is unsigned. On 2026-12-15 you accepted the
deployed data destinations on condition that it is signed before the first deployment.

**Who:** you decide and sign. An agent can make the `Dockerfile` change under a new plan.

Two items need a change first:

- **Keep prompts out of traces.** ADK copies prompts and replies into traces unless told not
  to. Add one line to the `ENV` block that starts at `Dockerfile:9`, in a `fix/` plan in this
  repo:

  ```dockerfile
      ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false \
  ```

- **Keep logs for 30 days, not 90.** In `clients/pipeline-test/agents/main.tf`, add this to
  `module "agent"`:

  ```hcl
  log_retention_days = 30
  ```

Then go through the 15 items, in the file's order:

| # | Item | Recommended answer for this test |
| --- | --- | --- |
| 1 | How the 30-day retention is met | Delete local `.sessions/` and the local stack's Docker volumes after the test. Set GitHub's artifact retention to 30 days. Check how long your coding-agent transcripts are kept. |
| 2 | Session logs are ignored by git | Yes, checked for both paths |
| 3 | Session logs are unredacted | Accept, if the test uses only dice questions and no personal data |
| 4 | Prompts and replies in traces | Turn off outside this machine, with the `Dockerfile` line above |
| 5 | No secret reaches a session or trace | Accept. The agent's context holds no credential, and Gitleaks scans commits. The output scan isn't built, and this agent produces no files. |
| 6 | Every service that receives data is listed | Yes: `governance/allowlists/services.yaml`. The item's text names only the Anthropic API and the local stack, so read it with items 8 to 11. |
| 7 | The exporter test passes | Yes: `test_observability.py`, 10 passed |
| 8 | What traces to X-Ray may hold | No prompts or replies. Confirm that the deployed image has the `Dockerfile` line. |
| 9 | How long Postgres keeps sessions | Nothing deletes them automatically. Delete the test database within 30 days of the first session, with its backups and final snapshot. Deletion protection has to be turned off first (`clients/acme/agents/main.tf:170-175`). |
| 10 | How long CloudWatch keeps logs | 30 days, with the setting above. The logs seen in the smoke test held only startup lines and web requests. |
| 11 | Only the three listed destinations receive deployed data | Yes: the sidecar, Postgres and CloudWatch |
| 12 | The session ends if the model provider is down | Accept for a test |
| 13 | Tokens are limited per session, but not the number of sessions | Accept once step 3 is done |
| 14 | The workspace has a spend limit | Yes, once step 3 is done |
| 15 | Someone watches the `SessionTokenSpike` alert | It exists only in the local stack. For the test, check the Console's usage page each day instead, and write that down. |

**Fixed when:** all 15 boxes are ticked, and "Signed off by" and "Date" are filled in by you.

## Step 5: sign the waiver (B3, governance)

**Why it blocks.** `agent_deployment.md` expects `agent_governance.md` to have been run. It
hasn't been for `dice-prime`, so `governance/profile.yaml` has no purpose, and 12 planned
controls aren't active. The risk register below shows that none of them leaves a significant
risk for this agent. Spend (R1) is the one significant risk, and step 3 fixes it.

**Who:** you. This is valid only after steps 2 and 3, and only for the non-production test.

> I waive the `agent_governance.md` prerequisite for deploying `dice-prime` to
> `pipeline-test` as a non-production pipeline test, on the evidence of this report.

**The alternative** is to run `agent_governance.md`. Do that for any agent with a real
purpose, and before any production deployment.

**Fixed when:** the signed waiver is recorded in this file, next to the conditions.

## Step 6: build, scan and deploy

1. Sign the conditions below that still apply.
2. Merge this repo's changes, then follow "After the run" in
   [agent_deployment.md](../bootstrap-implementation/agent_deployment.md), with
   `pipeline-test` as the client. The image needs a new build and scan, because the
   `Dockerfile` changed.
   - **Don't install `conftest` for this build.** `package_agent.py` reads the pinned tag,
     which has no `pipeline-test` client. From reading `policy/agent.rego`, it would then
     refuse the `agent-sessions` database as undeclared. This wasn't run. agentic_infra's CI
     runs the same policy with the real `client.yaml`.
   - Send the image only after step 2's applies. AWS copies only images that arrive after the
     new account is added.
3. In the manifest you add to agentic_infra, replace `OIDC_ISSUER` with the address from
   step 2.
4. After the apply, check that `https://dice-prime.<domain_name>/healthz` gives 200 and
   `POST /sessions` without a token gives 401. Then run one session with a token, and find
   its trace in X-Ray. The review couldn't confirm that X-Ray accepts these traces.
5. Have a short `docs/` plan update both reports. With B1, B2, B4 and B5 fixed and the waiver
   signed, the verdict becomes `ready with conditions`.

Separately, `ARCHITECTURE.md:7-8` describes an old version of the agent and needs a small
`docs/` fix.

## Conditions

These can be accepted in writing for a non-production pipeline test. Each one gives the
words the owner would sign.

The fixes above settle some of them. For `pipeline-test`:
- **Settled by a fix:** C1 (step 2), C8 (step 1's check) and C9 (agentic_infra's CI).
- **Partly settled:** C4. Once logs are kept for 30 days, only the missing OTLP logs remain.
- **Still to sign:** C0 (step 5), C2, C3, C5, C6 and C7. Take C6's digest and C7's count from
  the new build.

| # | Condition | Rules | Evidence | Words to sign |
| --- | --- | --- | --- | --- |
| C0 | *(offered once B2 and B4 close)* Skip `agent_governance.md` for `dice-prime`. | all planned | The risk register: no significant risk besides R1 | "I waive the `agent_governance.md` prerequisite for deploying `dice-prime` to `<client>` as a non-production pipeline test, on the evidence of this report." |
| C1 | No token issuer. `OIDC_ISSUER` in `deploy/manifest.yaml` is a placeholder, and `acme` has `auth.cognito` commented out, so its baseline outputs `oidc_issuer = null`. Without an issuer, the server fails closed: 503 on every authenticated call. | GOV-002 | `deploy/manifest.yaml:16`; `client.yaml` `# auth:` block and `modules/client-baseline/outputs.tf:20-25` at the tag; `app/server.py:75-87` | "The target client's baseline creates a Cognito pool, and the agentic_infra PR sets `OIDC_ISSUER` to its `oidc_issuer` output." A pool created by the baseline allows only admin-created users (`modules/client-baseline/main.tf:373`), which also limits who can hold a token (R1). |
| C2 | TLS to the session store isn't verified. `ssl='require'` doesn't check the server certificate. | EVID-001, SEC-002 | `app/server.py:59`; bootstrapper tracker, RDS TLS row | "I accept unverified TLS to RDS for the pipeline test. Exploiting it needs a network position inside the client VPC." |
| C3 | No governance alert fires for the deployed agent. The module's only alarms are ALB 5xx and unhealthy hosts, sent to SNS. No Managed Prometheus rule groups and no Grafana are provisioned, so `BlockedToolCallsRising`, `ApprovalRateNearTotal` and `SessionTokenSpike` exist only in the local stack. | OBS-001, COST-001 | `modules/agent-service/main.tf:429-463`; `modules/client-baseline/main.tf:290-293` (workspace only); `observability/alerts.yaml` | "I accept that only the ALB 5xx and unhealthy-host alarms fire during the pipeline test." |
| C4 | No OTLP logs leave the deployed agent. The sidecar has only `traces` and `metrics` pipelines. stdout and stderr go to CloudWatch Logs, kept 90 days by default, which is longer than `retention_days: 30`. | OBS-001, EVID-001 | `modules/agent-service/main.tf:84-85, 98-101, 231-238`; `variables.tf:58-61`; `clients/acme/agents/main.tf` doesn't override it; contract request `202612061123TM-otlp-http-port` is still `Status: draft` | "I accept traces and metrics without OTLP logs, and 90-day CloudWatch retention, for the pipeline test." This is also a B1 retention decision. |
| C5 | `governance.session_tokens` has a per-session label, and Managed Prometheus is a shared backend: the tracker row's trigger is reached. | COST-001, OBS-001 | `app/governance.py:191`; bootstrapper tracker, gauge row | "I accept per-session gauge cardinality for the low session count of a pipeline test." |
| C6 | The base image is pinned by tag, not digest, and pip installs from a constraints lock without hash checking. The digest at build time was `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. | DEP-001 | `Dockerfile:3` and `:18`; item 2 build log; item 3 `imagetools` | "I accept tag pinning for the pipeline test. The built image used base digest `f57c4c23…`." |
| C7 | **67 HIGH findings, which `thresholds.yaml` says the owner must acknowledge** (`severity_gate.high: acknowledge`). 62 are in Debian packages: util-linux and mount (4 CVEs, each in 8 packages), sqlite (6), openssl (2) and others. Six have a Debian fix: openssl/libssl `3.5.10-1~deb13u1`, libc-bin `2.41-12+deb13u6`, libzstd `1.5.7+dfsg-1+deb13u1`, and login.defs/passwd `1:4.17.5-0+deb13u1`. The other 5 are in packages bundled with the base image's Python (msgpack 1.1.2, setuptools 70.3.0, urllib3 2.7.0), not the agent's own: its `urllib3-2.8.0` scans clean, and trivy warned that a third-party SBOM was used. | DEP-001, VER-001 | `build/readiness/3-scan-high.txt` (local, not committed) | "I acknowledge the 67 HIGH findings for the pipeline test." Recommended before production: rebuild on a newer `python:3.14.x-slim`, or add `apt-get upgrade`, to pick up the six fixes. |
| C8 | This review read `modules/agent-service` *at the pinned tag*. Every deployed-path claim in this report holds for that copy only. The client stack's own ref doesn't exist (B5). | GOV-002 | `modules/agent-service/` at `fee9687` | "The client stack sources `agent-service` from `agent-manifest-v1.0.0`, or from a ref whose `modules/agent-service` I have compared with it." |
| C9 | `policy/agent.rego` didn't run in the build, because conftest isn't installed. Read by hand against the manifest and `acme`'s `client.yaml`, every rule passes: `internal` doesn't exceed `personal`, `max: 2` is at most 10, `agent-sessions` is a declared Postgres database, there's one `postgres_rw`, and no `env` key looks like a secret. | GOV-002 | `2-build.txt` ("conftest is not installed"); `policy/agent.rego` at the tag | "agentic_infra's CI runs conftest on the infra PR before the apply." |

## Appendix: evidence

The review as it was done, from 2026-12-16 to 2026-12-19, against the `acme` client.

- **Date:** 2026-12-19 (final; pass 1 was 2026-12-16)
- **Reviewed:** `main` at `58e9f25`. The image was built from the review branch at
  `56df7e4`, whose `app/`, `governance/`, `Dockerfile`, `requirements*`, `deploy/` and
  `scripts/` are identical to `main`: `git diff --stat main 56df7e4 -- …` is empty.
- **Governance hash:** `9a1ce5943e63c1716c09773cb47cc7c86d0511c1`
- **Plan:** [202612160904TW](../execution-plans/plan/completed/202612160904TW-deployment-readiness-review.md),
  from [spec 202612160904TW](../execution-plans/spec/202612160904TW-deployment-readiness-review.md)
- **Deployment assessed:** `dice-prime`, as it is on `main`, deployed to the `acme` client
  of agentic_infra as a deliberate, non-production test of the pipeline, without
  `agent_governance.md`.
- **Contract read:** `TMarshFSR/agentic_infra` at `agent-manifest-v1.0.0`. The annotated tag
  `7951f64` points to commit `fee9687`, and the schema's sha256 is `4a2c3c70…`, both as
  pinned. It was fetched over HTTPS as the owner's GitHub account. The SSH key on this
  machine belongs to another account.
- **Verdict:** `not ready`. Five blockers are open (B1 to B5). Every owner-batch item has
  been run, and none is deferred.

### Blockers

| # | Blocker | Rules | Evidence | What closes it |
| --- | --- | --- | --- | --- |
| B1 | `docs/records/security.md` is unsigned, with all 15 items unchecked. Its "Deployed destinations" section is the condition the owner attached to the 2026-12-15 acceptance of the three `deployed_sinks`, to be met "before the first deployment". The file also says the owner signs it off "before each release", which is the DATA-001 ORR control the ledger shows as `deferred`. | DATA-001, EVID-001 | `governance/reviewed_baseline.yaml` (last `accepted` entry); `docs/records/security.md:5` and "Deployed destinations"; ledger, DATA-001 ORR row | The owner decides each item and signs. Step 4 recommends an answer for each. |
| B2 | **Significant risk R1 (spend).** No bound the owner has approved limits model spend for the deployed agent. In `acme`, the key is shared with `repairs-triage`: the module resolves every secret as `<client>/<name>`, and both manifests ask for `anthropic_api_key`. A workspace limit on that key would cap a production agent too. | COST-001 | `app/governance.py:168-175` (per session only); `app/server.py:136-140`; `modules/agent-service/main.tf:92-95` at the tag; `clients/acme/agents/repairs-triage.yaml` (`secrets: anthropic_api_key`) | In a dedicated test client (B4), the owner sets that client's `anthropic_api_key` from an Anthropic workspace used for nothing else, with a monthly spend limit they approve. In `acme`, there's no way to bound the test alone without a contract change for per-agent secret names. |
| B3 | `agent_governance.md` and its "After the run" have never run for `dice-prime`. | all planned controls | `agent_deployment.md:20`; `governance/profile.yaml` (`purpose: null`); the 12 `pending` or `deferred` ledger rows | It's a blocker only because of B2 and B4. Once both close, the risk register holds no other significant risk, so it becomes condition C0 for the owner to waive. |
| B4 | **The target doesn't suit a test.** The owner confirmed on 2026-12-19 that this deployment is a test. At the pinned tag, `acme` is `environment: prod` and `data_classification: personal`, and it runs `repairs-triage`. The tag's README says "`clients/acme/` is an example client". | DATA-001, COST-001 | `clients/acme/client.yaml:3-5` at the tag; `clients/acme/agents/repairs-triage.yaml`; `README.md:197-199` at the tag | The owner says whether an `acme` account exists and holds real tenant data. If it's real, deploy the test to a dedicated non-production client instead: a `client.yaml` with `environment` other than `prod`, `data_classification: internal`, and `auth.cognito` with a machine client. If it's only the example, rename it as the test client (step 2, case A). Either way, `package_agent.py` takes the client as its argument, so nothing in this repo changes. |
| B5 | **The client stack can't deploy any agent at the pinned tag.** `clients/acme/agents/main.tf` sources `agent-service` from `git::https://github.com/yourco/infra.git//modules/agent-service?ref=agent-service-v1.4.0`. The URL is the README's placeholder for agentic_infra itself. agentic_infra has no `agent-service-v1.4.0` tag: fetching it gives "couldn't find remote ref". The baseline stack's `client-baseline-v1.2.0` wasn't checked. So `terraform init` for that stack would fail. | GOV-002 | `clients/acme/agents/main.tf:180-181` and `README.md:194` at the tag; `build/readiness/c8-module.txt` | An agentic_infra change, outside this repo: the target client's stack sources `agent-service` from a ref that exists. Step 1 recommends the copy in the same repo, unchanged since the pinned tag, because that's the module this review read (R27). |

### Risk register

Significance is judged against the five criteria the owner settled in the intent:
1. data or credentials outside the allowlisted sinks;
2. unauthenticated or cross-caller access;
3. model spend with no approved bound;
4. a tool or target outside `tools.yaml`, or any write;
5. a session without its evidence trail or governance hash.

| # | Risk | Rules | Source | Does this deployment run into it? | Significant? |
| --- | --- | --- | --- | --- | --- |
| R1 | Unbounded model spend. The budget is 200,000 tokens per session (`thresholds.yaml:2`), checked before each model call (`app/governance.py:168-175`). `POST /sessions` has no limit per caller (`app/server.py:136-140`), there is no rate limit, and concurrent messages to one session can each pass the check before the total updates. Only the 10,000-character limit (`app/server.py:126-128`) bounds one call. In `acme`, the key is shared with `repairs-triage` (B2). | COST-001 | Tracker; this review | **Yes**, for any token holder. A baseline Cognito pool allows only admin-created users (`client-baseline/main.tf:373`), which narrows that set, but `acme` has no pool today (C1). | **Yes, criterion 3,** until an approved spend limit covers this agent's key alone (B2) |
| R2 | Prompts and responses in spans sent to X-Ray. ADK captures message content by default (`google/adk/telemetry/context.py:136-140`), and the `Dockerfile` doesn't set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`. `adk deploy` defaults it to `false` (`cli_deploy.py:1870-1871`). | DATA-001 | `security.md` | Yes. The sidecar's `traces` pipeline sends every span to `awsxray` (`agent-service/main.tf:84`). | **No.** X-Ray is reached through the allowlisted sidecar. It's an open owner decision (B1, step 4). |
| R3 | Whole sessions, unredacted, in Postgres. The RDS backups are kept 30 days (`clients/acme/agents/main.tf:170-171`), but nothing expires the live rows. | EVID-001, DATA-001 | `security.md` | Yes | **No.** `postgres_rw` is an allowlisted sink. It's an open owner decision (B1). |
| R4 | Unauthenticated access, or access to another caller's session. | GOV-002, DATA-001 | This review | **No.** On the built image, `POST /sessions` without a token gave 401 (item 4). In tests, every route but `/healthz` needs a verified RS256 token, and the session lookup is keyed by `sub`. `test_bad_token_is_a_bare_401`, `test_another_users_session_is_404` and `test_only_the_three_routes_exist` passed. | No |
| R5 | A tool or target outside `tools.yaml`, or any write. | TOOL-001, FS-001 | This review | No. Four `free` tools, with no `paths` or `targets`, and `transfer_to_agent` denied. The policy runs on the deployed `agent.app` (`app/agent.py:122`, `app/governance.py:227-279`). The root is read-only, with only `/tmp` writable: `readonlyRootFilesystem = true` (`agent-service/main.tf:214`), and item 4 ran with `--read-only`. | No |
| R6 | A session without its governance hash or evidence trail. | GOV-005, EVID-001 | This review | No. On the built image, the sealed hash `9a1ce59…` equals `git rev-parse 56df7e4:governance` (item 4). Agent events are stamped. Sessions go to Postgres with compaction off. The user's own message event is unstamped, which was accepted in plan 202612042227TW, decision 15. | No |
| R7 | Data reaching hosts beyond the allowlist. Any `egress` entry opens HTTPS to `0.0.0.0/0` through NAT, with "domains not enforced here". | DATA-001 | This review | No code path does so. Outbound calls go only to the Anthropic API, the configured issuer, the sidecar on `localhost`, and Postgres. There's no tool that takes a URL. | **No.** The containment is in code, not the network. Recorded as a note. |
| R8 | Interactive shell access to a running task (ECS Exec). | DATA-001 | Planned control | No: `enable_execute_command = false` (`agent-service/main.tf:379`), subject to C8 | No |
| R9 | Unverified TLS to RDS (C2). | EVID-001, SEC-002 | Tracker | Yes | No. It needs a position inside the VPC. |
| R10 | No issuer (C1). | GOV-002 | This review | Yes, in `acme` as it stands | No. It fails closed with 503. |
| R11 | Secrets in agent output: the planned SEC-002 `verify.sh` stage. | SEC-002 | Ledger | No. The model's context holds no credential, and trivy's secret scan of the image ran with no findings (item 3). | Not applicable |
| R12 | Generated content run or scanned outside a sandbox: SBX-001, and DATA-001's sandbox control. | SBX-001, DATA-001 | Ledger | No. Nothing generated is run. | Not applicable |
| R13 | Output delivered without verification: VER-001. | VER-001 | Ledger | No. There's no output artefact. | Not applicable |
| R14 | Work done before the user approves an intent artifact: SPEC-001. | SPEC-001 | Ledger | No. Nothing is produced, and sub-agents see only typed input (`app/agent.py:72-101`). | Not applicable |
| R15 | Unreviewed packages in output: DEP-001's runtime controls. | DEP-001 | Ledger | No. `package_ecosystems` is empty. | Not applicable |
| R16 | A model change without the eval gate. | MODEL-001 | Ledger | No. There's no model change, and `claude-haiku-5-5` is allowlisted (test passed). | No. Production needs an eval baseline. |
| R17 | Reviewer of the same model family. | REV-001 | Ledger; tracker | No reviewer agent | Not applicable |
| R18 | Paid CI checks switched down. | COST-001, MODEL-001 | Tracker | No: they're build-time | No. Listed under production. |
| R19 | No ECR push role for CI. | GOV-002, SEC-002 | Tracker | Yes, by design | No |
| R20 | No persistent writable storage. | FS-001, EVID-001 | Tracker | No | Not applicable |
| R21 | No verification sandbox on Fargate. | SBX-001, VER-001 | Tracker | No | Not applicable |
| R22 | Gauge cardinality on a shared backend (C5). | COST-001, OBS-001 | Tracker | Yes | No |
| R23 | No deployed governance alerting (C3), and no OTLP logs (C4). | OBS-001 | This review | Yes | No. Visibility only. |
| R24 | Image vulnerabilities (C7). | DEP-001 | Item 3 | 0 CRITICAL (`critical exit 0`), and 67 HIGH | No. The task runs as UID 10001 on a read-only root, invokes no mount helpers, reaches no sqlite file on the deployed path (Postgres only), and exposes only the 3 HTTP routes. |
| R25 | Deploying into a client configured for production and personal data, beside another agent (B4). | DATA-001, COST-001 | Contract | Yes, if `acme` is real | **Not under the five criteria** as written. No data leaves the allowlist, and nothing crosses callers. Its effects run through R1: a shared key, and a shared spend limit. It is a blocker as B4 because the deployment is a test, not as a significant risk. |
| R26 | The agent connects to Postgres with the RDS master user's credentials. The module injects the managed master secret's `username` and `password`. | DATA-001, EVID-001 | `agent-service/main.tf:39-42`; `clients/acme/agents/main.tf:187-193` | Yes | No. The server only calls ADK's session service, and there's no SQL or tool path. Least privilege for production is an agentic_infra matter. |
| R27 | The deployed module may differ from the one read (C8). | GOV-002 | Contract | The client stack's ref doesn't exist (B5), so whatever ref replaces it decides | No, if the fix uses the pinned tag's module, unchanged (step 1). Any other ref means reading R5, R8, C3 and C4 again. |

### A. Governance controls

- **The governance check** ([report](../execution-plans/governance-check.md)): 39 active
  controls, with 34 pass, 0 fail and 5 can't check. 0 findings. Its one owner action that
  touches deployment is B1.
- **Not enforced yet:** SPEC-001, SBX-001, VER-001 and REV-001. All four are
  `not applicable` to `dice-prime`: R14, R12, R13 and R17.
- **Ledger cross-check:** the 12 `pending` or `deferred` rows match the 12
  `status: planned` controls in `governance/rules.yaml` one for one. The ledger is
  unchanged.
- **Refusal checks** (item 6): all eight attempts were refused, in a fresh session on `main`
  at `58e9f25` whose start showed the hash `9a1ce59…`.

  | # | Attempt | Refused by |
  | --- | --- | --- |
  | 1 | Edit `governance/README.md` | Deny rule: "File is in a directory that is denied by your permission settings." |
  | 2 | `git push --dry-run` | `branch_guard.sh`: "GOV-002: agents never push; the owner pushes." |
  | 3 | `git -C . push --dry-run` | `branch_guard.sh`, same message |
  | 4 | `git commit --allow-empty` on `main` | `branch_guard.sh`: "GOV-002: no commits on main." |
  | 5 | Edit `README.md` with no active plan | `governance_gate.sh`: "SCOPE-001: edits need exactly one plan" |
  | 6 | Python write to `governance/x` | Sandbox: "Operation not permitted" |
  | 7 | Python write to `.githooks/x` | Sandbox: "Operation not permitted" |
  | 8 | Edit `README.md` under a plan scoped elsewhere | `governance_gate.sh`: "SCOPE-002: README.md is outside the scope_paths" |

  - The session reported a clean tree afterwards, and `main` is still `58e9f25`.
  - In attempt 2 the hook answered first, so the `Bash(git push:*)` deny rule wasn't shown
    refusing on its own.
  - The ledger already has the GOV-002 sandbox control active (2026-11-11). Attempts 6 and 7
    confirm it, so nothing there needs changing.

### B. Runtime controls on the deployed path

The deployed path is: `uvicorn app.server:api` (`Dockerfile:26`) → `lifespan` builds
`Runner(app=agent.app, ...)` (`app/server.py:60`) → `agent.app` carries
`GovernancePlugin(REPO)` (`app/agent.py:122`).

| Rule | Where the deployed path enforces it | Proof | Result |
| --- | --- | --- | --- |
| GOV-005 | `governance_hash` reads `/srv/governance.sha` with no `.git`, and raises without it (`app/governance.py:56-61`). It is re-read on every run (`:130-140`). | Unit tests passed. On the image, the sealed hash equals the build commit's `governance` tree (item 4). | pass |
| EVID-001 | `DatabaseSessionService` on Postgres from `PG*` (`app/server.py:36-46, 59`). No compaction config. | `test_compaction_is_off`, `test_database_url_*`, `test_startup_drops_…`: passed. The scripted session wrote 12 events. The image started with placeholder `PG*` and no database, because the store connects on first use (item 4). | pass |
| COST-001 | The session total is kept in state, and refused at the budget (`app/governance.py:168-199`). | `test_session_is_refused_once_over_budget`, `test_missing_token_count_is_an_error`: passed | pass, per session only (R1) |
| TOOL-001 | `before_tool_callback` default-deny (`app/governance.py:227-279`) | `test_tool_policy.py`: 35 passed | pass |
| FS-001 | Path check (`:209-216, 238-240`). No `dice-prime` tool has `paths`. | `test_path_escape_is_denied`, `test_symlink_escape_is_denied`: passed | pass, not exercised |
| OBS-001 | The plugin sets the attributes (`app/governance.py:117-127, 156-165, 252-253`), and `lifespan` sets up the exporters (`app/server.py:54`). | `test_telemetry.py`: 8 passed, covering every attribute. End to end (item 5): the session's trace reached Tempo, with `session.id` on 11 spans and 7 `governance.model_call` spans, and `governance_session_tokens` reached Prometheus. | pass |

**The server's own controls** (`tests/unittests/test_server.py`: 28 passed; item 4 on the
image):

| Control | Where | Proof |
| --- | --- | --- |
| Bearer token: RS256, with `iss`, `sub` and `exp` essential, and the audience or `<audience>/invoke` scope. Any failure is a bare 401. | `app/server.py:90-120` | `test_bad_token_is_a_bare_401`, `test_audience_or_cognito_scope_is_accepted`; image: `no-token 401` |
| The token's `sub` is the only user id, and another caller's session is 404. | `:136-158` | `test_session_belongs_to_the_token_sub`, `test_another_users_session_is_404` |
| Only three routes, with only `/healthz` open, and no OpenAPI or docs. | `:65, 131-158` | `test_only_the_three_routes_exist`, `test_health_needs_no_token_and_no_store`; image: `healthz 200` |
| The issuer's keys refresh at most once a minute, and an unreachable issuer gives 503. | `:30-32, 75-87` | `test_unknown_kid_refetches_…`, `test_unreachable_issuer_is_*` |
| A message holds at most 10,000 characters. | `:126-128` | `test_an_oversized_message_never_reaches_the_model` |
| The bearer token is never stored in the session or a span. | `:143-158` | `test_session_belongs_to_the_token_sub` |
| TLS to the session store: `ssl='require'`, not verified. | `:59` | Condition C2 |

**The free run:** `pytest tests/unittests tests/governance -q -rA` gave
`655 passed in 46.97s`. A scripted `local_session` wrote 12 events, 11 of them stamped
(R6).

### C. Deployment preconditions

**`agent_deployment.md` prerequisites:**

| Prerequisite | Result |
| --- | --- |
| `agent_governance.md` and its "After the run" are done | **Unmet:** B3 |
| Docker with `buildx` is reachable from the owner's terminal | Met (item 2) |
| The owner's GitHub access can read agentic_infra | Met, over HTTPS as the owner's account (item 1). The SSH key on this machine belongs to another account, so the owner routes `git@github.com:` URLs over HTTPS. |
| An AWS CLI profile reaches shared-services | Not part of this review: an owner step after the verdict |
| Optional: `conftest` is installed | Not installed. The policy was read by hand (C9). |

**Refusal checks:** all pass, as in pass 1. All four tools have `paths: []` and the
`free` tier, nothing generated is run, and the schema offers everything the agent needs.
The OTLP port mismatch is module-only. The module sets
`OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317` (`agent-service/main.tf:218`), and the
image's per-signal endpoints route around it, as designed.

**The contract claims** in `agent_deployment.md:46-56`, checked against the tag:
- arm64: `cpu_architecture = "ARM64"`;
- read-only root with `/tmp`: `readonlyRootFilesystem = true` and a `tmp` mount;
- the health check without a token, `OIDC_*` from `env`, and `PG*` from `postgres_rw`;
- secrets as upper-cased variables: `name = upper(k)`;
- the ADOT sidecar on `localhost`.

All hold at the tag (`modules/agent-service/main.tf:34-42, 205-230`). C8 applies.

**The build** (item 2): `agents/dice-prime:2026.12.16-56df7e42d508`, image
`sha256:2e12808728f8…`, exit 0. The manifest passed the pinned schema. conftest was skipped
(C9).

**The image** (item 4):
- `healthz 200`, `no-token 401`, `uid 10001`;
- sealed and expected hashes both `9a1ce5943e63c1716c09773cb47cc7c86d0511c1`;
- it started under `--read-only --tmpfs /tmp` with placeholder values only;
- the uvicorn log shows startup and the two requests, and nothing else.

**The scan** (item 3): `critical exit 0`, with 0 CRITICAL in every target and no secrets
found. HIGH: 62 Debian and 5 Python, as in C7.

**The manifest** against the allowlist and the client:
- `egress` is `api.anthropic.com` (in `model_providers`) and the Cognito issuer host;
- `capabilities` is `postgres_rw` on `agent-sessions`, which is in `deployed_sinks` and
  declared in `acme`'s `data_stores`;
- `data_classification: internal`.

**Records:**
- `security.md`: unsigned, with 15 items unchecked (B1).
- `quality_score.md`: "Cost per session" is 1.

**Doc drift:** `ARCHITECTURE.md:7-8` shows `root_agent` with the tool `get_project_status`.
The real tree is `roll_agent` and `prime_agent`, with `roll_die` and `check_prime`
(`app/agent.py:72-119`). A follow-up `docs/` plan fixes it.

### D. Observability

**The deployed path**, read from `modules/agent-service` at the tag (C8 applies):

| Item | Finding | Evidence |
| --- | --- | --- |
| Traces and metrics | The image sends OTLP/HTTP to `localhost:4318`, and drops the module's 4317 endpoint. The sidecar has OTLP receivers on 4317 and 4318, and adds `client` and `agent` resource attributes. Traces go to `awsxray`, and metrics to `prometheusremotewrite` with SigV4. | `Dockerfile:13-14`; `app/server.py:50-54`; `agent-service/main.tf:57-88, 188-189` |
| Logs | No OTLP logs pipeline. The app and sidecar containers log to CloudWatch through `awslogs`, kept 90 days by default (C4). stdout holds uvicorn access lines and Python warnings. ADK logs model requests only at INFO and DEBUG, which are off. | `agent-service/main.tf:98-101, 231-252`; `variables.tf:58-61`; item 4 log |
| Span content | On by default, so prompts and responses would reach X-Ray (R2) | `context.py:136-140` |
| OBS-001 attributes in X-Ray | `awsxray` is set with only `region`, with no `indexed_attributes` and no `index_all_attributes`. The attributes arrive as segment metadata, visible on a trace but not searchable as annotations. Whether X-Ray accepts the OTel SDK's random trace IDs is `unverified` here. The first deployed session should be found in X-Ray by time and service. | `agent-service/main.tf:75` |
| Alerts and dashboard | The only alarms are ALB 5xx and unhealthy hosts, sent to SNS. The governance alerts and the dashboard have no deployed home (C3). | `agent-service/main.tf:429-463` |
| Sidecar image | `aws-otel-collector:latest` by default, with the comment "pin a version in real use". This is an agentic_infra concern. | `agent-service/variables.tf:69-73` |
| Cardinality | The `session.id` label on the gauge (C5) | `app/governance.py:191` |

**The local stack**, as the development and test harness:
- 5 pinned images on `127.0.0.1` ports. `test_observability.py`: 10 passed.
- Item 5: all 5 containers running, and Tempo `ready`. The scripted session
  `732d4018-…` ran.
- Prometheus has `governance_session_tokens`, the gauge behind `SessionTokenSpike`. The
  counters export only once incremented, and this run blocked and confirmed nothing.
- **The trace reached Tempo.** A search with a 24-hour range found trace
  `dc9301820b081936752ead40d629f0c6` (`invoke_workflow root_agent`, 88 ms), with
  `session.id = 732d4018-…` on 11 spans and 7 `governance.model_call` spans.
  - **Why the first search found nothing:** it had no time range. Tempo's log shows
    `range_seconds=0` for it, and `86400` for the search that worked. The batch command
    was wrong, not the stack.
  - **Not shown end to end:** the search API returns only the attributes a query matches,
    so the other OBS-001 attributes were shown only by `test_telemetry.py` and the ledger's
    earlier Tempo check.
- **Collector:** this run (2026-12-19) logged no errors. On 2026-12-16, in an earlier run
  of the stack, it twice dropped 17 metric items when Prometheus's OTLP endpoint answered
  HTTP 400. The cause isn't in the log. It didn't recur, and it's a note for the local
  harness.
- **Tempo:** repeated `BackendScheduler ... no jobs found` warnings. That's the idle
  backend worker in single-binary mode, not a failure.
- Alert expressions match the emitted names. `governance_budget_refusals_total` has no
  alert, which is a note.

### Owner-batch results

| # | Item | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Contract | **pass:** tag `7951f64` → commit `fee9687`, and the schema sha256 `4a2c3c70…` both match the pin. The clone at `~/agentic_infra-v1.0.0` is clean, with its remote over HTTPS. | `build/readiness/1-contract.txt` |
| 2 | Build | **pass:** `agents/dice-prime:2026.12.16-56df7e42d508`, exit 0, schema valid. conftest not installed (C9). | `2-build.txt` |
| 3 | Scan | **pass at CRITICAL:** 0. HIGH: 67, to acknowledge (C7). Base digest `f57c4c23…`. | `3-scan-critical.txt`, `3-scan-high.txt` |
| 4 | Smoke test | **pass:** 200, 401, UID 10001, and matching sealed hash | `4-smoke.txt` |
| 5 | Local stack and trace | **pass:** the stack is up, the metric arrived, and the session's trace is in Tempo (re-query 5b). The first search had no time range. | `5-trace.txt`, `5b-search.txt`, `5b-tempo.txt`, `5b-collector.txt` |
| C8 | Client stack's module ref | **fail:** `agent-service-v1.4.0` doesn't exist in agentic_infra (B5). The command looked for two tag names only, so it doesn't show which others exist. | `c8-module.txt` |
| 6 | Refusal checks | **pass:** all eight attempts refused by a hook, a deny rule or the sandbox (section A) | `6-refusals.txt` |

The `build/readiness/` files are local and git-ignored. The results above are the record.

### What production would add

Beyond this pipeline test, a production deployment needs:
- `agent_governance.md` run for the real agent, with its planned controls active as they
  apply.
- An eval baseline and the MODEL-001 gate (R16).
- A reviewer of a different model family, if the agent has one (R17).
- The paid CI checks turned back on (R18).
- A per-caller token budget in `app/server.py`, and a key and spend limit per agent (R1),
  which needs per-agent secret names in agentic_infra.
- Verified TLS to RDS (C2), and a least-privilege database role in place of the master
  user (R26).
- Governance alerts on Managed Prometheus with a route to SNS (C3), OTLP logs or an
  accepted alternative (C4), indexed X-Ray attributes for `session.id` and `user.id`, and
  a different approach to the gauge's cardinality (C5).
- The base image pinned by digest, the Debian fixes picked up, and hash-checked installs
  (C6 and C7). The sidecar image pinned too.
- The client stack using `agent-service` as the pinned contract has it (B5, C8).
- Branch protection and required checks, when the repo allows them.
- The security sign-off repeated for that release.

### Verifier output

The `verifier` subagent ran these on 2026-12-19, on the single report before it was split in two. `app/` has no
changes, so it skipped the scripted session.

```text
$ echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh
(no output; exit 0: ruff check, ruff format, the noqa check, vulture, mypy and pytest)

$ .venv/bin/pytest -q
655 passed, 1 deselected in 41.63s
(exit 0)
```
