<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/logo/logo-dark.png">
    <img src=".github/assets/logo/logo-light.png" width="128" height="128" alt="">
  </picture>
</p>

<h1 align="center">Shared Workflows</h1>

<p align="center">Reusable workflows and checks for Computer MCP repositories: source policy, organization settings, terminal recordings and CI results.</p>

<p align="center">
  <a href="https://github.com/computer-mcp/github-workflows/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/computer-mcp/github-workflows/ci.yml?branch=master&label=CI&style=flat"></a>
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue?style=flat"></a>
</p>

<p align="center">
  <a href="#workflows">Workflows</a> ·
  <a href="#pins-and-versions">Pins</a> ·
  <a href="#organization-check">Organization check</a> ·
  <a href="#source-policy">Source policy</a> ·
  <a href="docs/adoption.md">Adoption</a>
</p>

## Overview

These workflows let every Computer MCP repository run the same checks with a shared implementation. The
organization's [MAINTENANCE](https://github.com/computer-mcp/.github/blob/master/MAINTENANCE.md)
declares the commit types and organization settings that these checks use. Organization and source checks read the
caller's full `.github` commit SHA and report that revision. Missing or unsupported
declarations fail explicitly.

## Quick look

A member's source policy caller, pinned to a reviewed commit of this repository and of the rules:

```yaml
jobs:
  policy:
    uses: computer-mcp/github-workflows/.github/workflows/policy.yml@<workflow-sha>
    with:
      declaration-revision: <declaration-sha>
```

## Workflows

| Entry point | Inputs | Outputs and permissions |
| --- | --- | --- |
| [source-policy.yml](.github/workflows/source-policy.yml) | Local PR and default-branch push events | Resolves the organization declaration and runs source policy |
| [ci.yml](.github/workflows/ci.yml) | Local PR, default-branch push and manual events | Runs tests and validates workflow contracts |
| [organization.yml](.github/workflows/organization.yml) | Required `declaration-revision`; `mode=online`, `scope=full`; optional secret `organization-token` | `declaration-revision`; GET-only observations; `contents: read` |
| [policy.yml](.github/workflows/policy.yml) | Required `declaration-revision` | `declaration-revision`; pass/fail; `contents: read` |
| [terminal-demo.yml](.github/workflows/terminal-demo.yml) | Required `artifact`, `executable`, `runner`; `archive=''`, `assets=.github/assets/terminal` | Pass/fail; `contents: read` |
| [result.yml](.github/workflows/result.yml) | Required `needs-json`; `optional-jobs='[]'` | Pass/fail aggregate; `contents: read` |

Executable automation lives in lowercase `scripts/`; imported Python modules use
snake_case. `tests/` and `fixtures/` hold offline evidence. Operating and adoption
guides live in `docs/`.

## Pins and versions

This repository versions independently under the organization's
[VERSIONING](https://github.com/computer-mcp/.github/blob/master/VERSIONING.md).
Consumers pin a reviewed full 40-hex commit SHA. Released pins carry a `# vX.Y.Z`
comment. Use the commit SHA alone when verifying an in-progress consumer pin.

Each reusable job checks out its own implementation using GitHub's
`job.workflow_repository` and `job.workflow_sha` fields. The job validates the
repository and commit before checkout. The expressions read those fields
through the JSON form of the job context for compatibility with the current
linter. [GitHub job context reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context)

## Organization check

The catalog uses `organization.login` and `groups[].repositories[]`. This checker
validates the membership and `name`/`about` fields it consumes; the profile
renderer owns the complete visual schema. Membership must equal the public,
non-archived, non-fork inventory except `.github`. Every member needs a nonempty
GitHub About exactly matching its catalog `about`.

Full scope checks the retained public repositories and organization. It checks
squash-only merges, branch cleanup, workflow token permissions, active
default-branch rulesets, and required checks. The branch ruleset blocks deletion
and force pushes and permits an organization administrator bypass. The audit
requires exactly one owned `Immutable release tags` ruleset when MAINTENANCE
declares it for `computer-mcp`. It protects `refs/tags/v*` from updates, deletion
and force pushes with no bypass actors.
App checks cover installations, permissions, events and repository scope.
Actions credential checks read secret and variable names through GET requests.

```yaml
jobs:
  organization:
    uses: computer-mcp/github-workflows/.github/workflows/organization.yml@<workflow-sha>
    with:
      declaration-revision: <declaration-sha>
```

Online mode reads both documents at that revision and reports a missing
`profile/catalog.json` before calling GitHub. Exit `0` means all observations
match, `1` means drift/invalid input, and `2` means observations are unavailable.
Use an organization owner's credential for administrative reads. The optional
`organization-token` secret accepts an authorized credential. When the repository
list endpoint rejects that credential with HTTP 403 or 404, the check reports
that selected repository names remain unverified and checks the App's
installation, permissions, events and selection mode against the organization
endpoint. Other unavailable observations retain exit code `2`.

`scope: membership` checks only the inventory and About sentences, which the
workflow token can read; the `.github` repository's CI uses it. The default
`scope: full` adds the declared settings and runs where administrative reads
are available, such as an organization owner's local `gh` login.

Offline mode uses only the bundled declaration and GET-response fixture, labels
its revision as fixture evidence and makes no live conformance claim.

## Source policy

PR titles and added commit subjects must use the Conventional Commit types
declared in [MAINTENANCE](https://github.com/computer-mcp/.github/blob/master/MAINTENANCE.md#branches-and-changes).
The policy checks PR titles and bodies, commit subjects and bodies, added text,
and added or modified paths for tool attribution, concrete maintainer paths,
merge conflict markers and references to local task state. Human co-author
credits are allowed. Bare tool names are checked in PR titles, commit subjects
and source code. Markdown, skill instructions and agent configuration may name
tools. The [tool inventory](data/attribution-tools.json) supplies the names,
attribution phrases and recognized addresses.

Track `facet.yaml`, `facet.lock` and shared guidance under `.agents/instructions/`.
Keep the local overlay `facet.local.yaml`, runtime files under `/.agents/.facet/`,
and task state under `.agent/` private.

Pull request diffs use the merge base. Pushes check their supplied range.
The checker reads Git blobs, forces text diffs for text files and checks binary
file paths.

Keep policy separate from build/test CI. Title edits rerun policy without
replacing an existing validation result:

```yaml
name: Source policy checks
on:
  pull_request:
    types: [opened, synchronize, reopened, edited]
  push:
    branches: [master]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true
jobs:
  policy:
    uses: computer-mcp/github-workflows/.github/workflows/policy.yml@<workflow-sha>
    with:
      declaration-revision: <declaration-sha>
```

This repository's [policy caller](.github/workflows/source-policy.yml) resolves
organization default-branch rules to one SHA per run and calls the same policy.

## Terminal demo

Re-record the caller's terminal demo against its freshly built CLI and compare
only `recording.json`. Assets default to `.github/assets/terminal`; DESIGN and
fonts are not required. The workflow pins the shared Swift Library recording checker.

The build job uploads the named artifact in the same run. Use a `.tar.gz` to
preserve executable permissions across artifact upload/download. When `archive`
is set, it must match one `.tar.gz`, extracted into a fresh directory;
`executable` is relative to that directory. Otherwise `executable` is relative
to the downloaded artifact. Both accept globs, require exactly one regular file
and reject absolute paths, `..` components and paths escaping their directory.
The executable must have execute permission. Choose a `runner` that can run it.

```yaml
jobs:
  demo:
    needs: package
    uses: computer-mcp/github-workflows/.github/workflows/terminal-demo.yml@<workflow-sha>
    with:
      artifact: <artifact name uploaded by package>
      archive: <archive glob>
      executable: <path to the CLI>
      runner: <runner label>
  validate:
    if: always()
    needs: [package, demo]
    uses: computer-mcp/github-workflows/.github/workflows/result.yml@<workflow-sha>
    with:
      needs-json: ${{ toJSON(needs) }}
```

## Aggregation

Use `always()` on the caller and reusable aggregate. Required dependencies must
succeed. Jobs named in `optional-jobs` may be skipped; failure and cancellation
always fail. Missing and malformed results fail too.

```yaml
jobs:
  validate:
    if: always()
    needs: [package, test]
    uses: computer-mcp/github-workflows/.github/workflows/result.yml@<workflow-sha>
    with:
      needs-json: ${{ toJSON(needs) }}
```

Observe actual caller/callee check names before selecting required checks. This
repository does not configure rulesets.

## Local verification

CI uses Python 3.13. Workflow contract validation uses pinned PyYAML.

```sh
python3 -m venv .build/venv
.build/venv/bin/python -m pip install --no-cache-dir -r requirements-test.txt
.build/venv/bin/python -m unittest discover -s tests
.build/venv/bin/python scripts/check-workflows.py
actionlint .github/workflows/*.yml
python3 scripts/check-organization.py --mode offline \
  --declaration-root fixtures/declaration \
  --declaration-revision 1111111111111111111111111111111111111111 \
  --fixture fixtures/organization.json
```

The offline revision is a fixture label. For online checks, check out the selected
`.github` commit, pass its directory and actual SHA, select `--mode online` and
omit `--fixture`. Online reads use Git objects at that SHA, not uncommitted edits.

Tests cover organization drift, source policy, workflow contracts, terminal
artifact resolution and CI result aggregation. Use the
[adoption checklist](docs/adoption.md) to verify reusable workflow pins in
consumer repositories.
