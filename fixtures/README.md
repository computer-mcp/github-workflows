# Offline organization evidence

`declaration/MAINTENANCE.md` provides the branch and settings declarations used
by the tests. `declaration/profile/catalog.json` provides synthetic membership
and About sentences in the public profile's grouped catalog shape. Live checks
read both documents from the caller's requested organization revision.

`organization.json` maps GET endpoints, including pagination parameters, to
synthetic responses for public repositories, rulesets, the updater App and
credential names. Tests modify individual observations to exercise drift and
unavailable responses. Source policy tests construct small Git histories in
temporary worktree directories to exercise pull request and push ranges.
