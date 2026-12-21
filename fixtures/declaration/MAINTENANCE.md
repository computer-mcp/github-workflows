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
- Each public repository's active `default branch` ruleset blocks deletion and
  force pushes. It allows only squash-merged pull requests and requires passing
  status checks. Organization administrators can always bypass it.
- The active `Immutable release tags` ruleset on `computer-mcp` protects
  `refs/tags/v*` from updates, deletion and force pushes, with no bypass actors.

## GitHub settings

The organization check compares the declaration with the live public inventory,
About sentences and settings.

- Every repository allows only squash merges and deletes merged branches. Its
  workflows, like the organization default, get a read-only token that cannot
  approve pull requests.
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
