# Maintenance fixture

## Branches and changes

- The default branch is `master`. Changes land through pull requests with passing
  checks and are squash merged. Merged branches are deleted automatically.
- Pull request titles and commit subjects follow Conventional Commits:
  `type(scope)!: subject`, with optional scope and `!`. Types are `build`,
  `chore`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`, `revert`, `style`
  and `test`.
- The source policy checks pull request titles and bodies, commit subjects and
  bodies, added content and added or modified paths. Tool attribution, concrete
  maintainer paths, merge conflict markers and references to local task state
  are prohibited. Bare tool names are prohibited in titles, subjects and source
  code. Markdown, skills and agent configuration may name tools.
- Each public repository has an active `default branch` ruleset that blocks
  deletion and force pushes and accepts only squash-merged pull requests with
  passing required checks. Its bypass actor is `OrganizationAdmin` with
  `always` mode. The ruleset omits `required_signatures` and `merge_queue`.

## GitHub settings

The organization check compares the declaration with the live public inventory,
About sentences and settings.

- Every repository allows only squash merges and deletes merged branches. Its
  workflows, like the organization default, get a read-only token that cannot
  approve pull requests.
- Each public repository's `default branch` ruleset requires at least one
  check. Each repository's CI owns which checks are required.
- The `computer-mcp` repository has an active `Immutable release tags`
  ruleset for `refs/tags/v*` that blocks updates, deletions and force pushes.
  It has no bypass actors.
- Only these GitHub Apps are installed. Each has exactly the listed
  permissions, is installed only on the listed repositories and subscribes to
  no events:

| App | Permissions | Installed on | Credentials | Stored in |
| --- | --- | --- | --- | --- |
| `computer-mcp-updater` | `contents: write`, `pull_requests: write` | `computer-mcp.github.io`, `homebrew-tap` | `AUTOMATION_APP` | `computer-mcp.github.io`, `homebrew-tap` |

- A repository that uses an App keeps the App's client ID in the
  `<credentials>_CLIENT_ID` variable and its private key in the
  `<credentials>_PRIVATE_KEY` secret. No repository and not the organization
  holds any other Actions secret or variable.
