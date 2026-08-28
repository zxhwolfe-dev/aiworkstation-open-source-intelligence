# Requirement constraint schema

Read this reference before calling `search_ai_projects`, `find_alternatives` or
`compose_ai_stack` with requirements.

## Shape and polarity

Each constraint has exactly these fields:

```json
{"id":"docker","value":true,"polarity":"required"}
```

`polarity` is exactly `required`, `preferred` or `excluded`. Preserve the
user's stated polarity. Do not derive a new exclusion or hard requirement from
another requirement, and do not encode the same semantic condition twice.

## Preferred canonical forms

Use boolean `true` with these IDs when applicable:

```text
self_hosted  docker  web_ui  no_code  low_code  privacy  chinese
free  python  cloud_only  offline_only
```

Natural aliases such as `private_deployment`, `self-hosted`, `on-prem`,
`web-ui` and `low-code` normalize at runtime, but prefer the canonical forms
above. Never send both an alias and its canonical ID.

For a user requirement such as “Docker or Docker Compose”, send only:

```json
{"id":"docker","value":true,"polarity":"required"}
```

Do not add `deployment` as a duplicate. When `deployment` is genuinely needed
instead of a canonical boolean ID, its required value is exactly one of:

```text
docker  self-hosted  self_hosted  local  on-prem  on_prem
```

`category`, `use_case`, `resource_type`, `license_name` and `layer` accept a
non-empty filter value. Do not use free-form prose as a required deployment
value.

## Corrective retry

On `INVALID_INPUT`, use the returned `allowed_*` details to fix only the
malformed entry. Preserve the original query and all valid user constraints.
Run the corrected selection before any project hydration, License checks or
comparison. Do not retain constraints invented by the model merely to make the
query seem more specific.
