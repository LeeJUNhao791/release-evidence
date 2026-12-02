## Problem and change

Describe the evidence check, contract rule, or documentation change and why it stays within local, non-publishing scope.

## Verification

- Test command and result (`python -m unittest discover -s tests -v`):
- Platforms and Python versions actually tested:
- Skips, unverified platforms, or limitations:

## Scope and honesty checklist

- [ ] Standard-library only; `skills/release-evidence` remains self-contained when copied alone.
- [ ] `release_verified` remains `false`; supplied assertions remain separate from observed execution.
- [ ] No remote fetching, git push/tag/release automation, credentials, private artifacts, or fabricated claims added.
- [ ] Contract docs (`SPEC.md` / `skills/release-evidence/references/manifest.md`) updated if schema or limits changed.
