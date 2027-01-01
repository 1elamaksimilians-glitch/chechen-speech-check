# Optional private feedback loop

This is a **local development prototype**, not a hosted collection service. The ordinary listening tool is offline by default. A study operator can optionally run a second loopback process (collector) so that explicitly consenting listeners' newly saved decisions become available for private analysis without manual file transfers.

## Plain-language flow

| Step | What happens |
|---|---|
| Prepare | The developer has two authorized recordings of the same sentence for each target word. |
| Listen | The volunteer rates both versions independently: correct, incorrect or skip. The quick review shows one take at a time; the first choice opens the second and the second saves the pair locally before any optional delivery. |
| Choose | The volunteer can keep everything local. One explicit opt-in enables future saved-pair feedback for this specific study and configured destination. It does not send an earlier ratings history. |
| Deliver | If enabled, a small event is placed in a durable private queue and delivered to the configured loopback collector. Saved locally is not the same as delivered. |
| Learn what to retest | The collector retains the latest accepted decisions. A developer can immediately recompute the candidate ranking and retest hints from the received snapshot. This is feedback-driven prioritization, not gradient training or an updated voice model. |
| Evaluate again | The developer makes any changes separately and obtains new blind human judgments. Real model training requires independently authorized training data, separate batch work, and held-out verification. |

**По-русски:** разработчик готовит две озвучки одной фразы. Носитель слушает версии по одной и нажимает три простые кнопки; вторая оценка автоматически сохраняет пару на его компьютере по умолчанию. Если захочет, он один раз включает автоматическую обратную связь для конкретного исследования и сборщика. После этого новые сохранённые пары встают в локальную очередь и могут передаваться указанному приватному сборщику. Разработчик на основе последних решений обновляет рейтинг вариантов и выбирает, что проверить дальше. Веса модели не меняются; обучение и проверка качества - отдельная работа.

## What the optional sender can share

The feedback event is intentionally small:

- a study digest and study-scoped hashed contributor and item keys;
- a saved decision's revision, the two verdicts (including skip), event identifier, and explicit consent scope;
- when explicitly requested, a minimal withdrawal/tombstone request.

It does **not** contain WAV bytes, sentence or target text, voice, free-text notes, source filenames, raw manifest IDs, or the browser's raw reviewer ID. The collector already needs the exact lawful local study manifest to understand the hashed item keys. Hashed identifiers are pseudonymous, not guaranteed anonymized. Predictable IDs or other study information could make them linkable. Data recipients are responsible for private handling; a configured token is not proof of a real person's identity.

The ordinary journal, sender outbox SQLite state (adjacent to the ratings journal) and raw export remain private; the outbox may retain local reviewer/item identifiers, delivery and consent scope metadata for reliable recovery. The collector config also contains a local path and secret. These files are not the minimized wire event. The ordinary journal and raw export still have their original private format; they may contain raw IDs and notes and should not be confused with the minimal automatic event. The separate offline ASR transcript form is not part of this feedback sender. ASR review results may contain full human-written text and remain private; they are not automatically training data.

## Consent, stopping and withdrawal

- **Default:** automatic feedback is off. A locally saved pair must work without any collector, token, or network. A person can review without sharing at all.
- **Opt-in:** show the destination and actual field scope, and explicitly ask for private analysis permission covering future saved pairs for this study/configuration. A changed study, destination or token scope needs fresh consent. Authorization to publish an anonymized aggregate is an additional optional choice, not implied by participation.
- **Saving and delivery:** a complete saved pair (including skipped takes) may enter the queue only if feedback is active and the participant opted in for that save. Partial selections are local draft activity, not committed feedback. A skip stays a skip and is not counted as an error or evaluated pair. An accepted newer revision supersedes that participant's previous item decision; identical events are idempotent and stale or conflicting revisions/permission changes are rejected. Retries must not create more judgments. An interrupted or unavailable collector must not turn a local save into a failure.
- **Stop:** the participant can stop future automatic delivery and cancel queued unsent items. An already started network attempt may finish, so stopping is not a promise of retroactive deletion.
- **Request removal separately:** if prior feedback was delivered, the participant can explicitly request removal using the dedicated local control; it is not an implicit side effect of stopping. Display the removal request's delivery status separately. The collector's acceptance of a tombstone withdraws both consent scopes, removes the contributor's current ratings and previous rating-event hashes from its active database, and keeps a minimal revoked-key tombstone to prevent delayed retries from reactivating them. Do not promise that a locally clicked button deleted previously delivered records until acknowledgement is confirmed. An existing delivered permission scope is not silently broadened by a new flag. To change permission, stop first and choose new explicit consent; that creates a new scope and pseudonym for future saves. Old delivered feedback remains until a confirmed removal. Do not equate pseudonym counts with distinct people or silently re-enable a withdrawn participant. The sender can request removal only at the original matching configured collector; if you change the destination, you may need its original authorized config again to request removal of prior feedback. If unavailable, contact the responsible operator; deletion is not guaranteed by the current local control.
- **Already delivered/exported data:** deletion of earlier exported reports, files, offline copies, backups, or any previously published aggregates is **not** implemented as a universal guarantee. Acknowledgement from the local collector covers its active feedback records, not every copy someone may previously have made. Before inviting real external participants, define the responsible operator and withdrawal contact, expected retention for records/backups, how the operator identifies the participant's study key, how to remove controlled exports or rebuild aggregates, and what cannot be recalled. Do not solicit real remote contributions without a workable process and separately approved hosting/privacy design.

**For volunteers:** you can stop at any time, skip uncertain examples, and leave all answers local. The useful outcome is understanding what was checked, what still needs attention, and whether a candidate improves or regresses on a new set of recordings. There is no obligation to share and no payment or guaranteed model improvement. Optional public recognition needs separate affirmative permission; the prototype has no public profile or leaderboard.

## Local synthetic feedback trial (not public hosting)

The ordinary local-only startup remains in the [README](README.md). For optional feedback, use only the included dummy synthetic tone dataset to try two loopback processes. Keep the collector's generated per-study token, private config, database, sender journal, sender outbox and any reports outside the repository. Never share them in an issue, commit, message or public archive. The token for this synthetic loopback test is a temporary local secret, not a third-party API key.

Run these commands from the v0.2.3-alpha source folder with Python 3.10+ (`python3` on many Linux/macOS systems, or `py -3` on Windows if needed). Use a new private sibling folder and choose different unused ports if the examples are busy. Nothing uses a real speech corpus.

**Terminal 1 - collector.** Create a fresh private destination and a config for the bundled dummy study. The config has a randomly generated, throwaway local secret and local file location; keep it private. The initializer prints the study digest, not the token. Do not overwrite an existing study config.

```console
python -c "from pathlib import Path; Path('../csc-feedback-demo-private').mkdir()"
python feedback_collector.py init-config --dataset demo/manifest.json --out ../csc-feedback-demo-private/collector.json
python feedback_collector.py serve --config ../csc-feedback-demo-private/collector.json --db ../csc-feedback-demo-private/collector.sqlite3 --port 8770
```

**Terminal 2 - review sender.** Pass the same private collector config as the local token-file source; the sender selects the token matching this study. Without both feedback flags, the sender is offline and no feedback path is enabled.

```console
python server.py --dataset demo/manifest.json --ratings ../csc-feedback-demo-private/ratings.jsonl --port 8780 --feedback-endpoint http://127.0.0.1:8770/v1/events --feedback-token-file ../csc-feedback-demo-private/collector.json
```

Open **http://127.0.0.1:8780/** on the same computer. Start with one private demo decision if desired. The tones contain no speech; use dummy ratings only. The optional feedback card must identify the configured destination, state the fields sent, and allow you to keep the feedback off. Explicitly enable future private feedback only if you intend to test it; permission for eventual aggregate publication is separate and can remain off. In quick mode, choose the second take's verdict to save a new pair automatically; the first selection is only a local draft. Check the distinct local-save and delivery indications; an unavailable collector leaves the local decision intact. Previous answers are not backfilled automatically.

**Terminal 3 - developer.** Query the collector. Substitute the non-secret study digest printed by the initializer for `STUDY_DIGEST`; do not paste or print the token. Refresh the report after any new delivered answer.

```console
python feedback_collector.py status --config ../csc-feedback-demo-private/collector.json --db ../csc-feedback-demo-private/collector.sqlite3
python feedback_collector.py report --config ../csc-feedback-demo-private/collector.json --db ../csc-feedback-demo-private/collector.sqlite3 --study STUDY_DIGEST
```

The report is private. It recomputes from the currently accepted feedback in the database on request (no manual export needed); it is not an autonomous retraining process. The optional report output path must be a new private file. To inspect an explicit private export snapshot and compute a standalone ranking:

```console
python feedback_collector.py export --config ../csc-feedback-demo-private/collector.json --db ../csc-feedback-demo-private/collector.sqlite3 --study STUDY_DIGEST --out ../csc-feedback-demo-private/feedback-snapshot.jsonl
python adaptive.py report --dataset demo/manifest.json --ratings ../csc-feedback-demo-private/feedback-snapshot.jsonl
python adaptive.py select-preview --dataset demo/manifest.json --ratings ../csc-feedback-demo-private/feedback-snapshot.jsonl --item 01 --experimental
```

Replace the example item ID 01 with an exact reviewed item from your own local manifest; with no sufficient consistent evidence the experimental selector abstains, which is an expected result. The preview path is private. Use a new snapshot file for subsequent exports. The optional `--aggregate-permission-only` export filter limits the rows to participants who permitted aggregate reporting; the output is **still private raw decisions**, not a safe public report. Direct report avoids using stale exports after new feedback or withdrawal. A volunteer can stop future delivery and, separately, explicitly request removal of previously delivered data. Wait for the collector's acknowledgement before treating that removal as confirmed. Stop the sender and collector with Ctrl+C before managing their private files.

**Для пользователя:** запусти сборщик в первом терминале, форму проверки во втором и открой локальный адрес. Если оставишь автоматическую отправку выключенной, оценки только твои. Если явно включишь её, следующие сохранённые пары передаются сборщику. В третьем терминале разработчик запускает status/report по отпечатку исследования (не по секретному токену). Команды выше используют только искусственные сигналы для проверки механизма. Вероятно, после реального изменения модели её всё ещё потребуется долго и внимательно проверять, а не считать обученной по количеству отметок.

Both endpoints remain on 127.0.0.1. Do not expose either service with a reverse proxy, public tunnel, firewall exception, or Internet-facing host. No real public HTTP service, account-based sharing, or automatic remote model update is provided.

## Что показывать участнику

Короткая задача, понятный прогресс локальной проверки, число действительно оценённых пар, объём непроверенных случаев и список неясных/спорных мест помогают человеку понять, что его работа полезна. Указывайте отдельно: сохранено локально, в очереди, доставлено, ошибка доставки, отправка выключена. Не раскрывайте соответствие скрытых A/B во время слепой проверки. Не обещайте оплату, рейтинг в соцсетях или улучшение модели за каждое нажатие. Поощряйте честные пропуски и отрицательные результаты.

## Developer interpretation

A ranking recomputed on request from the latest authorized feedback suggests experiments, not automatic production changes. An immediate experimental retest may be proposed with at least one complete, consistent paired observation and no relevant conflict; otherwise abstain. A provisional preview is not a verified correction, and no model weights are updated. The rating tells which recorded variant was judged correct or incorrect in that context, not why or what linguistic rule will fix it. Notes stay local; no automatic inference of a corrected stress, phoneme or waveform follows. Paired results only compare matching text, target and actual WAVs with explicit labels; one reviewer is not universal ground truth. Skips, disagreements, duplicates, revisions and withdrawn participants must be handled distinctly. Preserve the baseline even when a candidate temporarily leads. An experimental preview must be explicit, not automatic playback or synthesis.

The optional `training_candidates.py` separately prepares a private manual curation queue from full human-reviewed ASR transcripts and explicit rights/split declarations. It cannot consume word-level feedback as training data and admits zero items to training. Training is a separate pipeline with a separately approved dataset, rights to train and distribute any derivative, fixed development/holdout cases, and human evaluation of new speech. Neither a feedback consent flag nor a correct target-word judgment authorizes model training or proves that a label is a target waveform. [Product and learning plan](V03_PRODUCT_AND_LEARNING_PLAN.md) · [Model plan](MODEL_DEVELOPMENT_PLAN.md) · [License guidance](LICENSE_MODELS.md) · [Study protocol](PILOT_PROTOCOL.md).

Independent adoption, real sustained usefulness, public hosting and improved model weights have not been established by the prototype. Local tests demonstrate a workflow, not linguistic accuracy or a production service.
