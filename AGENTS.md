# Instructions for coding agents

Read AI_POLICY.md, CONTRIBUTING.md and the README before changing files. Follow applicable project documentation.

- Keep changes scoped and preserve existing behavior unless explicitly requested.
- Inspect existing tests and run relevant checks; report failures and checks not run.
- Never invent results or conceal errors.
- Never access or expose secrets, bypass security, deploy to production or perform destructive operations or transactions without explicit approval.
- Do not change licensing or add dependencies without checking compatibility and explaining the need.
- Describe changes, AI involvement and verification in the pull request. Human review is required before acceptance.

## Project-specific constraints
Distinguish observed evidence from inferred risk. Do not label creators fraudulent without substantiation. Follow SECURITY.md and SOURCE-NOTES.md.

## AI governance and scope
Follow the [AI contribution policy](AI_POLICY.md). Human authorization, review and validation are required. Stay within approved scope.
## Build and test commands
Python 3.10+, standard library only. Run `python3 -m compileall -q src` for syntax validation; this is not a functional test. Never run live collectors in CI.
