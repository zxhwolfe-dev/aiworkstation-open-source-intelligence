# External Alpha Release Checklist

Use this checklist before inviting anyone outside the core development workflow.
A checked content-preparation box must be backed by the repository; a checked
operational box must be backed by the current candidate commit, a workflow
artifact, a real Codex acceptance report, or a named human reviewer.

The preferred machine-evidence flow is documented in [`evidence-readiness.md`](evidence-readiness.md).

## Current production/release baseline and remaining platform gate

```text
Production release: v0.3.2
Production commit: 490c8ee85cb3cd00dbd1ad9644b2e8e3bff358cd
Historical Plugin implementation milestone: PR #26 merge 6f53bb68536add061afde8ccd8ee5b7b1eb31671
Published release workflow: 33165395125
Candidate CI workflow: 33165271854
Live-contract workflow: 33165271896
Radar-browse workflow: 33165271956
Hosted MCP: https://mcp.aiworkstation.cn/mcp
Image digest: sha256:6b1d3244d0040f51c4089371e1b00bb6ef0c0418ba3792b5517fb085c4381e48
Product surface: one Skill + nine anonymous read-only data/evidence tools
```

The production identity above has fresh CI, live-contract, Radar browse, Codex
acceptance, clean-install and Hosted MCP evidence for the exact released SHA.
The previous `v0.3.1` image is the immediate rollback target and the historical
`v0.3.0` snapshot remains retained. Human final product verification and
target-platform review remain separate gates before directory submission or
broad promotion.

## Source and build identity

- [x] `main` was the release source of truth.
- [x] The working tree used for local validation was clean.
- [x] The candidate commit SHA is recorded.
- [x] Plugin and Python package versions agree.
- [x] The `v0.3.2` pre-release tag is immutable and resolves to the candidate.
- [x] Release notes describe limitations as well as features.

## Automated validation

- [x] The standard `ci` workflow succeeds on Python 3.10.
- [x] The standard `ci` workflow succeeds on Python 3.12.
- [x] The successful matrix produces `ci-evidence.json` for the same candidate commit.
- [x] `osi-validate-plugin --root .` succeeds.
- [x] The bilingual evaluation corpora pass.
- [x] In-memory MCP tests discover exactly nine tools.
- [x] All tools advertise read-only, non-destructive and idempotent hints.

## Real Codex MCP acceptance

- [x] `osi-codex-acceptance` runs from the same candidate commit.
- [x] The acceptance uses the intended live HTTP provider/origin.
- [x] Codex completes successfully in the ephemeral read-only acceptance session.
- [x] The privacy-safe ledger records at least one successful invocation for each of the nine tools.
- [x] The report SHA-256 matches the ledger file.
- [x] The candidate-bound Codex report uses the required v2 clean-worktree schema.

## Live public contract

- [x] `live-contract-validation` succeeds for the same candidate commit.
- [x] English public probe succeeds.
- [x] Chinese public probe succeeds.
- [x] English capture validates and replays.
- [x] Chinese capture validates and replays.
- [x] Artifact forbidden-key scan succeeds.
- [x] `validation-evidence.json` is present and protected-file SHA-256 checks pass.
- [x] The tested AI Workstation origin is the intended origin.
- [ ] A human reviewer inspects the sanitized artifact.
- [ ] Reviewer identity is recorded.

## Data and decision boundaries

- [ ] Every verified fact has evidence and observation time.
- [ ] Recommendations are separate from verified facts.
- [ ] Unknown fields remain explicit.
- [ ] Missing/sentinel licenses remain unknown.
- [ ] Non-standard license labels require manual review.
- [ ] Near matches never appear as full matches.
- [ ] Impossible constraints return explicit no-match.
- [ ] Mixed-snapshot comparison fails closed.
- [ ] Cross-project compatibility is not presented as verified without testing.

## Security and privacy

- [ ] Product tools remain read-only.
- [ ] No tool executes or installs third-party repository code.
- [ ] MCP instructions preserve the untrusted-content boundary.
- [ ] No real credential is required for the anonymous alpha provider path.
- [ ] Acceptance ledger contains no tool arguments, project IDs, queries, prompts, results or raw request IDs.
- [ ] Live contract artifacts contain no forbidden/private internal fields.
- [ ] `SECURITY.md`, `PRIVACY.md`, `TERMS.md`, and `SUPPORT.md` match the release scope.
- [ ] Critical/high findings are closed or explicitly block release.

## Distribution package

- [ ] Unified one-Skill plugin package validates in a clean installation.
- [ ] Package does not claim a live MCP connection when none is bundled.
- [ ] Apache-2.0 `LICENSE` is included.
- [ ] `TERMS.md`, privacy, support and security docs are included.
- [ ] English/Chinese onboarding is included.
- [ ] Included files have been reviewed for secrets/private internal data.
- [ ] Checksums are generated for distributed archives.
- [ ] Installation instructions were tested in a clean environment.

## Tester readiness

- [ ] Invited tester count and target profile are documented.
- [ ] Test window and request-volume expectations are documented.
- [ ] Testers receive `alpha-tester-guide.md`.
- [ ] Required Chinese and English scenarios are assigned.
- [ ] Feedback template and severity definitions are provided.
- [ ] Critical findings have a private escalation path.
- [ ] A person is assigned to triage feedback.

## Public plugin release preparation

- [x] Public repository license selected: Apache-2.0.
- [x] Repository privacy statement prepared.
- [x] Repository Terms prepared.
- [x] Repository Support and Security policies prepared.
- [x] English/Chinese README and Quickstart prepared.
- [x] Structured issue intake prepared.
- [x] OpenAI With-MCP submission copy and bilingual activation/routing review corpus prepared.
- [x] Unified Skill-level `agents/openai.yaml` dependency contract prepared and package-validated.
- [x] GitHub/PyPI/GHCR publishing workflows prepared.
- [x] Website, Radar, hosted Privacy and hosted Terms URLs pass a fresh unauthenticated external check.
- [ ] Publisher/developer identity verification complete on target platform.
- [ ] Final logo/social preview uploaded (reviewed candidate:
  `assets/social-preview.png`; GitHub upload is still pending).
- [ ] Cohort feedback complete and release candidate revalidated.
- [ ] Platform submission reviewed/approved.

## Hosted public MCP and platform gate

- [x] Canonical public MCP hostname and production image finalized.
- [x] Current anonymous/public-data scope explicitly requires no user authentication.
- [x] Production request, body, connection and Host/path controls delivered.
- [x] The released candidate is deployed and remote bilingual MCP validation proves its exact identity.
- [ ] Publisher signs off on service-specific privacy/terms/retention wording.
- [ ] Production error/latency/429 baseline and incident owner recorded.
- [ ] Platform connection/domain review completed.

## Release decision

The final machine gate should be generated with `osi-evidence-readiness`.

```text
PUBLISHED PRE-RELEASE; PUBLIC DIRECTORY SUBMISSION STILL PENDING
Candidate commit: 490c8ee85cb3cd00dbd1ad9644b2e8e3bff358cd
Tag: v0.3.2
CI evidence run: 33165271854
Live validation run: 33165271896
Radar browse validation run: 33165271956
Release workflow: 33165395125
Codex acceptance report: osi.codex-acceptance.v2, ok=true
Artifact reviewer: pending named human final review
Tester count: pending wider external cohort
Known limitations: Alpha; directory approval pending; public data can be stale or unavailable
```

A failed candidate-binding check, live contract, nine-tool Codex acceptance, evidence/license/security boundary, or artifact sanitization gate is always a no-go condition.
