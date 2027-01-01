# Security policy

## Scope

Chechen Speech Check is experimental, local-first software for trusted users of one computer. It is not a multi-user hosted service, an authentication system, or a place to share confidential audio. Do not bind it to a public address, set up a public tunnel, or expose a ratings journal or dataset through a separate web server. The 0.2 alpha release line, including v0.2.4-alpha, is experimental; earlier prereleases may not receive fixes. The optional feedback path is a loopback-only prototype, not an Internet collection service.

If a local feedback collector is enabled, keep its config, bearer token, collector database, sender journal and outbox on private local storage. Do not copy them to the application directory, commit them, display the token in an issue, or open either process to the network. The token scopes access to a local study endpoint; it does not authenticate a unique volunteer. The collector and sender must be separately configured and the participant must explicitly consent. An offline review with no such consent remains local. See [feedback privacy](FEEDBACK.md).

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

## Developer-side private evaluation files

Keep bridge receipts, renderer manifests, source WAVs, sealed ratings, regression policy/provenance and model fingerprints outside source control. The bridge's default ASCII status is redacted; **--private-details** reveals exact output path and hash bindings to the local terminal, never shared CI logs. The tester and gate optional aggregates omit raw identifiers, paths, notes and audio, but even small counts are not anonymity or publication permission. Reproduce public issues/CI only with fabricated non-speech fixtures. Use ordinary local directories; no symlink/junction/UNC fallback. A missing adjacent core fails closed. Optional regression output uses exclusive local hard-link commit; no overwrite fallback. See [paired bridge](PAIRED_MANIFEST_BRIDGE.md) and [regression gate](REGRESSION_GATE.md).
