# Roadmap

The application is a local listening, evaluation and feedback tool. The current development prototype connects a consented sender to a loopback collector and uses received decisions for candidate prioritization, not automatic model training. These are goals, not completed milestones or confirmed partnerships.

| Period | Deliverable | Evidence of progress |
| --- | --- | --- |
| Before another public release | Verify the opt-in sender and local collector, consent/revocation, deterministic retry, private exports, ranking limitations, synthetic demo and license boundaries. | Clean Windows and Ubuntu CI; inspect the exact release files; reproduce the demo and validate its export. |
| Months 1-2 | Obtain independent feedback on users' own authorized speech. Add one documented integration with an existing speech project if useful. | A developer reproduces a result, reports an actionable issue, or uses an adapter on their own WAVs. Record actual outcomes, not promised users. |
| Months 3-4 | Curate opt-in Chechen speech cases for context, stress, homonyms, and punctuation. | Evaluate a locked holdout of new source groups with independent native listeners if available. Report complete paired counts, skips, uncertainty, disagreement and negative results. Publish only cleared artifacts or authorized aggregates. |
| Months 5-6 | Validate the contribution workflow on another language or synthesis backend; improve usability and reproducible releases. | Another maintainer independently reproduces a report or contributes a meaningful fix. State remaining limitations in versioned release notes. |

## Impact checks (measure, don't promise)

| Goal | Practical indicator |
| --- | --- |
| Reduce review burden | Time the same small matched protocol in a manual spreadsheet/form and this app: setup minutes, median reviewer seconds per evaluated pair, missed or ambiguous targets, and correction/rework. Report the workload and actual results; no saving is claimed yet. |
| Find real target errors | Count native-confirmed errors and paired regressions/improvements on new locked contexts, with skips, reviewer disagreements, paired denominator and uncertainty. Record whether a follow-up actually improved the target. |
| Enable independent use | A separate developer or listener completes the quickstart on their own lawful audio, reproduces a result, or reports an actionable issue; count verified completed trials, not stars. |
| Make methods portable | Demonstrate a second language or recognizer using permission-tracked inputs, correct script/target spans, and native listening validation. Report failures and limits as well as successes. |

Useful first contributions: a Unicode target-span regression test, accessibility improvement, independent demo reproduction, privacy review, or manifest adapter. Label actionable issues with their acceptance test and explain the expected workflow.

For automated feedback, test delivery reliability, duplicate prevention, correctness of revocation, time from an eligible answer to an updated collector report, and whether reviewers understand the sent fields and privacy choices. These are engineering goals, not proof of model quality or achieved volunteer adoption. A later real remote pilot needs a separate security/hosting/consent process.

Desired project health: review new issues regularly, release fixes when warranted, and maintain an honest changelog with reproducible tests. Track real independently reported uses and resolved problems. Stars, followers, and download counts alone are not proof of scientific or community impact.

Existing projects are potential integration targets, not partners. See [ecosystem notes](ECOSYSTEM.md). No fine-tuned model or automatic pronunciation correction is promised. Optional MMS research is separately licensed and requires a permission-tracked corpus and held-out evaluation.
