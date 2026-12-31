# Security policy

## Scope

Chechen Speech Check is experimental, local-first software for trusted users of one computer. It is not a multi-user hosted service, an authentication system, or a place to share confidential audio. Do not bind it to a public address, set up a public tunnel, or expose a ratings journal or dataset through a separate web server. The currently maintained release line is 0.2; earlier prereleases may not receive fixes.

## Reporting safely

For a security vulnerability, use the repository's private vulnerability reporting feature (Security > Report a vulnerability) when enabled. If it is unavailable, ask the maintainer to establish a private reporting route without describing the vulnerability publicly. Do not include an access token, private recording, consent document, full ratings journal, or identifying data. Reproduce with the included synthetic fixtures when possible.

Include the app revision, Python/OS/browser versions, minimal reproduction steps, expected behavior, observed behavior and impact. The maintainer should acknowledge the report, investigate, and coordinate disclosure after a fix. No response-time or undisclosed-bounty promise is made.

A finding in a private dataset is different from a code vulnerability: keep the dataset private and contact its rights holder or responsible study operator. A digest checks dataset identity, not whether a recording or rating was authorized. Study operators must review local exports manually before voluntary transfer or publication.

## Release safeguards

- Keep credentials outside the repository. Never force-add an entire private dataset.
- Review the staged files, history and release archive, not just `.gitignore`.
- Enable private vulnerability reporting, secret scanning and push protection where available for the public repository. Do not enable a paid feature without the maintainer's approval.
- Pin CI actions to reviewed immutable commits, use read-only permissions, and review updates. Do not put study data in CI.
- Run the documented test suite and a fresh local demo with the intended release artifact.
