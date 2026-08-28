# Roadmap

AI Workstation Open Source Intelligence is developed in staged release layers
so evidence quality, product simplicity, privacy and distribution can mature
independently.

## v0.3.0 released and deployed

- [x] One unified user-facing Skill: `ai-open-source-intelligence`
- [x] Nine read-only MCP data/evidence tools
- [x] Offline mock and hardened public Radar providers
- [x] Requirement selector fixed to `use_model=false`
- [x] AI Workstation server-model execution removed from the Hosted path
- [x] OAuth/Premium runtime configuration fails closed
- [x] English and Chinese contract/evaluation coverage
- [x] License-evidence, hard-constraint and snapshot boundaries
- [x] stdio and guarded Streamable HTTP MCP
- [x] Deterministic one-Skill distribution archive
- [x] Python package published to PyPI as `0.3.0`
- [x] Exact commit-addressed image published to GHCR
- [x] GitHub `v0.3.0` pre-release published
- [x] Production Hosted MCP at `https://mcp.aiworkstation.cn/mcp`
- [x] TLS, loopback-only upstream and exact deployment identity
- [x] Anonymous request/body/connection abuse controls
- [x] English and Chinese hosted-public remote smoke
- [x] Exact nine-tool discovery, annotations and real search in production

Production identity:

```text
Commit: 7b92e463a1da567afd5d1310601afdf1c6674646
Image:  sha256:ca97a9192fa0b6bdd9b62628acc48c74f7cb6b127ef88fcbacaaa6e6f5aed849
```

## Current v0.3.x stabilization work

Current production identity:

```text
Version: v0.3.3
Commit:  c2786c4e58ffd391b8424d0ad67987d7c2ffe564
Image:   sha256:cdbabe5a707e72d83529d81fb084113a91e03a948c7a39d75c6180e8075d08bd
```

- [x] Align active docs to one Skill, nine tools and deployed Hosted status
- [x] Document ChatGPT Developer mode, Codex Hosted MCP and PyPI installation
- [x] Replace the broken plugin Terms URL
- [x] Prepare the `v0.3.1` complete Plugin with bundled Hosted MCP configuration
- [x] Prepare `v0.3.2` hard-constraint revalidation, evidence-aware comparison,
  deterministic fallback discovery and stricter public probes
- [x] Prepare `v0.3.3` canonical constraint validation, preference-alternative
  preservation and stricter Skill evidence/citation discipline
- [x] Merge the complete-Plugin candidate through PR #26 at
  `6f53bb68536add061afde8ccd8ee5b7b1eb31671`
- [x] Align directory copy, starter prompts and required square Plugin assets
- [ ] Run a clean external installation of the exact `v0.3.3` candidate
- [ ] Run Wave A with three invited testers
- [x] Record the first privacy-minimized production error, latency and 429 baseline
- [x] Apply bounded Docker log rotation without changing the deployed `v0.3.0`
  image or runtime identity
- [ ] Review anonymous thresholds after real-user traffic
- [ ] Keep the production rollback snapshot/image until the observation window closes

## External Alpha

- [ ] Ten testers complete two sessions
- [ ] At least five testers return for a second week
- [ ] At least one Chinese and one English scenario complete across the cohort
- [ ] No write action or third-party repository execution
- [ ] No unsupported verified fact or unsafe license inference
- [ ] No near match presented as a full match
- [ ] Critical/High findings fixed or explicitly blocking the next release

## Public plugin distribution

- [x] Apache-2.0 repository and public support/security policies
- [x] One-Skill submission pack with five positive and three-plus negative cases
- [x] Production Universal MCP URL and accurate tool annotations
- [x] Public website, Radar, support, privacy and working Terms URLs
- [ ] Final logo and social-preview assets
- [ ] Publisher/developer identity verification
- [ ] Apps Management write access for the submitting organization
- [ ] Publisher sign-off on service-specific privacy/retention and policy attestations
- [ ] Clean combined Skill + MCP install acceptance
- [ ] Portal domain challenge and MCP scan
- [ ] Platform submission, review and staged rollout

## Operations after directory submission

- [ ] Monitor errors, latency, 429s, restarts and Radar upstream failures
- [ ] Maintain an explicit deployment and rollback owner
- [ ] Publish incident/support status updates when user impact is material
- [ ] Use real activation and return-use metrics instead of GitHub stars alone

The initial validation-traffic baseline is recorded in
[`docs/production-monitoring-baseline.md`](docs/production-monitoring-baseline.md).
It is not a substitute for real-user observation or a named incident owner.

## Future product expansion

Future work should be driven by real usage rather than feature count:

- saved research and alerts;
- evidence freshness and project-change views;
- report export and team workspaces;
- better cache efficiency and adaptive abuse controls;
- enterprise evaluation/report packs.

## Future member/server-model capability — separate version only

The current product has no server-model/Premium route. Any later member-linked
server inference must ship as a new reviewed version with explicit disclosure,
secure member linking, existing AI Workstation quota accounting, privacy/cost
review and a fresh candidate/evidence/deployment chain.

Write-capable tools, third-party repository execution and a hidden
OAuth/Premium switch remain outside the current product boundary.
