# Adopting shared workflows

Pin each reusable workflow to a reviewed full commit SHA from
`computer-mcp/github-workflows`. Pass a separate full `.github` commit SHA to
workflows that read the organization declaration.

1. Add a source policy caller using [the example in the README](../README.md#source-policy).
   Include PR title edits so they rerun policy independently of build validation.
2. Run the required build and test jobs in the repository's CI. Use
   [result.yml](../.github/workflows/result.yml) when one required check needs to
   report the results of several jobs.
3. For a CLI with a checked-in terminal recording, pass the build artifact to
   [terminal-demo.yml](../.github/workflows/terminal-demo.yml) in the same run.
4. Use [organization.yml](../.github/workflows/organization.yml) from the
   organization declaration repository. Use membership scope for routine CI and
   full scope with an organization owner credential when auditing settings.
5. Verify the pinned workflows in a consumer pull request. Select the required
   status checks from the check names reported by the successful caller run.
