# Use Chechen Speech Check in your own project

Already making a story app, an audiobook, a voice model or a speech-recognition tool? You do not need to understand the internal data format to start. Open the source folder, double-click START_DEMO.cmd on Windows or run `python quickstart.py`, or use the [simple demo](README.md#1-try-it-in-five-minutes) or copy the prompt below into your coding assistant.

The app does not discover, connect to, modify or train your model by itself. The prompt tells **your own assistant** how to prepare a new private comparison with the model and recordings you authorize. Keep any existing production project unchanged. For example, listen to one version of a children's story, another with a proposed correction, and discover whether the word really sounds better without introducing another error.

## Copy this into your coding assistant (English)

```text
Help me use Chechen Speech Check in my own local speech project.
My project path: [MY_PROJECT_PATH].
Speech Check folder: [SPEECH_CHECK_FOLDER].
My speech model or existing rendered WAVs: [LOCAL_MODEL_OR_AUDIO_PATH].
My goal: check a few wrongly pronounced words in real sentences.

1. Read the Speech Check README, FEEDBACK.md, FORMATS.md and model/data licensing guidance. Inspect my own authorized local model, files and project instructions. Do not fetch models, datasets or recordings, expose a server, reveal credentials, or change the production project. Create a separate private work folder and run the tool's tests and bundled synthetic demo.
2. Select 3-5 short new sentences and one precise target word per sentence before hearing the comparison. Produce two matched WAVs (current version A and one proposed correction B) using my existing model, or use my already authorized WAVs. When the optional local MMS adapter (LOCAL_MODELS.md) fits my existing noncommercially authorized local model and dependencies, use its documented CLI; otherwise use the model's existing render method and the ordinary WAV importer. Keep text shown to listeners, original model revision, matched settings/seed and baseline WAVs. Do not invent missing rights or silently change written words.
3. Create a private manifest using prepare_dataset.py or its documented schema. Start the simple one-recording-at-a-time review on localhost with a fresh private journal. I or an authorized native speaker should listen and tap Correct, Incorrect or Skip; after the second answer the pair is saved automatically. Do not simulate human ratings or substitute ASR accuracy.
4. Keep everything local by default. Only configure optional feedback to a known collector if I explicitly choose and the listener consents to the described destination, future decisions and separate aggregate permission. Never send audio, source text, notes or tokens; the current collector prototype supports loopback, not a public service. The ordinary local review must work without feedback. If collecting, check delivery and withdrawal separately.
5. After review, show the actual matched improvements/regressions, skips and wording-specific cases. Use the private feedback/adaptive reports to rank experimental candidates or suggest the next listening test. Do not promote a candidate automatically, expose the blinded comparison early, or claim a verified correction from one example. If I have precomputed authorized ASR suggestions, use the separate offline human transcript-review form; transcription is not pronunciation review.
6. If I later request model training, first prepare a separate rights-checked dataset, independent full-transcript human review where applicable, a protected source-group split and a locked new listening evaluation. A private curation queue is not training admission. Do not train or modify production weights without those gates and my explicit approval.

Return a short result: which local workflow actually ran, where the private files are, what was tested, how to open the form, and what remains uncertain. If something is missing, identify the necessary next step rather than inventing results. Preserve every original model, recording and journal.
```

## Скопируй этот запрос в своего ИИ-помощника (русский)

```text
Помоги подключить Chechen Speech Check к моему локальному речевому проекту.
Путь к моему проекту: [MY_PROJECT_PATH].
Папка Speech Check: [SPEECH_CHECK_FOLDER].
Моя речевая модель или готовые WAV: [LOCAL_MODEL_OR_AUDIO_PATH].
Цель: проверить несколько слов, которые ИИ произносит неправильно в предложениях.

1. Прочитай README, FEEDBACK.md, FORMATS.md и правила лицензий. Изучи мои разрешённые локальные файлы и инструкции проекта. Не скачивай новые модели/датасеты/записи, не открывай сервер в интернет, не показывай секреты и не меняй рабочий проект. Создай отдельную приватную папку, запусти тесты и синтетическое демо.
2. Выбери 3–5 новых коротких фраз и заранее по одному выделенному слову в каждой. Подготовь две сопоставимые WAV: A — текущая озвучка, B — предполагаемое исправление. Используй мою модель или уже готовые разрешённые WAV. Если подходит дополнительный локальный адаптер MMS и у меня есть локальная модель, зависимости и некоммерческое разрешение, используй документированный CLI адаптера. Иначе воспользуйся имеющимся способом синтеза и обычным импортом WAV. Сохрани исходный отображаемый текст, версию модели, одинаковые настройки и seed, исходные WAV. Не придумывай разрешения и не переписывай написание слова молча.
3. Создай приватный манифест через prepare_dataset.py или описанный формат. Запусти короткую проверку по одной записи на localhost с новым приватным журналом. Я или разрешённый носитель слушаем и нажимаем «Верно», «Неверно» или «Пропустить»; после второго ответа пара сохраняется сама. Не имитируй человеческие оценки и не подменяй произношение точностью ASR.
4. По умолчанию всё оставь локально. Дополнительный сбор обратной связи включай только по моему явному выбору указанного адреса и с согласия участника на будущие оценки; разрешение на публичные сводные цифры отдельное. Не отправляй аудио, текст, примечания или секреты. Сейчас сборщик — локальный прототип, не публичный сервис. Локальное сохранение оценки должно работать и без отправки. Отдельно проверяй доставку, остановку и удаление.
5. После проверки покажи фактические улучшения, ухудшения, пропуски и спорные контексты. Используй приватный отчёт и рейтинг кандидатов, чтобы предложить следующий эксперимент. Не внедряй вариант автоматически, не раскрывай A/B до окончания слепой проверки и не объявляй единичный пример доказанным исправлением. Для готовых разрешённых гипотез ASR используй отдельную офлайн-форму ручного исправления расшифровок; это не оценка произношения.
6. Если потом попрошу обучить модель, сначала подготовь отдельно разрешённый набор, независимую полную проверку текста там, где она нужна, разделение по группам записей и новые закрытые фразы для оценки. Очередь кандидатов не является автоматическим допуском к обучению. Не обучай или не меняй рабочие веса без этих проверок и моего явного разрешения.

В конце кратко сообщи: что реально запущено, где приватные файлы, что проверено, как открыть форму и какие ограничения остаются. Если чего-то не хватает, назови конкретный следующий шаг, не придумывай результаты. Сохрани все оригинальные модели, записи и журналы.
```

## Minimal commands, if you prefer running them yourself

Open a terminal in the source folder. The simplest offline test uses dummy synthetic tones and keeps the demo ratings on your computer. Replace `python` with `py -3` on Windows or `python3` on Linux/macOS if necessary.

```console
python -B -m unittest discover -v
python quickstart.py --ratings ../csc-demo-ratings.jsonl --port 8780
```

The launcher opens http://127.0.0.1:8780/ (choose another free port if needed), select both dummy take verdicts, then in a second terminal:

```console
python analyze.py --dataset demo/manifest.json --ratings ../csc-demo-ratings.jsonl --out ../csc-demo-report.json
```

For real authorized paired recordings already rendered by your own model, create an `items.tsv` and two folders with matching `<id>.wav` files. Use the exact columns in [the manifest/import guide](README.md#2-compare-your-own-speech). Replace all example paths with your own **private** paths; use a new output directory.

```console
python prepare_dataset.py --items ../my-private/items.tsv --audio-a ../my-private/current-wavs --audio-b ../my-private/candidate-wavs --output ../my-private/new-listening-study
python quickstart.py --dataset ../my-private/new-listening-study/manifest.json --ratings ../my-private/new-ratings.jsonl --port 8780
python analyze.py --dataset ../my-private/new-listening-study/manifest.json --ratings ../my-private/new-ratings.jsonl --out ../my-private/new-report.json
```

The optional local MMS adapters and separate ASR human-review form are for pre-provisioned, authorized models and data. A licensed weight file or a listening permission is not automatically a voice-training permission. Software can remember what a human reviewer judged on a particular comparison; correcting a voice model or training new weights is independent work, with new native listening tests and separate operator approval.

Optional future private feedback is described in [FEEDBACK.md](FEEDBACK.md). No collector is required for basic listening. Never publish your private files, journals, config, tokens, model weights, raw notes or audio merely because this application has an MIT license.

## Import existing engine render lists

When two engines already emit file manifests, use the [paired-manifest bridge](PAIRED_MANIFEST_BRIDGE.md) instead of renaming WAVs. Both lists provide literal identical IDs/text, relative audio paths and a separate explicit Unicode target table. The bridge validates the exact ordinary local files in a dry-run, then calls the adjacent existing TSV importer to produce the same review format. Follow [engine export recipes](ENGINE_EXPORT_RECIPES.md) if you already use Piper or Transformers/VITS.

After human review, use an optional private tester receipt for aggregate mechanics/timing or the [local sealed regression gate](REGRESSION_GATE.md). Freeze expected assignments, protected baseline-correct controls, provenance and thresholds before listening; never substitute fabricated mechanics rows for human judgments. Keep raw datasets, receipts, hashes and model information private. No automatic external submission or model update.
