# Write correctly. Pronounce with separately verified context.

**Keep the written Chechen text correct, and test a different input for speech generation only when necessary.** A text-to-speech model can mispronounce valid spelling. Writing a permanently misspelled subtitle or transcript is not the solution.

## Developer and listener workflow

1. Preserve the canonical text exactly. Select one target occurrence and its context before generating audio.
2. Keep the ordinary engine input as baseline A. Propose a separate pronunciation-friendly engine input B for that exact context. Do not assume B is correct.
3. Render matched audio with the same model revision/settings and preserve both versions. Compare the highlighted target blindly, without changing the displayed sentence. Rate each take independently, or skip if uncertain.
4. Save the original, candidate, scope, model identity and human judgments privately. A useful result is a candidate for another test. One successful rendering does not establish a general spelling rule or justify a global replacement.
5. Keep baseline available and decline ambiguous or conflicting matches. No automatic production promotion, automatic learning from unverified labels, or silent change to written text. A future broadened rule requires independent native review and new held-out contexts under explicit versioned approval.

For illustration only, a dummy displayed string could retain `target word` even if an experimental engine input represents the second word differently. This is not a Chechen example or a recommendation about writing any word. The same canonical sentence should be displayed for both audio variants.

## Try a real candidate with your own existing model

The optional local MMS-TTS adapter already accepts a private TSV with the correct display text and a separately proposed `input_b` (see [local model guide](LOCAL_MODELS.md#generate-two-speech-variants-tts)). With an existing compatible noncommercially permitted model, create matched A/B renders and open the review page. The baseline uses the canonical text; only the synthesis input for B changes. This is the simple way to listen to a hypothesis before considering even a narrow experimental override. No user example is bundled.

## One rule is not a dictionary

A pronunciation override must be explicit, private, exact and contextual, with separately recorded provenance and approval state. Use an exact intended target span and relevant left/right context, never a global search-and-replace across all written text. The same word can be right in one sentence and wrong in another. Reject ambiguity, overlapping modifications and conflicts; preserve punctuation and words outside the declared span. Changing a model/checkpoint or relevant context requires revalidation. Preview is exploratory: it can show an existing candidate or generate a separate experiment, not establish that the speech became better.

## Explicit contextual preview (optional developer tool)

Use `pronunciation_overrides.py` only after a real human A/B review. It separates the displayed text from the synthesis input without running a model. It is stricter than the earlier [text diagnostic](README.md#5-optional-text-diagnostics), which proposes unverified spelling/normalization candidates. The tool has no authority to infer approval from a vote.

A private rule file has this exact shape. The dummy strings below illustrate the format only; they are not Chechen pronunciation examples. Replace both digest placeholders with the actual 64-character lowercase hexadecimal study/model SHA-256 digests.

```json
{
  "schema_version": 1,
  "rules": [
    {
      "id": "example-rule",
      "target": "token",
      "replacement": "tokan",
      "status": "candidate",
      "provenance": {
        "id": "local-reviewed-record",
        "study": "<verified study SHA-256>",
        "model_revision": "<verified local model digest>"
      },
      "scope": {
        "exact_text": "Dummy token here.",
        "target_start": 6,
        "target_end": 11
      }
    }
  ]
}
```

The exact sentence and offset scope is preferred. Offsets count Unicode code points; use full lexical targets, including combining marks. A literal adjacent scope is also supported: replace the complete scope object with e.g. `{"left_context":"Dummy ","right_context":" here."}`. At least one neighboring context must be nonblank. That form can match several non-overlapping occurrences with the same literal neighboring text; if you intend just one occurrence, use the exact sentence and offsets. Matching is case-sensitive, never regex, never recursive, never applied inside URLs, emails or path-like strings. Targets and replacements contain full lexical token(s), not arbitrary punctuated text; joins/splits *within* the expressly selected engine-input span can be tested without altering the written text.

Statuses are `candidate`, `approved_for_exact_preview` and `disabled`. A candidate stays unchanged even with the enable flag. Only the operator's deliberately marked `approved_for_exact_preview` rule with matching current model digest and literal context can affect a separately returned synthesis input; the module validates the declaration and scope but does not independently audit that a real listener approved the evidence. It does not certify pronunciation or permit production. Duplicate/unknown selected IDs and overlaps are rejected, with no silent fallback to a different rule.

For an already available trusted compatible MMS-TTS model, compute the digest from the verified local file snapshot (not merely from the model name):

```console
python -c "from mms_tts_adapter import model_snapshot; from pronunciation_overrides import model_revision_digest; print(model_revision_digest(model_snapshot('../private/mms-che-local')[1]))"
```

A fingerprint identifies actual local bytes; it does not prove authenticity or legal rights. The standalone preview CLI trusts the supplied digest, so obtain it from the verified current snapshot.

```console
python pronunciation_overrides.py --text-file ../private/display.txt --rules ../private/local-overrides.json --model-revision VERIFIED_DIGEST
python pronunciation_overrides.py --text-file ../private/display.txt --rules ../private/local-overrides.json --model-revision VERIFIED_DIGEST --enable-exact-preview --rule-id example-rule
```

The first command leaves synthesis input equal to the canonical text because preview is disabled. The second explicitly enables a matching, approved experimental rule only. Choose your actual digest and rule ID. Output JSON contains the original `display_text`, separate `synthesis_text`, applied rule IDs/old and new spans, and audit metadata. It is **private** because actual text and identifiers may appear in it. Add `--audit-only` to omit the literal texts, but the IDs/digests still belong to your private study. Prefer a local text file so your text is not retained in shell history. The ordinary source and display text are never written back; no model is loaded, no network is used, and no weights are changed by this command.

## Actually listen to an explicitly approved exact preview

The optional local MMS-TTS `speak` CLI can now use a matching, explicitly enabled `approved_for_exact_preview` rule to render a **new private experimental WAV**. It computes the digest from the actual local model/tokenizer bytes itself, rather than trusting a user-submitted digest. Before accepting output it checks that the model and rule file have not changed. The rule file must be outside the source and model directories; choose a fresh WAV and private provenance destination outside both as well.

Use a compatible, already available and permitted noncommercial model (see [local model guide](LOCAL_MODELS.md)). First audition an ordinary candidate using the matched A/B preparation workflow, not an unreviewed rule. If a deliberately scoped candidate was human-reviewed and is ready to retest, compare the ordinary baseline and explicit preview with the same seed:

```console
python mms_tts_adapter.py speak --model-dir ../private/mms-che-local --text-file ../private/display.txt --out ../private/baseline.wav --seed 123 --confirm-noncommercial-text-rights
python mms_tts_adapter.py speak --model-dir ../private/mms-che-local --text-file ../private/display.txt --out ../private/exact-preview.wav --seed 123 --confirm-noncommercial-text-rights --overrides ../private/local-overrides.json --enable-approved-exact-preview
```

The two additional flags must be supplied together. The original correct text file is not modified. Candidate, disabled, wrong-model or unmatched rules produce the original baseline input; the CLI says there was no eligible matching approved override. If an applied rule yields the same actual MMS token IDs as the original, or overlaps/conflicts or a file changes during rendering, the experimental operation is refused. No text is changed silently.

The private provenance beside the WAV identifies baseline versus applied preview, includes the actual model revision digest, original display and synthesis input hashes, applied rule audit and rule-file snapshot. It does not contain the literal input text, but hashes and provenance can still identify a private study, so do not publish them. In particular, a WAV produced without a matching rule is **not** a pronunciation correction. Even an applied preview remains unverified speech until it is listened to and evaluated.

The separate browser Speak utility remains the original baseline. The `prepare` command for blind matched A/B study construction still uses an explicit `input_b`; pass neither flag to `prepare` or to the ordinary browser. Nothing trains the model, automatically approves a rule, changes the written transcript, or promotes an experiment into production.

## Find possible word-boundary discrepancies in existing ASR suggestions

The separate `boundary_candidates.py` tool compares an authorized written text and already generated ASR suggestions. It can find an exact spacing-only join, split or boundary shift that may be worth auditioning. It **does not** run ASR, decide which transcript is correct, correct spelling/grammar, or turn the discrepant ASR string into a production TTS rule. The written text and recognizer suggestions may each be wrong and must be checked against authorized audio.

Prepare a private UTF-8 input JSON (up to 16 MiB, 1-10,000 items, 1-8 suggestions per item). Each item needs a unique opaque ID, whole-source group, explicit private review permission, written text and recognizer revision provenance. The following strings are artificial Cyrillic placeholders, not actual Chechen linguistic examples:

```json
{
  "schema_version": 1,
  "kind": "private-boundary-candidate-input",
  "items": [
    {
      "id": "dummy-01",
      "source_group": "dummy-source",
      "private_review": true,
      "written_text": "ААА БББ",
      "suggestions": [
        {
          "model_id": "dummy-model",
          "revision": "dummy-revision",
          "text": "АААБББ"
        }
      ]
    }
  ]
}
```

The example illustrates an existing spacing difference only, not a valid correction. Use explicit actual model/revision identifiers; a permission declaration is not independent rights verification. Keep all real input and output private.

```console
python boundary_candidates.py --input ../private/boundary-input.json --out ../private/new-boundary-candidates.json
```

Only exact compact Cyrillic letter sequences under the tool's conservative normalization can become a candidate (1-3 word groups, compact length 4-80 letters). It does not substitute missing or different letters, merge across punctuation, or use fuzzy spelling similarity. Repeated ambiguous sequences or unanchored local discrepancies are skipped; an exact neighboring token or whole-utterance match is required. Candidate output preserves the written letters/case, gives original spans, proposed spacing-only synthesis input and ASR observation provenance. Ranking counts distinct local items and source groups, not verified independent human votes. The CLI writes a fresh private JSON outside the application source. Summary/output include private study metadata; do not share by default.

When a candidate seems worthwhile, make a **new real A/B experiment** using the original correct written sentence as display for both takes and the isolated spacing change as engine input B. If either the spelling itself or the spoken result is uncertain, consult the audio and a native speaker first. No boundary candidate is approved automatically, no learned rule is exported, and no model weights change.

## Do not confuse ASR and TTS

- **ASR/transcription:** the recognizer proposes text from audio. A word-spacing/merge/split or punctuation correction is a separate tentative transcription change; listen to the original audio and approve the written transcript. Text suggestions are not acoustic truth or proof of a TTS fix.
- **TTS/pronunciation:** begin with the correct written text. A private experimental engine-input override changes only how an already selected rendering is attempted. It must not rewrite the visible text, exported captions, training transcript or shared examples.
- **Model training:** if future work changes weights, use a separately rights-verified, human-checked, fully aligned native audio/text dataset, with whole-source development/holdout separation. The book-oriented research path requires permitted matched ebook/audiobook pairs and complete human-verified aligned native transcripts; printed text alone is not ground truth and clips from unrelated sources are not admitted. Explicit speaker and purpose-specific permissions are required. No training on a reviewer’s private voice or the A/B labels alone. None of the candidate tools authorizes a training item, establishes proof of quality, or updates weights automatically.

## Local review checklist

- [ ] Canonical text and visible target-span code points remain byte-for-byte unchanged; no outside words or punctuation change.
- [ ] Matching is exact and contextual, with complete span and unambiguous scope; missing, different or overlapping contexts abstain or are refused.
- [ ] Model/version, baseline, candidate and source evidence are retained privately; the actual trial is identified and cannot be silently replaced by altered speech.
- [ ] Candidate-only audio uses the same fixed rendering conditions, including a fixed seed when supported; identical actual engine token sequences are not passed off as an improvement.
- [ ] Both recordings can be evaluated independently under blind review. Skips, disagreement and incomplete reviews do not become proof of a correction.
- [ ] Approving a private experimental example does not automatically broaden its scope, change another phrase, replace a written transcript, publish data or train weights.
- [ ] No user-originated private phrase, audio, reviewer IDs, raw labels or unapproved statistics in the public source package. Synthetic fixtures do not establish native pronunciation.

**По-русски:** пишем слово грамотно. Если модель его произносит неправильно, отдельно пробуем другое написание только для внутреннего входа синтезатора и только в нужном контексте. В тексте, субтитрах и форме проверки остаётся правильное написание. Слушаем два варианта вслепую; если новый лучше, это кандидат на дальнейшую проверку, а не исправление всей модели. ASR-правка пробелов или пунктуации относится к распознанному письменному тексту и проверяется по аудио. Обучение произношению на естественной речи - отдельная работа с выверенными парными текстами и аудио, разрешениями и новыми контрольными примерами.
