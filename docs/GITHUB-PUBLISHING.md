# GitHub Publishing Checklist

This document contains the exact repository metadata and manual GitHub UI settings for the first public release.

## About

**Description**

```text
Evidence-backed research, comparison, license verification, and stack planning for open-source AI projects. 1 Skill + 9 read-only MCP tools.
```

**Website**

```text
https://useaistation.com/ai-open-source-intelligence/
```

## Topics

Add these repository topics:

```text
mcp
model-context-protocol
openai
chatgpt
codex
agent-skills
open-source-ai
rag
ai-agents
developer-tools
llm
technology-selection
```

## Repository features

Recommended:

- Issues: enabled
- Discussions: enabled
- Wiki: optional/off unless it gains a real maintenance owner
- Projects: optional
- Preserve Releases

Suggested Discussions categories:

- Announcements
- Q&A
- Ideas
- Show and Tell

## Social preview

Create a 1280×640 social-preview image with:

- product name: `AI Open Source Intelligence`;
- subtitle: `Evidence-backed open-source AI research & technology selection`;
- small line: `1 Skill · 9 read-only MCP tools`;
- AI Workstation branding;
- visual language: clean developer tool / radar / open-source network, not surveillance or hacker imagery;
- avoid GitHub mascot/trademark misuse.

The reviewed candidate is [`assets/social-preview.png`](../assets/social-preview.png).
It is committed for review but must still be uploaded manually in repository
Settings → General → Social preview. Uploading it is separate from publishing
the immutable `v0.3.0` archive or the current `v0.3.3` package/runtime.

The social preview remains branded launch artwork. The product proof shown in
the bilingual READMEs uses real production captures instead:

- [`assets/radar-home-en.png`](../assets/radar-home-en.png)
- [`assets/radar-home-zh.png`](../assets/radar-home-zh.png)

Those screenshots were captured on 2026-08-29 and are explicitly labeled as
time-bound because rankings and project cards change with Radar snapshots.

## README language surface

`README.md` is the primary English product page.

`README.zh-CN.md` is the Simplified Chinese equivalent.

Keep the language switch at the top of both files.

## Historical v0.3.0 Release

Use the guarded `github-release` workflow after the final release candidate passes CI/live/Codex validation. This single workflow builds and creates the GitHub Release, validates and promotes the exact wheel/sdist to PyPI with Trusted Publishing, and builds the exact commit-addressed image in GHCR. The former split release-event workflows are retired; no `release: published` fan-out is used.

The first production Hosted runtime and historical Skills-only archive are
already published. Do not rebuild, overwrite or move this release:

```text
Tag: v0.3.0
Commit: 7b92e463a1da567afd5d1310601afdf1c6674646
Title: v0.3.0 — AI Open Source Intelligence
Pre-release: Yes
```

Release notes source:

```text
CHANGELOG.md
```

The workflow first creates a Draft Release and stages exactly these six assets:

- deterministic Skills ZIP;
- `SHA256SUMS`;
- `bundle-report.json`;
- one exact-version Python wheel;
- one exact-version Python sdist;
- `PYTHON-DISTS-SHA256SUMS`.

The Release remains Draft while PyPI and GHCR are validated. It is made public
only by the final promotion job after both downstream promotions succeed and
the tag, prerelease flag, and six-asset set are checked again.

If a Release is already public when a downstream job starts or resumes, both
publishers switch to verify-only mode. PyPI must already contain exactly the
wheel and sdist with the Release SHA256 values; GHCR must already contain the
exact `:sha-<full-commit>` image with matching OCI revision, `OSI_IMAGE_COMMIT`,
and repository digest. Missing or mismatched public artifacts fail closed and
are never repaired by uploading or rebuilding.

The GHCR image is published only as
`ghcr.io/zxhwolfe-dev/aiworkstation-open-source-intelligence:sha-<full-commit>`.
The `sha-<full-commit>` value is an explicit image tag, not a nested image path;
no `latest` tag is created or promoted.

GHCR promotion builds a missing Draft image locally first. Only after a fresh
Release identity check following the build, and a second exact image lookup,
does it push. If any observation is Public, that sticky state cannot return to
write mode; Public recovery only pulls and verifies the existing image.

Draft identity is read from the authenticated Releases API (`release_id`,
`target_commitish`, and asset IDs); the Draft path does not assume that a
`refs/tags/<tag>` ref already exists. It fails closed if the API proves that a
tag already exists before promotion, and resolves the published tag to the
commit again after the Release is made public. A rerun may safely accept an already-public Release
only when its release ID, target commit, prerelease state, assets, PyPI hashes,
and GHCR digest all match.

If a run fails, rerun the failed jobs in the same workflow run first. Do not
create another tag or delete/overwrite Draft assets. Existing PyPI files may be
reused only when their filename and SHA256 exactly match the Release checksum;
any hash, asset, tag, or commit mismatch requires manual investigation.

The workflow dispatch identity is immutable: it must be run from `main`, with
the input commit equal to that run's `GITHUB_SHA`. Only a first-time Draft
creation rechecks the moving `origin/main` immediately before creating the
Release. Rerun failed jobs from the original workflow run to preserve the same
SHA; a new run cannot use a later or unrelated commit to resume an old Release.
The temporary Actions artifact uses `overwrite: true` only to make a rerun of
the validated PyPI job safe; GitHub Release assets are never overwritten.

## v0.3.1 publication record

Configure the PyPI Trusted Publisher for this repository and
`.github/workflows/release.yml` (environment `pypi`) before running the
workflow. It uses OIDC and does not use a long-lived API token.
The Trusted Publisher identity is owner `zxhwolfe-dev`, repository
`aiworkstation-open-source-intelligence`, workflow filename `release.yml`, and
environment `pypi`. Configure a required reviewer on the `pypi` GitHub
environment for production release control.

- [ ] Cohort 1 critical/high feedback triaged
- [x] release candidate CI 3.10/3.11/3.12 green
- [x] bilingual live validation green
- [x] current-commit Codex acceptance green
- [x] public artifact forbidden-key/privacy scan green
- [x] README links checked
- [ ] Apache-2.0 and Terms final human review recorded
- [x] GitHub About / Topics set
- [ ] Social preview uploaded
- [x] release notes match actual functionality
- [x] release is marked pre-release

## Published complete-Plugin patch release

The complete one-Skill + Hosted MCP Plugin was published as `v0.3.1`. It is a
new package identity because the published `v0.3.0` archive is immutable and
was not rebuilt in place.

The guarded `github-release` workflow ran with:

```text
Tag: v0.3.1
Commit: 12a9b116559d832f6f5a5b0d3f5e5a383c1b25c0
Title: v0.3.1 — AI Open Source Intelligence complete Plugin
Pre-release: Yes (the product remains Alpha)
```

Workflow run:
<https://github.com/zxhwolfe-dev/aiworkstation-open-source-intelligence/actions/runs/33140748390>

The workflow built the exact commit, created the GitHub Release and six assets,
promoted the same wheel/sdist to PyPI with Trusted Publishing, and pushed the
exact commit-addressed GHCR image. That GHCR image was deployed separately with
digest `sha256:72cbff0478c098c38ea9083c962663844ff8bb47bb07f30568a1f32bbdb1c5a4`;
candidate-bound Hosted validation passed and the previous `v0.3.0` image remains
available for rollback.

## v0.3.2 evidence-verification release

The guarded workflow published `v0.3.2` as a pre-release from exact commit
`490c8ee85cb3cd00dbd1ad9644b2e8e3bff358cd` in run
[`33165395125`](https://github.com/zxhwolfe-dev/aiworkstation-open-source-intelligence/actions/runs/33165395125).
The GitHub Release contains six checksum-bound assets; its wheel and sdist
SHA-256 values exactly match PyPI. The commit-addressed GHCR image was promoted
and deployed with digest
`sha256:6b1d3244d0040f51c4089371e1b00bb6ef0c0418ba3792b5517fb085c4381e48`.

Candidate CI (`33165271854`), bilingual live-contract validation
(`33165271896`), Radar browse validation (`33165271956`), real Codex nine-tool
acceptance, and post-cutover bilingual Hosted smoke all passed for the same
commit. The immediate rollback target is the retained `v0.3.1` digest
`sha256:72cbff0478c098c38ea9083c962663844ff8bb47bb07f30568a1f32bbdb1c5a4`.

## v0.3.3 constraint-workflow release

The guarded workflow published `v0.3.3` as a pre-release from exact commit
`c2786c4e58ffd391b8424d0ad67987d7c2ffe564` in run
[`33198421066`](https://github.com/zxhwolfe-dev/aiworkstation-open-source-intelligence/actions/runs/33198421066).
The GitHub Release contains six checksum-bound assets; its wheel and sdist
SHA-256 values exactly match PyPI. The commit-addressed GHCR image was promoted
and deployed with digest
`sha256:cdbabe5a707e72d83529d81fb084113a91e03a948c7a39d75c6180e8075d08bd`.

Candidate CI (`33198157929`), bilingual live-contract validation
(`33198157985`), Radar browse validation (`33198157930`), real Codex nine-tool
acceptance, and post-cutover bilingual Hosted smoke all passed for the same
commit. The immediate rollback target is the retained `v0.3.2` digest
`sha256:6b1d3244d0040f51c4089371e1b00bb6ef0c0418ba3792b5517fb085c4381e48`.

## After publishing

- pin the release announcement in Discussions;
- update the product website with the release link;
- share one concrete use case rather than a generic “we launched an MCP” announcement;
- monitor Issue templates for installation/evidence regressions;
- describe Hosted status from exact deployment evidence, not package
  publication alone; for `v0.3.3`, production deployment and post-cutover
  validation completed separately on 2026-08-29.
