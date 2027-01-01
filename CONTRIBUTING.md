# Contributing

Start with a locally reproducible problem. Useful contributions include a target-offset fixture, an accessibility fix for listeners, a small parser test, or a proposed adapter that consumes the documented manifest. No recording is required to report a bug.

## Reproduce first

1. State the app revision, Python version, OS and browser.
2. Try the included **tone demo**. If the problem requires speech, give steps with a minimal, shareable sample or reproduce it privately; do not attach the studio directory.
3. Say which item/target was expected, what happened, and whether A/B or left/right refers to the canonical model label or the blinded display. Do not reveal the mapping to listeners during a live test.
4. Run the tests from the project directory with `python -B -m unittest discover -v`. Verify the quick-start workflow in the README for any change affecting playback, saving, export or reporting.

## Data and voices are opt-in

- Do not submit a voice recording without permission from both its rights holder and the speaker for the proposed **specific use**, including whether public redistribution is permitted. Permission to listen privately is not permission to publish, distribute, train, or clone voices.
- For any proposed public example, record its source, creator/recordist, license or written permission, permitted uses, attribution, and any restrictions separately. Check rights to both the recording and the text. Do not publish identifying consent forms or contact information.
- Where rights are unclear, submit the code/test and an artificial fixture instead. Do not include pretrained weights, actor imitations, film audio, private evaluation logs, private identifiers, keys, or credentials.
- Acceptance of code does not change rights to a model or dataset. New audio paths are deliberately ignored unless individually reviewed. Never force-add an entire dataset to bypass that guard.

## Evaluation decisions

An item is one highlighted token/span in one context. Use the same sentence for A and B. Mark both sides independently; a skip is not an error. For stress or pause hypotheses, use multiple contrastive contexts and put new, untouched sentences aside for evaluation. Document disagreements; neither ASR transcription nor a single reviewer is a universal pronunciation authority.

When contributing a report, distinguish reviewed assessments from distinct items, words and reviewers. State the denominator after skips. Do not present private pilot counts as public adoption, training progress, or a measured accuracy improvement.

For integrations, start with local import/export compatibility and an issue or patch the external maintainer can reproduce. Do not imply endorsement or an existing partnership.

## Review protocol and community

Read the [community conduct](CODE_OF_CONDUCT.md) and [security reporting route](SECURITY.md). Use the issue forms for reproducible bugs, integrations, or evaluation feedback. A useful first PR is a small documented synthetic test, not a training run. In a pull request, state versions, changed schema, data obligations, relevant test output and known untested behavior.

The local review log may contain free text and pseudonymous IDs. A contribution package is optional, separate from a raw log, and is not an upload. Review its actual contents before voluntarily delivering it to a curator. Do not reuse a contributor's permission beyond its stated scope. Public aggregate reporting requires distinct permission; the absence of private audio in a contribution does not authorize public use of the contribution itself.

No generated label, transcription match or accepted PR can stand in for consent or a native listening finding. Preserve corrections and negative results. Keep model reviews and research planning separate from the public application release.

## Optional automated feedback and participant care

Default participation is local. For a configured feedback study, obtain explicit permission for future automatic private feedback, separately from any permission to publish anonymous aggregate statistics. Show the participant destination and actual shared fields and provide a clear stop control. Do not add old decisions automatically or interpret a consent checkbox as proof of speech/data rights. Delivery must not be required for saving an answer. See [feedback flow and withdrawal limits](FEEDBACK.md).

Invite volunteers with a short, clearly scoped task, immediate progress, and a concrete indication of what their decisions help check next. Acknowledgement of a person's name or handle is optional and requires separate permission. Do not promise payment, rewards, model accuracy, adoption or grant success. Preserve uncertain and negative judgments; don't pressure listeners to agree or to provide more data. An automatic ranking is a retest aid, never permission to train or proof that a model has learned.
