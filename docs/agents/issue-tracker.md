# Issue tracker: GitHub

Issues for this repo live as GitHub issues in `onurqnel/tradedss` (private). Use the `gh` CLI
directly; the root `CLAUDE.md` rules out a GitHub MCP server and binds everything below.

## Conventions

- **Read an issue**: `gh issue view <number> --repo onurqnel/tradedss`, then again with
  `--comments` (each prints only its part; `--json body,comments` for a script).
- **List issues**: `gh issue list --repo onurqnel/tradedss --state open --json
  number,title,labels`.
- **The next issue**: the first open row of the work-order table in
  `docs/design/06-mvp-scope.md`, not the tracker's order.
- **Blockers**: GitHub's native issue dependencies. `gh issue view` keeps a closed blocker under
  `blocked-by`; read the open count from GraphQL (`issue.issueDependenciesSummary.blockedBy`).
- **Create, comment, edit or close**: `gh issue create`, `gh issue comment <number>`,
  `gh issue edit <number>`, `gh issue close <number> --comment …`, each only on the owner's ask
  and after `gh repo view onurqnel/tradedss --json visibility` reads `PRIVATE`. No secret, local
  path or database detail goes into an issue or a comment. Right before editing an issue's body
  (`--body`/`--body-file` replace it whole), read the issue again, body and comments, and edit the
  body just read.

## Pull requests as a triage surface

**PRs as a request surface: no.** Work lands on `main` without pull requests.

## When a skill says "publish to the issue tracker"

Draft the issue for the owner; create it with `gh issue create` only on the owner's yes.

## Triage labels

None: skip a skill's label step.

## When a skill says "fetch the relevant ticket"

Read it as in **Read an issue** above.
