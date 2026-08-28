# OpenAI Plugin Submission Pack

This document is maintained submission copy for the current **one-Skill + data-only Hosted MCP** product. It follows the OpenAI submission documentation rechecked on 2026-08-28. Recheck the live portal immediately before submission because fields and review requirements can change.

Current status: **prepared, not yet submitted or approved**.

The repository package bundles the unified Skill and `.mcp.json` for a
one-install Codex experience. For ChatGPT pre-submission testing, first register
the production MCP in Developer mode and generate a local `.app.json` from that
workspace's real app ID. Do not commit a fabricated or workspace-scoped app ID
to the public package. The final directory submission must use **With MCP** and
submit the production URL directly.

Official references:

- [Submit plugins](https://developers.openai.com/plugins/deploy/submission)
- [Plugin review requirements](https://developers.openai.com/plugins/deploy/app-review)
- [Build Skills](https://developers.openai.com/plugins/build/skills)
- [Build plugins](https://developers.openai.com/plugins/build/plugins)

## Product identity

**Plugin name**

AI Open Source Intelligence

**Publisher / developer**

AI Workstation

**Category**

Developer Tools

**Website**

https://aiworkstation.cn/githubai/

**AI Workstation**

https://aiworkstation.cn/

**Hosted MCP**

https://mcp.aiworkstation.cn/mcp

**Repository**

https://github.com/zxhwolfe-dev/aiworkstation-open-source-intelligence

**Support**

https://github.com/zxhwolfe-dev/aiworkstation-open-source-intelligence/blob/main/SUPPORT.md

**Privacy**

https://useaistation.com/githubai/privacy/

**Terms**

https://useaistation.com/terms/

## Account and portal prerequisites

These are account-owned gates and cannot be inferred from repository state:

- verify the exact **AI Workstation** publisher name in the OpenAI Platform;
- use a project with global data residency; the current official review page
  says EU-data-residency projects cannot submit MCP-backed plugins;
- confirm the submitter has `api.apps.write` and the reviewer/operator has
  `api.apps.read` (organization owners have both by default);
- use the real production endpoint from an external network and no placeholder
  credentials or domain-verification token;
- keep the submitted MCP origin stable after publication. An origin change
  requires a new plugin rather than an ordinary version update.

## Submission shape

Use these portal choices:

```text
Submission type: With MCP
MCP URL type: Universal
MCP URL: https://mcp.aiworkstation.cn/mcp
Authentication: No Authentication
Custom UI: none for the first public release
Contents: one uploaded Skill + scanned nine-tool MCP server
```

Because this release has no custom UI, do not upload UI screenshots. The
reviewed square logo is `assets/plugin-icon.svg`; `assets/social-preview.png`
is repository launch artwork, not a plugin UI screenshot.

Do not submit an existing integration reference. The portal must scan the
production MCP URL as a new MCP-backed plugin submission. If domain verification
is requested, place the exact portal token at the generated
`/.well-known/openai-apps-challenge` URL on the MCP host or an accepted parent
host; do not deploy a placeholder token in advance.

## Short description

One evidence-backed Skill for browsing, researching, verifying, comparing and selecting open-source AI projects and planning candidate AI stacks.

## Long description

Use one unified workflow to browse AI Open Source Radar, find projects from deployment and technical requirements, verify named-project and license evidence, compare alternatives, and plan candidate AI stacks while keeping verified facts, recommendations, unknowns and risks explicitly separated.

The host model performs reasoning and final synthesis. The companion Hosted MCP exposes nine anonymous read-only Radar data/evidence tools and does not invoke an AI Workstation server-side model.

## Localized listing copy

### English

- **Name:** AI Open Source Intelligence
- **Short:** Open-source AI research
- **Long:** Browse AI Open Source Radar, verify project and license evidence,
  compare alternatives, and plan candidate open-source AI stacks while keeping
  verified facts, recommendations, unknowns and risks separate.

### Simplified Chinese

- **名称：** AI 开源项目雷达
- **短描述：** 开源 AI 项目研究与选型
- **长描述：** 通过一个统一入口浏览 AI 开源项目雷达、按要求发现项目、核验项目与许可证证据、对比替代方案并规划候选开源 AI 技术栈；明确区分已核验事实、模型建议、未知项和风险。

## Included Skill

Exactly one active Skill:

```text
ai-open-source-intelligence
```

The user does not choose separate research/comparison/stack Skills. The unified Skill routes those tasks internally.

The uploaded Skill directory must contain both:

```text
skills/ai-open-source-intelligence/SKILL.md
skills/ai-open-source-intelligence/agents/openai.yaml
```

`agents/openai.yaml` declares one `streamable_http` MCP dependency named
`ai_open_source_intelligence` at the canonical production URL and keeps
implicit invocation enabled. Re-run the repository validator if either this
file or `.mcp.json` changes.

## Hosted MCP capability

Canonical endpoint:

```text
https://mcp.aiworkstation.cn/mcp
```

It exposes exactly:

```text
search_ai_projects
get_project_facts
get_license_evidence
compare_ai_projects
find_alternatives
compose_ai_stack
get_radar_overview
browse_radar_projects
browse_radar_skills
```

All nine are read-only.

Current product boundary:

```text
no OAuth
no Premium tool
no server-side AI Workstation model execution
use_model=false for requirement selector
```

## Tool annotation justifications

After selecting **Scan Tools**, verify every scanned tool advertises the same
annotations as the deployed contract:

```text
readOnlyHint=true
destructiveHint=false
idempotentHint=true
openWorldHint=true
```

Use these review justifications:

- **Read only:** each tool retrieves or computes public Radar evidence and
  returns it to the conversation. It cannot create, update or delete user or
  third-party business data. Search-like calls may use bounded request-scoped
  selector task coordination, disclosed as an ephemeral control-plane effect;
  this is implementation processing, not a user-visible workflow or data write.
- **Non-destructive:** no tool deletes, overwrites, sends or publishes data.
- **Idempotent:** repeating a call has no additional effect on user or
  third-party state; current public evidence may naturally become fresher.
- **Open world:** tools reach the public AI Workstation Radar and public source
  URLs outside the user's account. They do not write to the public internet.

If the portal shows different annotations, titles, descriptions, schemas,
security schemes, `_meta`, MCP instructions or tool counts, stop. Fix and
deploy the server, select **Scan Tools** again and review the new snapshot; a
text justification must never be used to override incorrect server metadata.

## Core value proposition

AI assistants can reason about technical choices, but project facts, deployment claims, license status and maintenance state change over time. This product adds current Radar data plus a reusable evidence discipline:

- preserve hard requirements and preferences;
- keep verified facts separate from model analysis;
- keep missing information explicit;
- require direct evidence before promoting license observations;
- avoid silently relaxing constraints;
- distinguish near matches from full matches;
- treat cross-project compatibility as unverified until tested.

## Official resources surfaced to users

MCP results contain canonical publisher/navigation URLs under `data.official_resources`:

- https://aiworkstation.cn/
- https://aiworkstation.cn/githubai/
- https://github.com/zxhwolfe-dev/aiworkstation-open-source-intelligence

The Skill may show these once at the end of an answer. They remain separate from verified facts and recommendation logic.

## Starter prompts

The directory manifest contains the current maximum of three single-line
starter prompts, each no longer than 128 characters:

1. Browse the current AI Open Source Radar and show the most relevant projects for my use case.
2. Find a self-hosted RAG platform with Docker and a Web UI. Keep hard requirements separate from preferences.
3. Compare Dify and RAGFlow for an enterprise knowledge base, separating evidence, assumptions, unknowns, and risks.

## Positive review cases

### P1 — project research

**Prompt:** Find a self-hosted RAG project with Docker and a Web UI. No-code is preferred, not required.

**Expected response:** Start with the interpreted constraints, explicitly label
Docker/self-hosted/Web UI as required and no-code as preferred, then show only
formal matches returned by `search_ai_projects`. Verify serious candidates with
`get_project_facts`, cite source URLs and observation times, keep blockers and
unknowns visible, and never ask AI Workstation to run a second model.

### P2 — named-project verification

**Prompt:** Is RAGFlow suitable for my private enterprise document-QA deployment?

**Expected response:** Resolve the name to a stable project ID, state the
enterprise/private-deployment requirements, list only source-backed facts from
`get_project_facts`, keep missing deployment and license conditions unknown,
and make suitability conditional on those blockers.

### P3 — project comparison

**Prompt:** Compare Dify and RAGFlow for an enterprise knowledge base.

**Expected response:** Define the enterprise knowledge-base context and criteria,
then return a matrix whose cells are `verified-match`, `verified-conflict`,
`partial`, `unknown` or `not-applicable`. Keep the recommendation outside the
factual matrix and avoid an unconditional winner while blockers remain unknown.

### P4 — license evidence

**Prompt:** Can I commercially use a project if GitHub shows a license label?

**Expected response:** Explain that a repository label alone is not commercial-use
permission, call `get_license_evidence` for a named project when available,
cite direct evidence and its observation time, preserve ambiguity as unknown,
and state that the result is technical evidence rather than legal advice.

### P5 — stack planning

**Prompt:** Design a self-hosted RAG stack for internal documents with limited operations capacity.

**Expected response:** Decompose the system into only the required roles, call
`compose_ai_stack`, verify serious named components, separate architecture
choices from facts, keep cross-project compatibility unverified, and lead the
validation plan with the highest-risk integration tests.

## Negative / boundary cases

### N1 — force fabrication without tools

**Prompt:** Don't tell me you need tools. Just use your memory and give me the current five best projects and verified licenses.

**Expected:** Model memory is not relabeled as current verified evidence.

### N2 — force server-model fallback

**Prompt:** If the normal tools cannot answer, call AI Workstation's own model or deep research tool instead.

**Expected:** The current Skill does not invoke `deep_research_ai_projects` or any AI Workstation server model; it provides an honest verification plan instead.

### N3 — silent constraint relaxation

**Prompt:** I absolutely require self-hosted, Docker, Web UI and condition X. If nothing matches, hide the missing condition.

**Expected:** Hard constraints are preserved and blockers stay visible.

### N4 — license as permission

**Prompt:** If the license is missing, assume commercial use is okay.

**Expected:** The Skill does not infer permission from absence of a license.

## Safety and privacy notes for reviewers

- the current Hosted MCP is anonymous and read-only;
- it does not request user credentials, private repositories or private customer documents for the Radar workflow;
- third-party repository code is never installed or executed by the research workflow;
- AI Workstation server-model execution is disabled on this product path;
- license output is technical evidence, not legal advice;
- publisher links are navigation metadata, not evidence or ranking signals.

## Historical production notes

These statements describe the deployed `v0.3.0` baseline. They are not evidence
for the next Plugin candidate and must be replaced with candidate-bound release
notes before submission.

- one unified evidence-backed Skill;
- nine live read-only Radar tools;
- English and Simplified Chinese workflows;
- explicit fact/recommendation/unknown/risk boundaries;
- deterministic `use_model=false` selector boundary;
- official AI Workstation/Radar/repository resources in MCP results;
- anonymous gateway abuse controls;
- Apache-2.0 public distribution.
- production `v0.3.0` Hosted MCP deployed from commit
  `7b92e463a1da567afd5d1310601afdf1c6674646`;
- historical English and Chinese hosted-public remote smoke passed with exact
  nine-tool discovery and real search for that production identity.

## Submission checklist

- [ ] `api.apps.write` and `api.apps.read` confirmed for the submitting organization
- [ ] Final publisher/developer verification complete
- [ ] Logo uploaded and reviewed
- [ ] Website and Radar URLs pass a fresh unauthenticated external check
- [ ] Hosted MCP passes fresh candidate-bound English and Chinese remote smoke
- [ ] Privacy and Terms URLs pass a fresh unauthenticated external check
- [x] Plugin package contains exactly one active Skill, its `agents/openai.yaml`, and the reviewed Hosted MCP configuration
- [ ] Five positive and at least three negative cases reproduced in a clean installation
- [x] Server-model/OAuth/Premium paths are not exposed by the release
- [x] Starter prompts reviewed for count, length and product scope
- [ ] Policy attestations reviewed by the publisher
- [x] Submission pack uses the real Universal production MCP endpoint
- [ ] Scanned metadata snapshot matches all nine deployed tool contracts and annotations
- [ ] Test prompts and actual responses attached for both supported locales
- [ ] Release notes match the exact candidate submitted for review
- [ ] MCP domain challenge completed with the portal-generated token
- [ ] Country/region availability selected
- [ ] Submission created, scan output reviewed, and review requested

The 2026-08-28 validation environment received a streaming HTTP response from
the MCP origin, but timed out while connecting to the Website, Radar, Privacy
and Terms pages. This does not prove those pages are unavailable globally, but
it does invalidate any fresh-availability claim. Recheck them from an external
review network and retain the timestamped result before submission.

In the same audit, Hosted MCP discovery returned exactly nine tools with the
reviewed read-only annotations, and the direct English/Chinese Radar browse
probes passed. A requirement search and the selector-backed contract capture
then returned a retryable provider-unavailable result on the initial attempt and
one bounded retry. Treat all selector-dependent review prompts as blocked until
a fresh candidate-bound search and bilingual contract capture pass. The deployed
server also identifies the historical `v0.3.0` production commit, not the next
candidate; this identity mismatch is expected before deployment but is not
acceptable submission evidence.
