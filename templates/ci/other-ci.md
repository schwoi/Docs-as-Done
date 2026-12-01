# Running the docs checks on another CI system

Every check is a plain Python 3.11+ script with no dependencies. On any CI system:

1. Check out the repository with full history (or at least the merge base with the target branch).
2. Put the pull/merge request description in the `PR_BODY` environment variable. Never interpolate it into a shell
   command: it is untrusted text.
3. Run:

```bash
python3 tools/docs/docs_gate.py --base "<target branch ref or SHA>"
python3 tools/docs/check_links.py
python3 tools/docs/embed_snippets.py --check
python3 tools/docs/docs_impact.py --verify
python3 tools/docs/docs_gate.py --self-test
```

| System | Description variable | Target branch |
| --- | --- | --- |
| Azure DevOps | fetch it with `az repos pr show --id $(System.PullRequest.PullRequestId) --query description -o tsv` | `origin/$(System.PullRequest.TargetBranchName)` |
| Bitbucket Pipelines | fetch it from the REST API with `BITBUCKET_PR_ID` | `origin/$BITBUCKET_PR_DESTINATION_BRANCH` |
| Jenkins (GitHub/GitLab plugins) | `CHANGE_TITLE` only: fetch the body from the host's API with `CHANGE_ID` | `origin/$CHANGE_TARGET` |

If the description cannot be read in CI, use `--body-file` with a `DOCS_WAIVER.md` committed on the branch instead
and delete it before merge, or require docs changes with no waiver.
