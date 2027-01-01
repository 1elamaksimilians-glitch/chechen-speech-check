'use strict';
const labels={
en:{adaptiveTitle:"What to test next",adaptiveCandidate:"promising candidates to retest",adaptiveRegression:"candidates with regression evidence",adaptiveNoGain:"candidates with no observed gain",adaptivePending:"candidates needing more evidence",adaptiveDisagreement:"candidates with disagreement",adaptiveHelp:"These counts group the same context and audio versions. They are exploratory candidates, not confirmed pronunciation fixes.",adaptiveUnavailable:"Priority report is unavailable; the paired results above remain valid.",quickTitle:"Help check pronunciation",quickIntro:"Listen to the highlighted word. Tap an answer. The next recording appears automatically. Stop whenever you like.",moreTools:"More tools and settings",quickModeBtn:"Quick review",advancedModeBtn:"Advanced review",reviewTools:"Find examples or set keyboard shortcuts",quickPrior:"This pair has already been saved. Re-review only if you intend to change it.",quickReopen:"Review again",quickRecording:"Recording",quickFirst:"Answer both recordings; the pair then saves automatically.",quickSecond:"First answer held in this browser for this session. This pair saves after the second.",quickBoth:"Both answers ready. Retry to save; nothing moved forward.",quickRestored:"Incomplete pair restored for this same session.",quickDiscarded:"The old session changed; listen to both recordings again.",quickStorage:"Incomplete answers are kept only on this page. Finish the pair before closing.",quickBackBtn:"Back to first recording",quickRetry:"Retry saving this pair",quickUnchanged:"Already saved with these answers. No duplicate was sent.",quickRepeat:"Re-reviewing a saved pair. Two explicit answers replace it only after saving.",impactTitle:"Your review helps",impactSaved:"saved pairs",impactCompared:"pairs with two judgments",impactChanged:"pairs with different judgments",impactFlagged:"words flagged for further review",impactNext:"Next: compare flagged words in another context before accepting a fix.",impactNoFlags:"Next: review more examples to find useful candidates.",impactDisclaimer:"These are observations for the next test. No model weights have been trained or changed by saving a rating.",finishBtn:"Finish for now · Results",feedbackTitle:"Optional feedback",feedbackDisclosure:"Only complete pairs saved after you opt in are sent: study and pseudonymous item/contributor identifiers, ratings (including skip), revision, consent and technical event identifiers. No voice, sentence text, notes or raw reviewer ID. The recipient may see network metadata.",feedbackPublic:"Optional: allow non-identifying public aggregate counts (choose before enabling).",feedbackAllow:"I allow automatic feedback for future saved answers.",feedbackPrivate:"Continue privately",feedbackShow:"Feedback options",feedbackStop:"Stop sharing",feedbackRetry:"Retry pending",feedbackRemove:"Request removal of sent feedback",feedbackRemoveConfirm:"Request removal of previously sent feedback from the displayed recipient? A minimal pseudonymous request is sent. Local ratings remain.",feedbackDestination:"Recipient",feedbackNoStorage:"Browser storage is unavailable; automatic feedback is disabled here. Answers stay local.",feedbackChecking:"Checking optional feedback availability. New answers stay local meanwhile.",feedbackNoEndpoint:"No recipient configured. Your answers stay on this computer.",feedbackLocal:"Private · local only",feedbackOn:"Automatic feedback on",feedbackPublicYes:"Public aggregate permission: allowed.",feedbackPublicNo:"Public aggregate permission: not allowed.",feedbackOff:"Automatic feedback off",feedbackUnavailable:"Could not verify the sharing state. New answers stay local. Check status again.",feedbackStopPending:"Stop request not yet confirmed. New answers from this page stay local; retry stopping to cancel any remaining pending items.",feedbackStopped:"Sharing stopped and unsent feedback cancelled. Already-started transmissions cannot be retracted.",feedbackLocalSaved:"Answer saved locally.",feedbackQueued:"Answer saved locally; feedback queued.",feedbackSent:"Answer saved locally; feedback acknowledged by the recipient.",feedbackFailed:"Answer saved locally; feedback could not be sent. Retry if you wish.",feedbackCancelled:"Answer saved locally; pending feedback cancelled.",feedbackPendingCount:"pending",feedbackSentCount:"acknowledged",feedbackErrorCount:"with error",feedbackCancelledCount:"cancelled",feedbackRemovePending:"Removal request pending.",feedbackRemoveSent:"Removal acknowledged by the configured recipient.",feedbackRemoveError:"Removal not acknowledged. You may retry.",feedbackOtherDest:"Other destinations are not covered by this request.",feedbackCheck:"Check status",feedbackOptError:"Could not confirm your choice. New answers stay local.",feedbackConsentOn:"Sharing enabled for future saves only. Earlier ratings were not queued.",feedbackRetrying:"Retry requested. Saved local answers are unchanged.",
 language:'Interface language',eyebrow:'Listening lab · blind A/B',heading:'How does the word sound?',intro:'Listen to both takes. Judge only the highlighted word, not the surrounding sentence.',reviewTab:'Review',reportTab:'Results',contribTab:'Manual data export',context:'Chechen · in context',loading:'Loading the local dataset…',retry:'Try again',skip:'Skip',correct:'Correct',incorrect:'Incorrect',take:'Take',legend:'Pronunciation of the highlighted word',listenHelp:'Play each recording before giving a correct or incorrect rating. Playback confirms only that the player started, not that anyone heard or understood the audio. Skip if unsure or unable to listen.',heard:'Playback started · rating available',notHeard:'Play audio to enable a rating, or skip.',priorHeard:'Previously rated; replay to change a binary rating.',audioError:'Cannot play this recording. Check its local file or choose Skip.',noteLabel:'Context note (optional)',noteHint:'Use this note for observations applying to both takes or other words. Use the per-take notes for a specific recording. No personal details.',sideNote:'Note for this take (optional)',prev:'Previous',next:'Next',save:'Save ratings & continue',saving:'Saving…',saved:'Saved.',pending:'Unsaved changes.',discard:'Leave this sentence without saving your changes?',complete:'All pairs saved. Skipped takes were not evaluated.',both:'Choose a rating for each take before saving.',playFirst:'Play this take first, or select Skip.',review:'Review',item:'Sentence',pairsSaved:'pairs saved',evaluable:'both evaluated',skipped:'with skips',unreviewed:'Unreviewed',all:'All pairs',withSkip:'With skips',withErrors:'With errors',filterLabel:'Filter examples',searchLabel:'Search target word',searchPlaceholder:'Search target word',searchBtn:'Find',jumpLabel:'Go to sentence number',jumpPlaceholder:'No.',jumpBtn:'Go',clearFilters:'Clear',matchCount:'matching pairs',jumpInvalid:'Enter a sentence number between 1 and the dataset size.',emptyFilter:'No pairs match the current filters.',source:'Target word',empty:'This dataset contains no sentences.',loadError:'Could not open the local dataset. Check the server and manifest, then retry.',saveError:'Could not save your ratings. Your selections are still here. Try again.',export:'Export my ratings · JSONL',exportError:'Could not download saved ratings. Try again.',reveal:'This reveals model A/B outcomes. Inspect it only when you are ready to end blinded review. Continue?',reviewerSettings:'Reviewer ID / restore progress',reviewerHelp:'This is a random pseudonym, not a password or real name. Keep the same browser and address, or retain your ID privately before changing either.',yourID:'Your ID',copyID:'Copy',restoreID:'Restore ID',restorePlaceholder:'32 hex characters',restoreBtn:'Use ID',idInvalid:'Enter a 32-character hexadecimal reviewer ID generated by this tool.',idCopied:'ID copied. Keep it private.',idSelect:'ID selected. Use your browser’s copy command.',idSwitch:'Switch the reviewer ID? The page will reload. Unsaved changes will be discarded.',privacy:'Runs locally. Ratings are linked to a random browser pseudonym, not an account.',temporary:'Browser storage is unavailable. Save your reviewer ID privately before closing to restore your progress.',
 stale:'The dataset or server session changed. This page can no longer submit ratings. Reload, check saved ratings, and listen again before rating.',studyChanged:'Dataset audio files changed on disk. Restore the original dataset, restart the server, and reload. Use a new journal if you want to review the changed audio.',revisionConflict:'A newer rating was saved elsewhere. Reload to see it; this draft was not saved. Do not retry the old choices blindly.',journalChanged:'The ratings journal changed outside this server. Stop and preserve it, then restart with the correct journal and reload.',reload:'Reload page',reloadDiscard:'Reload and discard unsaved ratings? Listen to the current session before rating again.',
 shortcutSettings:'Optional keyboard shortcuts',shortcutEnable:'Enable shortcuts only in the focus area',shortcutHelp:'Click or tab to the keyboard focus area to use the keys. Press Tab to leave. Click a key button to reassign it, then press the desired physical key; Escape cancels.',keyPad:'Keyboard focus area · click or tab here',resetKeys:'Reset keys',keyWait:'Press a new key; Escape cancels.',keyDuplicate:'That key is already assigned. Choose another.',keyUnsupported:'Choose a physical letter, number, bracket, punctuation or Enter key.',keySet:'Shortcut saved.',keyLeftPlay:'Play take 1',keyRightPlay:'Play take 2',keyLeftCorrect:'Take 1: correct',keyLeftIncorrect:'Take 1: incorrect',keyLeftSkip:'Take 1: skip',keyRightCorrect:'Take 2: correct',keyRightIncorrect:'Take 2: incorrect',keyRightSkip:'Take 2: skip',keySave:'Save and continue',keyPrev:'Previous',keyNext:'Next',
 reportTitle:'Study report',reportHelp:'Results apply to this study and its saved assessments, not the language as a whole. A skipped take does not count as an error. Follow-ups are hypotheses, not confirmed fixes.',refreshReport:'Refresh results',reportLoading:'Calculating saved assessments…',reportError:'Could not calculate the local report. Check the server and saved ratings.',reportDownload:'Download report JSON',reportPaired:'Comparable pairs',reportImproved:'B improved',reportRegressed:'B regressed',reportBothCorrect:'Both correct',reportBothIncorrect:'Both incorrect',reportSkipped:'Excluded with skip',reportA:'A correct',reportB:'B correct',reportDelta:'Change (percentage points)',reportQueue:'Candidate follow-up queue',reportQueueHelp:'These are observed examples worth reviewing again. No automatic pronunciation fixes are implied.',reportTarget:'Target',reportReason:'Reason for review',reportErrorsA:'Errors A',reportErrorsB:'Errors B',reportCases:'Items / assessed pairs',reportContrast:'Context contrast',reportItems:'Example IDs',reportMore:'more',reportOpen:'Open first item',reportEmptyQueue:'No follow-up candidates in the saved results.',reportLocalOnly:'This is a local report for the selected reviewer.',
 contribTitle:'Preview a data contribution',contribHelp:'Nothing is uploaded. You decide if and where to share a downloaded file. Check your rights to share any data. The file contains study-scoped pseudonymous identifiers, binary ratings and consent. It excludes recordings, sentence text, notes and raw reviewer IDs. Hashing does not guarantee anonymity.',contribConsent:'I choose to prepare this data for private analysis and understand that sharing is my separate decision.',contribPublic:'Separately allow the recipient to include non-identifying aggregate counts in public results (optional).',contribEligible:'Eligible pairs with two evaluated takes',contribSelect:'Select the individual pairs you permit for export. Target words are shown locally, not included in the exported file.',contribSelectAll:'Select all eligible',contribClear:'Clear selection',contribSelected:'selected',contribNoEligible:'No eligible pairs. Complete both evaluations on one or more items first; skips do not qualify.',contribPrev:'Previous page',contribNext:'Next page',previewContrib:'Generate local preview',downloadContrib:'Save previewed file',contribError:'Could not prepare the local contribution. Check your selections and server.',contribReady:'Review the exact package below. Nothing has been sent.',contribLoading:'Checking eligible, saved pairs…',contribNoPreview:'Generate a new preview after changing the consent or selected pairs.'
},
ru:{adaptiveTitle:"Что проверить дальше",adaptiveCandidate:"перспективных вариантов для повторной проверки",adaptiveRegression:"вариантов с признаками ухудшения",adaptiveNoGain:"вариантов без наблюдаемого улучшения",adaptivePending:"вариантов, где нужны дополнительные оценки",adaptiveDisagreement:"вариантов с разногласиями",adaptiveHelp:"Числа объединяют одинаковые контексты и версии аудио. Это кандидаты на повторную проверку, не подтверждённые исправления.",adaptiveUnavailable:"Очередь приоритетов недоступна; парные результаты выше от этого не меняются.",quickTitle:"Помоги проверить произношение",quickIntro:"Прослушай выделенное слово и нажми ответ. Следующая запись появится сама. Можно остановиться в любой момент.",moreTools:"Дополнительные инструменты и настройки",quickModeBtn:"Быстрая проверка",advancedModeBtn:"Расширенная проверка",reviewTools:"Найти пример или настроить клавиши",quickPrior:"Эта пара уже сохранена. Проверь заново, только если хочешь изменить оценку.",quickReopen:"Проверить заново",quickRecording:"Запись",quickFirst:"Ответь на обе записи — пара сохранится автоматически.",quickSecond:"Первый ответ сохранён в этом браузере для этого сеанса. Пара сохранится после второго.",quickBoth:"Оба ответа готовы. Повтори сохранение; переход ещё не выполнен.",quickRestored:"Незавершённая пара восстановлена для того же сеанса.",quickDiscarded:"Сеанс изменился. Прослушай обе записи заново.",quickStorage:"Незавершённые ответы хранятся только в этой странице. Закончи пару перед закрытием.",quickBackBtn:"Назад к первой записи",quickRetry:"Повторить сохранение пары",quickUnchanged:"Эти ответы уже сохранены. Повторно ничего не отправлено.",quickRepeat:"Повторная проверка сохранённой пары. Оба новых ответа заменят её только после сохранения.",impactTitle:"Твоя проверка помогает",impactSaved:"пар сохранено",impactCompared:"пар с двумя оценками",impactChanged:"пар с разными оценками",impactFlagged:"слов отмечено для перепроверки",impactNext:"Следующий шаг: проверить отмеченные слова в других контекстах, прежде чем принять исправление.",impactNoFlags:"Следующий шаг: проверить ещё примеры и найти полезные кандидаты.",impactDisclaimer:"Это наблюдения для следующей проверки. Сохранение оценки не обучает модель и не меняет её веса.",finishBtn:"Закончить на сегодня · Результаты",feedbackTitle:"Необязательная отправка оценок",feedbackDisclosure:"Отправляются только завершённые пары, сохранённые после согласия: идентификатор набора, псевдонимы примера и участника, оценки (включая пропуск), версия ответа, согласие и технический ID события. Голос, текст предложений, примечания и исходный ID проверяющего не отправляются. Получатель может видеть сетевые метаданные.",feedbackPublic:"Необязательно: разрешаю сводные публичные числа, не идентифицирующие участников (выбери до включения).",feedbackAllow:"Разрешаю автоматическую отправку новых сохранённых оценок.",feedbackPrivate:"Продолжить приватно",feedbackShow:"Настройки отправки",feedbackStop:"Остановить отправку",feedbackRetry:"Повторить ожидающую отправку",feedbackRemove:"Запросить удаление отправленных оценок",feedbackRemoveConfirm:"Запросить удаление ранее отправленных оценок у указанного получателя? Будет отправлен минимальный псевдонимизированный запрос. Локальные оценки сохранятся.",feedbackDestination:"Получатель",feedbackNoStorage:"Хранилище браузера недоступно; автоматическая отправка здесь отключена. Ответы остаются локально.",feedbackChecking:"Проверяем доступность отправки. Пока новые ответы остаются локально.",feedbackNoEndpoint:"Получатель не настроен. Ответы остаются на этом компьютере.",feedbackLocal:"Приватно · локально",feedbackOn:"Автоматическая отправка включена",feedbackPublicYes:"Публичные сводные числа разрешены.",feedbackPublicNo:"Публичные сводные числа не разрешены.",feedbackOff:"Автоматическая отправка выключена",feedbackUnavailable:"Не удалось проверить состояние согласия. Новые ответы остаются локально. Проверь статус ещё раз.",feedbackStopPending:"Остановка пока не подтверждена. Новые ответы с этой страницы остаются локально; повтори остановку, чтобы отменить оставшиеся ожидающие ответы.",feedbackStopped:"Отправка остановлена, неотправленные ответы отменены. Уже начатую передачу нельзя отозвать.",feedbackLocalSaved:"Ответ сохранён локально.",feedbackQueued:"Ответ сохранён локально; отправка в очереди.",feedbackSent:"Ответ сохранён локально; получатель подтвердил приём.",feedbackFailed:"Ответ сохранён локально; не удалось отправить. Можно повторить.",feedbackCancelled:"Ответ сохранён локально; ожидающая отправка отменена.",feedbackPendingCount:"ожидают",feedbackSentCount:"подтверждено",feedbackErrorCount:"с ошибкой",feedbackCancelledCount:"отменено",feedbackRemovePending:"Запрос удаления ожидает ответа.",feedbackRemoveSent:"Настроенный получатель подтвердил удаление.",feedbackRemoveError:"Удаление не подтверждено. Можно повторить запрос.",feedbackOtherDest:"Другие получатели не охвачены этим запросом.",feedbackCheck:"Проверить статус",feedbackOptError:"Не удалось подтвердить выбор. Новые ответы остаются локально.",feedbackConsentOn:"Отправка включена только для будущих сохранений. Прежние оценки не добавлены в очередь.",feedbackRetrying:"Повтор отправки запрошен. Локальные оценки не изменены.",
 language:'Язык интерфейса',eyebrow:'Лаборатория речи · слепой тест',heading:'Как звучит слово?',intro:'Послушай оба варианта. Оцени только выделенное слово, а не произношение всего предложения.',reviewTab:'Проверка',reportTab:'Результаты',contribTab:'Ручной экспорт данных',context:'Чеченский · слово в контексте',loading:'Открываем локальный набор…',retry:'Повторить',skip:'Пропустить',correct:'Верно',incorrect:'Неверно',take:'Вариант',legend:'Произношение выделенного слова',listenHelp:'Запусти каждую запись перед оценкой «верно» или «неверно». Запуск плеера не доказывает, что человек услышал или понял речь. Если сомневаешься или не можешь прослушать, выбери пропуск.',heard:'Воспроизведение началось · оценка доступна',notHeard:'Запусти запись или выбери пропуск.',priorHeard:'Ранее оценено; для изменения оценки прослушай заново.',audioError:'Не удалось воспроизвести запись. Проверь локальный файл или выбери «Пропустить».',noteLabel:'Примечание к контексту (необязательно)',noteHint:'Здесь указывай замечания по обоим вариантам или другим словам. Для конкретной записи используй примечание к варианту. Не указывай личные данные.',sideNote:'Примечание к этому варианту',prev:'Назад',next:'Вперёд',save:'Сохранить оценки и продолжить',saving:'Сохранение…',saved:'Сохранено.',pending:'Есть несохранённые оценки.',discard:'Перейти без сохранения изменений?',complete:'Все пары сохранены. Пропущенные записи не оценивались.',both:'До сохранения выбери оценку для каждого варианта.',playFirst:'Сначала воспроизведи этот вариант или выбери пропуск.',review:'Проверка',item:'Предложение',pairsSaved:'пар сохранено',evaluable:'оба оценены',skipped:'с пропусками',unreviewed:'Не проверено',all:'Все пары',withSkip:'С пропусками',withErrors:'С ошибками',filterLabel:'Фильтр примеров',searchLabel:'Поиск слова',searchPlaceholder:'Найти выделенное слово',searchBtn:'Найти',jumpLabel:'Перейти к номеру предложения',jumpPlaceholder:'№',jumpBtn:'Перейти',clearFilters:'Сбросить',matchCount:'подходящих пар',jumpInvalid:'Укажи номер предложения от 1 до размера набора.',emptyFilter:'Нет пар, подходящих под фильтр.',source:'Оцениваемое слово',empty:'В наборе нет предложений.',loadError:'Не удалось открыть локальные примеры. Проверь сервер и файл набора, затем повтори.',saveError:'Не удалось сохранить оценки. Выбранные ответы на месте. Попробуй ещё раз.',export:'Скачать оценки · JSONL',exportError:'Не удалось скачать оценки. Попробуй ещё раз.',reveal:'Здесь видны результаты моделей A/B. Открывай только когда готов закончить слепую проверку. Продолжить?',reviewerSettings:'ID проверяющего / восстановление прогресса',reviewerHelp:'Это случайный псевдоним, не пароль и не настоящее имя. Сохраняй тот же браузер и адрес или заранее сохрани свой ID в личном месте.',yourID:'Твой ID',copyID:'Скопировать',restoreID:'Восстановить ID',restorePlaceholder:'32 шестнадцатеричных символа',restoreBtn:'Использовать',idInvalid:'Введи 32 шестнадцатеричных символа ID, ранее созданного инструментом.',idCopied:'ID скопирован. Храни его приватно.',idSelect:'ID выделен. Используй команду копирования браузера.',idSwitch:'Сменить ID проверяющего? Страница перезагрузится. Несохранённые изменения будут сброшены.',privacy:'Всё работает локально. Оценки привязаны к случайному псевдониму браузера, а не к аккаунту.',temporary:'Хранилище браузера недоступно. Сохрани ID в личном месте перед закрытием, чтобы затем восстановить прогресс.',
 stale:'Набор данных или сеанс сервера изменился. С этой страницы нельзя отправлять оценки. Перезагрузи её, проверь сохранённые оценки и заново прослушай варианты.',studyChanged:'Аудиофайлы набора были изменены на диске. Восстанови исходный набор, перезапусти сервер и обнови страницу. Для изменённых записей используй новый журнал оценок.',revisionConflict:'Более новая оценка сохранена в другом месте. Перезагрузи страницу и проверь её. Текущий черновик не сохранён. Не повторяй старые ответы вслепую.',journalChanged:'Журнал оценок изменён вне этого сервера. Останови его, сохрани журнал и перезапусти с нужным файлом, затем обнови страницу.',reload:'Перезагрузить страницу',reloadDiscard:'Перезагрузить и сбросить несохранённые оценки? Перед оценкой нужно заново прослушать варианты.',
 shortcutSettings:'Необязательные горячие клавиши',shortcutEnable:'Включить клавиши только в области фокуса',shortcutHelp:'Нажми или перейди Tab в область клавиатурного фокуса. Tab позволяет выйти из неё. Чтобы изменить клавишу, нажми кнопку рядом с действием, затем нужную физическую клавишу; Escape отменяет.',keyPad:'Область клавиатурного фокуса · нажми сюда или Tab',resetKeys:'Сбросить клавиши',keyWait:'Нажми новую клавишу; Escape отменяет.',keyDuplicate:'Эта клавиша уже назначена. Выбери другую.',keyUnsupported:'Выбери физическую букву, цифру, скобку, знак пунктуации или Enter.',keySet:'Клавиша сохранена.',keyLeftPlay:'Слушать вариант 1',keyRightPlay:'Слушать вариант 2',keyLeftCorrect:'Вариант 1: верно',keyLeftIncorrect:'Вариант 1: неверно',keyLeftSkip:'Вариант 1: пропустить',keyRightCorrect:'Вариант 2: верно',keyRightIncorrect:'Вариант 2: неверно',keyRightSkip:'Вариант 2: пропустить',keySave:'Сохранить и продолжить',keyPrev:'Предыдущее',keyNext:'Следующее',
 reportTitle:'Отчёт исследования',reportHelp:'Результаты относятся к этому набору и сохранённым оценкам, а не ко всему языку. Пропуск не считается ошибкой. Предложения для повторной проверки — гипотезы, а не подтверждённые исправления.',refreshReport:'Обновить отчёт',reportLoading:'Считаем сохранённые оценки…',reportError:'Не удалось построить локальный отчёт. Проверь сервер и журнал.',reportDownload:'Скачать отчёт JSON',reportPaired:'Сопоставимых пар',reportImproved:'Улучшилось в B',reportRegressed:'Ухудшилось в B',reportBothCorrect:'Оба верны',reportBothIncorrect:'Оба неверны',reportSkipped:'Исключено из-за пропуска',reportA:'Верно в A',reportB:'Верно в B',reportDelta:'Изменение (проц. пункты)',reportQueue:'Кандидаты на повторную проверку',reportQueueHelp:'Это примеры, которые стоит проверить ещё раз. Автоматическое исправление произношения не подразумевается.',reportTarget:'Слово',reportReason:'Причина',reportErrorsA:'Ошибок A',reportErrorsB:'Ошибок B',reportCases:'Примеры / оценки',reportContrast:'Контраст контекстов',reportItems:'ID примеров',reportMore:'ещё',reportOpen:'Открыть первый пример',reportEmptyQueue:'В сохранённых результатах нет кандидатов.',reportLocalOnly:'Это локальный отчёт по выбранному проверяющему.',
 contribTitle:'Предпросмотр вклада в исследование',contribHelp:'Ничего не загружается в интернет. Ты сам решаешь, кому и куда передать скачанный файл. Проверь права на передачу данных. Файл содержит псевдонимизированные идентификаторы исследования, две оценки и согласие. В него не входят аудио, предложения, примечания или исходный ID проверяющего. Хеширование не гарантирует анонимность.',contribConsent:'Я выбираю подготовить эти данные для частного анализа и понимаю, что решение о передаче принимаю отдельно.',contribPublic:'Отдельно разрешаю получателю использовать сводные числа, не идентифицирующие участников, в публичных результатах (необязательно).',contribEligible:'Подходящие пары с двумя оценками',contribSelect:'Выбери пары, которые разрешаешь экспортировать. Выделенные слова видны только здесь и не входят в экспорт.',contribSelectAll:'Выбрать все подходящие',contribClear:'Снять выбор',contribSelected:'выбрано',contribNoEligible:'Нет подходящих пар. Сначала оцени оба варианта хотя бы в одном примере; пропущенные не подходят.',contribPrev:'Предыдущая страница',contribNext:'Следующая страница',previewContrib:'Сформировать локальный предпросмотр',downloadContrib:'Сохранить показанный файл',contribError:'Не удалось подготовить локальный вклад. Проверь выбранные пары и сервер.',contribReady:'Проверь точное содержимое файла ниже. Ничего не отправлено.',contribLoading:'Проверяем подходящие сохранённые пары…',contribNoPreview:'После изменения согласия или пар сформируй новый предпросмотр.'
}};
const $=id=>document.getElementById(id), sides=['left','right'], choices=['correct','incorrect','skip'];
let stored=true;
function get(k){try{return localStorage.getItem('csc1:'+k)}catch{stored=false;return null}}
function put(k,v){try{localStorage.setItem('csc1:'+k,v)}catch{stored=false}}
function randomID(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')}
const reviewerPattern=/^[a-f0-9]{32}$/;
let lang=get('language');if(!labels[lang])lang=(navigator.language||'').toLowerCase().startsWith('ru')?'ru':'en';
let reviewer=get('reviewer');if(!reviewerPattern.test(reviewer||'')){reviewer=randomID();put('reviewer',reviewer)}
const t=k=>labels[lang][k]??k, allowed=v=>choices.includes(v), rated=r=>!!r&&allowed(r.left)&&allowed(r.right), binary=v=>v==='correct'||v==='incorrect';
const token=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
let rows=[],pos=-1,dirty=false,busy=false,stale=false,exporting=false,msg='',isError=false,loadState='loading',players={},playState={},study='',epoch='',view='review',filter='all',query='',report=null,adaptiveReport=null,adaptiveUnavailable=false,adaptiveGen=0,reportBusy=false,reportState='',contribData=null,eligible=[],selected=new Set(),contribPage=0,contribBusy=false,contribStatus='';
let quickMode=get('mode')!=='advanced',quickSide='left',quickDraft={},quickEvidence={},quickReady=false,quickRestoreMessage='',quickRetryPending=false;
let feedbackState=null,feedbackVerified=false,feedbackIntent=false,feedbackBusy=false,feedbackGen=0,feedbackRefreshSeq=0,feedbackTimer=null,feedbackPanelOpen=true,feedbackNotice='',feedbackLast=null,feedbackStopUnconfirmed=false;
const itemKey=()=> 'item:'+study+':'+reviewer;
const params=()=>new URLSearchParams({reviewer,study,epoch});
const endpoint=name=>'/api/'+name+'?'+params();
const defaults={keyLeftPlay:'Digit1',keyRightPlay:'Digit2',keyLeftCorrect:'KeyQ',keyLeftIncorrect:'KeyW',keyLeftSkip:'KeyE',keyRightCorrect:'KeyA',keyRightIncorrect:'KeyS',keyRightSkip:'KeyD',keySave:'Enter',keyPrev:'BracketLeft',keyNext:'BracketRight'};
function validKey(code){return /^(Key[A-Z]|Digit[0-9]|Numpad[0-9]|BracketLeft|BracketRight|Enter|Minus|Equal|Comma|Period|Semicolon|Quote|Backslash|Slash)$/.test(code)}
function readKeys(){try{const k=JSON.parse(get('keys')||'null');if(k&&Object.keys(defaults).every(a=>validKey(k[a]))&&new Set(Object.keys(defaults).map(a=>k[a])).size===Object.keys(defaults).length)return Object.fromEntries(Object.keys(defaults).map(a=>[a,k[a]]))}catch{}return {...defaults}}
let keymap=readKeys(),shortcuts=get('shortcuts')==='on',captureKey=null,keyMsg='';
function labeled(tag,key,cls){const node=document.createElement(tag);node.dataset.l=key;node.textContent=t(key);if(cls)node.className=cls;return node}
function textNode(tag,text,cls){const node=document.createElement(tag);node.textContent=text==null?'—':String(text);if(cls)node.className=cls;return node}
function setStatus(id,key,error=false){const el=$(id);el.textContent=key?t(key):'';el.classList.toggle('error',error)}
function announce(k,error=false){msg=k;isError=error;setStatus('status',k,error)}
function keyName(code){return ({BracketLeft:'[',BracketRight:']',Minus:'-',Equal:'=',Comma:',',Period:'.',Semicolon:';',Quote:"'",Backslash:'\\',Slash:'/'})[code]??code.replace(/^Key|^Digit/,'').replace(/^Numpad/,'Num ')}
function renderKeys(){
 $('shortcutsEnabled').checked=shortcuts;
 $('keyMappings').replaceChildren();
 for(const action of Object.keys(defaults)){
   const box=document.createElement('div');box.className='keyMapping';
   const label=labeled('span',action),btn=textNode('button',captureKey===action?'…':keyName(keymap[action]));
   btn.type='button';btn.setAttribute('aria-label',t(action)+': '+keyName(keymap[action]));
   btn.addEventListener('click',()=>{captureKey=action;keyMsg='keyWait';renderKeys();$('keyMappings').querySelector('[data-action="'+action+'"]').focus()});
   btn.dataset.action=action;box.append(label,btn);$('keyMappings').append(box)
 }
 setStatus('keyStatus',keyMsg,keyMsg==='keyDuplicate'||keyMsg==='keyUnsupported')
}
function privacy(){ $('privacyStatus').textContent=stored?'':t('temporary');$('privacyStatus').classList.toggle('warn',!stored)}
function localize(){
 document.documentElement.lang=lang;$('lang').value=lang;
 document.querySelectorAll('[data-l]').forEach(x=>{x.textContent=t(x.dataset.l)});
 document.querySelectorAll('[data-p]').forEach(x=>{x.placeholder=t(x.dataset.p)});
 $('progress').setAttribute('aria-label',t('pairsSaved'));$('reviewView').setAttribute('aria-label',t('review'));
 $('reviewerID').value=reviewer;privacy();$('loading').textContent=t(loadState);renderKeys();updateProgress();updateAudioControls();announce(msg,isError);
 if(pos>=0&&$('sentence').querySelector('mark')){$('targetAnnouncement').textContent=t('source')+': '+$('sentence').querySelector('mark').textContent;}if(report)renderReport(report);renderAdaptive();renderContribution();updateQuickText();renderFeedback();updateImpact();lock()
}
function counts(){
 let saved=0,paired=0,skips=0;
 for(const r of rows)if(rated(r.ratings)){saved++;if(binary(r.ratings.left)&&binary(r.ratings.right))paired++;else skips++}
 return {saved,paired,skips,remaining:rows.length-saved}
}
function selectRows(kind=filter,search=query){
 return rows.filter(r=>{
  if(search&&!r.targetKey.includes(search))return false;
  const a=r.ratings;if(kind==='all')return true;if(kind==='unreviewed')return !rated(a);
  if(kind==='skip')return rated(a)&&(a.left==='skip'||a.right==='skip');
  return rated(a)&&(a.left==='incorrect'||a.right==='incorrect')
 }).map(r=>r.index)
}
function updateProgress(){
 const c=counts(),n=rows.length,list=selectRows();
 $('progress').max=Math.max(n,1);$('progress').value=c.saved;
 $('count').textContent=c.saved+' / '+n+' '+t('pairsSaved');$('position').textContent=pos>=0?t('item')+' '+(pos+1)+' / '+n:'';
 $('progressSummary').textContent=c.paired+' '+t('evaluable')+' · '+c.skips+' '+t('skipped')+' · '+c.remaining+' '+t('unreviewed');
 $('filterSummary').textContent=list.length+' / '+n+' '+t('matchCount');$('jump').max=Math.max(n,1);
}
function selection(){
 if(pos<0)return {};if(quickMode)return {...quickDraft};
 const r={note:$('note').value};
 for(const side of sides){r[side]=document.querySelector('input[name="'+side+'"]:checked')?.value??null;r['note_'+side]=$('note_'+side)?.value??''}
 return r
}
function previous(){return rows[pos]?.ratings??{}}
function eligibleBinary(side,value){return quickMode?(!binary(value)||!!quickEvidence[side]):(!binary(value)||!!playState[side]?.heard||previous()[side]===value)}
function validSelection(){const v=selection();return rated(v)&&sides.every(side=>eligibleBinary(side,v[side]))}
function markDirty(){
 if(stale||pos<0)return;
 const v=selection(),saved=previous();
 dirty=sides.some(k=>v[k]!==(saved[k]??null)||v['note_'+k]!==(saved['note_'+k]??''))||v.note!==(saved.note??'');
 announce(dirty?'pending':'');lock()
}
function updateAudioControls(){
 for(const side of sides){
  const state=playState[side],el=$('heard_'+side),h=$('audio_'+side);
  if(!state||!el)continue;
  const old=previous()[side],status=state.error?'audioError':state.heard?'heard':binary(old)?'priorHeard':'notHeard';
  el.textContent=t(status);el.className='heard'+(state.error?' bad':state.heard?' ok':'');
  if(h)h.setAttribute('aria-label',t('take')+' '+(side==='left'?1:2));
 }
}
function lock(){
 const off=busy||stale,valid=pos>=0&&!$('review').hidden;
 for(const side of sides){for(const x of $('samples').querySelectorAll('input[name="'+side+'"]'))x.disabled=off||!eligibleBinary(side,x.value);const note=$('note_'+side);if(note)note.disabled=off}
 $('note').disabled=off;$('lang').disabled=off;$('filter').disabled=off;$('search').disabled=off;$('jump').disabled=off;
 for(const id of ['searchForm','jumpForm'])for(const x of $(id).querySelectorAll('button'))x.disabled=off;
 $('clearFilters').disabled=off;
 const list=selectRows(),i=list.indexOf(pos);
 $('prev').disabled=off||!valid||i<=0;$('next').disabled=off||!valid||i<0||i===list.length-1;
 $('save').disabled=off||!valid||!validSelection()||(!dirty&&rated(previous()));$('save').textContent=t(busy?'saving':'save');
 $('keyPad').hidden=!shortcuts||!valid||view!=='review'||quickMode&&!quickReady;$('keyPad').disabled=off;
 $('reportTab').disabled=off||contribBusy||!rows.length;$('contribTab').disabled=off||contribBusy||!rows.length;
 $('reviewTab').disabled=busy||contribBusy;$('export').hidden=stale||!rows.length;
 $('contribConsent').disabled=contribBusy||stale;$('previewContrib').disabled=contribBusy||stale||!$('contribConsent').checked||!selected.size;
 $('downloadContrib').disabled=contribBusy||stale||!contribData;lockQuick();if(stale)renderFeedback();
}
function stop(){Object.values(players).forEach(p=>p.pause())}
function safeAudio(raw){const u=new URL(raw,location.href);if(u.origin!==location.origin||u.pathname!=='/api/audio'||u.searchParams.get('study')!==study||u.searchParams.get('epoch')!==epoch||u.searchParams.get('reviewer')!==reviewer)throw new Error('Invalid audio route');return u.href}
function staleResponseCode(code){
 stale=true;stop();for(const p of Object.values(players)){p.controls=false;p.removeAttribute('src');p.load()}
 $('reload').hidden=false;showView('review');announce(({study_changed:'studyChanged',revision_conflict:'revisionConflict',journal_changed:'journalChanged'})[code]??'stale',true);lock()
}
async function checkResponse(resp){
 if(resp.status===409){let code;try{code=(await resp.json()).code}catch{}staleResponseCode(code);return false}
 if(!resp.ok)throw new Error('HTTP '+resp.status);return true
}
function toggle(side){
 if(stale||busy||!players[side])return;const p=players[side];if(!p.paused){p.pause();return}
 p.play().catch(err=>{if(err?.name==='AbortError'||players[side]===p&&!p.paused)return;if(players[side]===p){playState[side].error=true;playState[side].heard=false;updateAudioControls();lock()}})
}
function makeAudio(side,index,row){
 const box=document.createElement('section');box.className='sample';
 const h=textNode('h2',t('take')+' '+(index+1));h.id='heading_'+side;box.setAttribute('aria-labelledby',h.id);
 const p=document.createElement('audio');p.id='audio_'+side;p.className='audio';p.controls=true;p.preload='metadata';p.setAttribute('aria-label',h.textContent);p.setAttribute('controlslist','nodownload');players[side]=p;
 const state={heard:false,error:false,started:false,baseline:0,seeking:false};playState[side]=state;
 const heardEl=textNode('p',t('notHeard'),'heard');heardEl.id='heard_'+side;heardEl.setAttribute('role','status');p.setAttribute('aria-describedby',heardEl.id);
 const alive=()=>!stale&&players[side]===p;
 p.addEventListener('play',()=>{if(!alive())return;for(const other of Object.values(players))if(other!==p)other.pause()});
 p.addEventListener('playing',()=>{if(!alive())return;state.started=true;state.baseline=p.currentTime;state.error=false;updateAudioControls()});
 p.addEventListener('seeking',()=>{if(!alive())return;state.seeking=true});
 p.addEventListener('seeked',()=>{if(!alive())return;state.seeking=false;state.baseline=p.currentTime});
 function time(){if(!alive()||state.seeking||state.error||!state.started||state.heard)return;if(p.currentTime>state.baseline+0.01&&p.readyState>=2){state.heard=true;updateAudioControls();lock()}}
 p.addEventListener('timeupdate',time);p.addEventListener('ended',time);p.addEventListener('pause',time);
 p.addEventListener('error',async()=>{if(!alive())return;state.heard=false;state.error=true;updateAudioControls();lock();try{const url=p.src;const r=await fetch(url,{method:'HEAD',cache:'no-store'});if(r.status===409){const detail=await fetch(url,{headers:{Range:'bytes=0-0'},cache:'no-store'});if(detail.status===409)await checkResponse(detail);else staleResponseCode()}}catch{}});
 p.src=safeAudio(row['audio_'+side]);
 const group=document.createElement('fieldset');group.className='choices';const legend=labeled('legend','legend');group.append(legend);
 for(const value of choices){const label=document.createElement('label');label.className='choice';const input=document.createElement('input');input.type='radio';input.name=side;input.value=value;input.checked=row.ratings?.[side]===value;const caption=labeled('span',value);input.addEventListener('change',markDirty);label.append(input,caption);group.append(label)}
 const noteBox=document.createElement('div');noteBox.className='note';const noteLabel=labeled('label','sideNote');noteLabel.htmlFor='note_'+side;noteLabel.id='noteLabel_'+side;const note=document.createElement('textarea');note.id='note_'+side;note.setAttribute('aria-labelledby',h.id+' '+noteLabel.id);note.rows=2;note.maxLength=1000;note.value=row.ratings?.['note_'+side]??'';note.addEventListener('input',markDirty);noteBox.append(noteLabel,note);
 box.append(h,p,heardEl,group,noteBox);return box
}
function renderRow(focus=false){
 stop();players={};playState={};$('samples').replaceChildren();$('quickPlayer').replaceChildren();$('quickHolder').hidden=!quickMode;$('advancedHolder').hidden=quickMode;
 const row=rows[pos];$('review').hidden=!row;$('emptyFilter').hidden=!!row;updateProgress();
 if(!row){updateImpact();lock();return}
 const chars=Array.from(row.text),mark=document.createElement('mark');mark.textContent=chars.slice(row.target_start,row.target_end).join('');mark.title=t('source');$('targetAnnouncement').textContent=t('source')+': '+mark.textContent;
 $('sentence').replaceChildren(document.createTextNode(chars.slice(0,row.target_start).join('')),mark,document.createTextNode(chars.slice(row.target_end).join('')));
 $('export').href=endpoint('export');if(quickMode){initQuick(row);renderQuickStep(focus)}else{
 for(const [index,side] of sides.entries())$('samples').append(makeAudio(side,index,row));
 $('note').value=row.ratings?.note??'';updateAudioControls();lock();
 if(focus){if(shortcuts)$('keyPad').focus({preventScroll:true});else $('sentence').focus({preventScroll:true})}}
 updateImpact();
}
function moveIndex(idx,focus=true){
 if(busy||stale||idx===pos||idx<0||idx>=rows.length)return;
 if(dirty&&!confirm(t('discard')))return;
 clearQuickPartial();pos=idx;put(itemKey(),String(rows[pos].id));dirty=false;announce('');renderRow(focus)
}
function moveRel(dir){const list=selectRows(),i=list.indexOf(pos);if(i+dir>=0&&i+dir<list.length)moveIndex(list[i+dir])}
function setFilter(kind,search){
 if(busy||stale)return false;
 if(dirty&&!confirm(t('discard')))return false;
 clearQuickPartial();dirty=false;filter=kind;query=search.trim().toLocaleLowerCase();$('filter').value=filter;$('search').value=search;
 const list=selectRows();if(!list.includes(pos))pos=list[0]??-1;if(pos>=0)put(itemKey(),rows[pos].id);
 announce('');renderRow();return true
}
function jumpTo(idx){
 if(busy||stale)return false;
 if(idx<0||idx>=rows.length||!Number.isInteger(idx)){announce('jumpInvalid',true);return false}
 if(dirty&&!confirm(t('discard')))return false;
 clearQuickPartial();filter='all';query='';$('filter').value=filter;$('search').value='';pos=idx;dirty=false;put(itemKey(),rows[pos].id);announce('');showView('review');renderRow(true);return true
}
async function load(){
 stop();rows=[];loadState='loading';$('loading').textContent=t(loadState);$('loading').hidden=false;$('retry').hidden=true;$('reviewContent').hidden=true;$('export').hidden=true;
 try{
  const resp=await fetch('/api/items?reviewer='+encodeURIComponent(reviewer),{cache:'no-store'});if(!await checkResponse(resp))return;
  const data=await resp.json();if(!Array.isArray(data.items)||!token(data.study)||!token(data.epoch))throw new Error('Invalid study');study=data.study;epoch=data.epoch;
  const ids=new Set();
  for(const [index,r] of data.items.entries()){
   if(!r||typeof r.id!=='string'||ids.has(r.id)||typeof r.text!=='string'||!Number.isInteger(r.target_start)||!Number.isInteger(r.target_end)||r.target_start<0||r.target_end<=r.target_start||r.target_end>Array.from(r.text).length||!Number.isSafeInteger(r.revision)||r.revision<0)throw new Error('Invalid item');
   ids.add(r.id);safeAudio(r.audio_left);safeAudio(r.audio_right);r.index=index;r.targetKey=Array.from(r.text).slice(r.target_start,r.target_end).join('').toLocaleLowerCase()
  }
  rows=data.items;if(!rows.length){loadState='empty';$('loading').textContent=t(loadState);return}
  pos=rows.findIndex(x=>String(x.id)===get(itemKey()));if(pos<0)pos=rows.findIndex(x=>!rated(x.ratings));if(pos<0)pos=0;
  $('reviewContent').hidden=false;$('loading').hidden=true;dirty=false;announce(counts().saved===rows.length?'complete':'');renderRow();privacy();initFeedback()
 }catch{rows=[];pos=-1;loadState='loadError';$('loading').textContent=t(loadState);$('retry').hidden=false;$('reviewContent').hidden=true;$('export').hidden=true;lock()}
}
async function save(){
 if(busy||stale||pos<0||(!dirty&&rated(previous())))return;
 const rating=selection();if(!rated(rating)){announce('both',true);return}if(!validSelection()){announce('playFirst',true);return}
 const row=rows[pos],orig=pos;busy=true;lock();
 try{
  const resp=await fetch('/api/rate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reviewer,study,epoch,id:row.id,revision:row.revision,feedback_enabled:feedbackMaySend(),...rating})});
  if(!await checkResponse(resp)||stale)return;
  const saved=await resp.json();if(saved.ok!==true||!Number.isSafeInteger(saved.revision)||saved.revision<=row.revision)throw new Error('Invalid revision');
  row.revision=saved.revision;row.ratings={...rating};dirty=false;clearQuickPartial();quickRetryPending=false;feedbackAfterSave(row,saved.feedback);report=null;adaptiveReport=null;adaptiveUnavailable=false;adaptiveGen++;renderAdaptive();eligible=[];selected.clear();invalidateContribution();
  const list=selectRows(),after=list.filter(i=>i>orig),wrap=list.filter(i=>i<orig),ordered=[...after,...wrap];let candidate;
  if(filter==='all')candidate=ordered.find(i=>!rated(rows[i].ratings))??orig;else candidate=ordered[0]??(list.includes(orig)?orig:-1);
  pos=candidate;if(pos>=0)put(itemKey(),rows[pos].id);renderRow(true);announce(counts().saved===rows.length?'complete':'saved')
 }catch{if(!stale){if(quickMode){quickRetryPending=true;persistQuickPartial();updateQuickText()}announce('saveError',true)}}finally{busy=false;lock();if(shortcuts&&!stale&&pos>=0&&view==='review')$('keyPad').focus({preventScroll:true})}
}
function saveBlob(data,name,type){const url=URL.createObjectURL(new Blob([data],{type})),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000)}
function showView(which){
 view=which;
 for(const name of ['review','report','contrib']){$(name+'View').hidden=which!==name;$(name+'Tab').classList.toggle('active',which===name);$(name+'Tab').setAttribute('aria-pressed',String(which===name))}
 if(which!=='review'){stop();$('toolsDisclosure').open=true}lock()
}
function pct(v){return typeof v==='number'&&Number.isFinite(v)?(100*v).toFixed(1)+'%':'—'}
function pp(v){return typeof v==='number'&&Number.isFinite(v)?(100*v).toFixed(1):'—'}
function metric(label,value){const d=document.createElement('div');d.className='metric';d.append(textNode('strong',value??'—'),textNode('span',t(label)));return d}
function renderReport(data){
 const el=$('reportBody');el.replaceChildren();if(!data)return;
 const pair=data.overall?.paired??{},grid=document.createElement('div');grid.className='summaryGrid';
 for(const [key,value] of [['reportPaired',pair.evaluable],['reportImproved',pair.b_improved],['reportRegressed',pair.b_regressed],['reportBothCorrect',pair.both_correct],['reportBothIncorrect',pair.both_incorrect],['reportSkipped',pair.excluded_with_skip],['reportA',pct(pair.a_correct_fraction)],['reportB',pct(pair.b_correct_fraction)],['reportDelta',pp(pair.net_delta)]])grid.append(metric(key,value));
 const download=labeled('button','reportDownload');download.type='button';download.addEventListener('click',()=>saveBlob(JSON.stringify(data,null,2)+'\n','speech-check-report.json','application/json'));
 el.append(labeled('p','reportLocalOnly','quiet small'),grid,download,labeled('h3','reportQueue','reportSubtitle'),labeled('p','reportQueueHelp','quiet small'));
 const queue=Array.isArray(data.review_queue)?data.review_queue:[];
 if(!queue.length){el.append(labeled('p','reportEmptyQueue','quiet'));return}
 const table=document.createElement('table'),head=document.createElement('thead'),hr=document.createElement('tr');
 for(const k of ['reportTarget','reportReason','reportErrorsA','reportErrorsB','reportCases','reportContrast','reportItems']){const th=labeled('th',k);th.scope='col';hr.append(th)}
 head.append(hr);table.append(head);const tbody=document.createElement('tbody');
 for(const q of queue){const tr=document.createElement('tr'),ids=Array.isArray(q.item_ids)?q.item_ids:[];
  for(const val of [q.target_key,q.reason,q.observed_errors_a,q.observed_errors_b,String(q.distinct_items??'—')+' / '+String(q.reviewed_pairs??'—'),q.contexts_with_observed_contrast])tr.append(textNode('td',Array.isArray(val)?val.join(', '):val));
  const cell=textNode('td',ids.slice(0,8).join(', ')+(ids.length>8?' +'+(ids.length-8)+' '+t('reportMore'):'')),idx=rows.findIndex(r=>r.id===ids[0]);if(idx>=0){cell.append(document.createElement('br'));const open=labeled('button','reportOpen');open.type='button';open.addEventListener('click',()=>jumpTo(idx));cell.append(open)}tr.append(cell);tbody.append(tr)
 }
 table.append(tbody);const wrap=document.createElement('div');wrap.className='tableWrap';wrap.append(table);el.append(wrap)
}
async function fetchReport(){
 const r=await fetch(endpoint('report'),{cache:'no-store'});if(!await checkResponse(r))return null;
 const data=await r.json();if(!data||typeof data!=='object'||!data.overall||!Array.isArray(data.review_queue))throw new Error('Invalid report');return data
}
async function loadReport(){
 if(stale||reportBusy)return;reportBusy=true;reportState='reportLoading';setStatus('reportStatus',reportState);$('refreshReport').disabled=true;
 try{const data=await fetchReport();if(!data||stale)return;report=data;renderReport(report);reportState='';setStatus('reportStatus','');loadAdaptive()}catch{reportState='reportError';setStatus('reportStatus',reportState,true)}finally{reportBusy=false;$('refreshReport').disabled=false}
}
function invalidateContribution(){contribData=null;$('downloadContrib').disabled=true}
function changeContrib(){if(!$('contribConsent').checked)publicAggregates=false;invalidateContribution();contribStatus='contribNoPreview';renderContribution()}
function renderContribution(){
 const container=$('contribOptions'),active=document.activeElement,focusKey=container.contains(active)?active.dataset.focus:null;container.replaceChildren();
 const consent=$('contribConsent').checked;
 if(eligible.length){
  const publicLabel=document.createElement('label');publicLabel.className='check';const publicOpt=document.createElement('input');publicOpt.id='publicAggregates';publicOpt.type='checkbox';publicOpt.dataset.focus='public';publicOpt.checked=publicAggregates;publicOpt.disabled=contribBusy||!consent||stale;publicOpt.addEventListener('change',()=>{publicAggregates=publicOpt.checked;changeContrib()});publicLabel.append(publicOpt,labeled('span','contribPublic'));container.append(publicLabel,textNode('p',t('contribEligible')+': '+eligible.length+' · '+selected.size+' '+t('contribSelected'),'quiet small'),labeled('p','contribSelect','quiet small'));
  const all=labeled('button','contribSelectAll'),none=labeled('button','contribClear');all.type=none.type='button';all.dataset.focus='all';none.dataset.focus='clear';all.disabled=none.disabled=contribBusy||!consent;all.addEventListener('click',()=>{selected=new Set(eligible);changeContrib()});none.addEventListener('click',()=>{selected.clear();changeContrib()});const buttons=document.createElement('div');buttons.className='nav';buttons.append(all,none);container.append(buttons);
  const items=document.createElement('div');items.className='keyMappings';const size=50,max=Math.max(0,Math.ceil(eligible.length/size)-1);contribPage=Math.min(contribPage,max);
  for(const id of eligible.slice(contribPage*size,(contribPage+1)*size)){const label=document.createElement('label');label.className='check';const x=document.createElement('input');x.type='checkbox';x.dataset.focus='item:'+id;x.checked=selected.has(id);x.disabled=contribBusy||!consent;x.addEventListener('change',()=>{if(x.checked)selected.add(id);else selected.delete(id);changeContrib()});const local=rows.find(r=>r.id===id);label.append(x,textNode('span',id+(local?' · '+Array.from(local.text).slice(local.target_start,local.target_end).join(''):'')));items.append(label)}
  const pag=document.createElement('div');pag.className='nav';const prev=labeled('button','contribPrev'),next=labeled('button','contribNext');prev.type=next.type='button';prev.dataset.focus='prev';next.dataset.focus='next';prev.disabled=contribPage===0;next.disabled=contribPage===max;prev.addEventListener('click',()=>{contribPage--;renderContribution()});next.addEventListener('click',()=>{contribPage++;renderContribution()});pag.append(prev,textNode('span',(contribPage+1)+' / '+(max+1)),next);container.append(items,pag);
 }else container.append(labeled('p','contribNoEligible','quiet small'));
 setStatus('contribStatus',contribStatus,contribStatus==='contribError');
 $('contribBody').replaceChildren();if(contribData){const pre=textNode('pre',contribData,'preview');pre.tabIndex=0;$('contribBody').append(pre)}
 if(focusKey){const replacement=Array.from(container.querySelectorAll('[data-focus]')).find(el=>el.dataset.focus===focusKey);if(replacement&&!replacement.disabled)replacement.focus({preventScroll:true})}
 lock()
}
let publicAggregates=false;
async function loadContribution(){
 if(stale||contribBusy)return;contribBusy=true;contribStatus='contribLoading';invalidateContribution();selected.clear();eligible=[];contribPage=0;publicAggregates=false;$('contribConsent').checked=false;renderContribution();
 try{const d=await fetchReport();if(!d||stale)return;const allowedIds=new Set(rows.map(r=>r.id));eligible=Array.isArray(d.contribution_eligible_item_ids)?[...new Set(d.contribution_eligible_item_ids.filter(x=>typeof x==='string'&&allowedIds.has(x)))]:[];contribStatus=''}catch{contribStatus='contribError'}finally{contribBusy=false;renderContribution()}
}
function exactKeys(v,keys){return v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k))}
function fromHex(s){return Uint8Array.from(s.match(/../g),x=>parseInt(x,16))}
async function hashParts(...parts){const bytes=new Uint8Array(parts.reduce((n,x)=>n+x.length,0));let at=0;for(const p of parts){bytes.set(p,at);at+=p.length}const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));return Array.from(digest,b=>b.toString(16).padStart(2,'0')).join('')}
async function safePackage(v,ids,key,consent){const bad=()=>{throw new Error('Invalid contribution package')};if(!exactKeys(v,['schema_version','kind','study','contributor','consent','items'])||v.schema_version!==1||v.kind!=='chechen-speech-check-contribution'||v.study!==study||!token(v.contributor)||!exactKeys(v.consent,['version','private_analysis','public_aggregates'])||v.consent.version!==1||v.consent.private_analysis!==true||v.consent.public_aggregates!==consent.public_aggregates||!Array.isArray(v.items)||v.items.length!==ids.length)bad();const enc=new TextEncoder(),digest=fromHex(study);if(v.contributor!==await hashParts(enc.encode('csc-contribution-v1\0'),digest,fromHex(key)))bad();const expected=new Set();for(let i=0;i<ids.length;i+=128){const hashes=await Promise.all(ids.slice(i,i+128).map(id=>hashParts(enc.encode('csc-item-v1\0'),digest,enc.encode(id))));for(const h of hashes)expected.add(h)}const items=[];for(const item of v.items){if(!exactKeys(item,['item_key','a','b'])||!token(item.item_key)||!expected.delete(item.item_key)||!binary(item.a)||!binary(item.b))bad();items.push({item_key:item.item_key,a:item.a,b:item.b})}if(expected.size)bad();return{schema_version:1,kind:'chechen-speech-check-contribution',study,contributor:v.contributor,consent:{version:1,private_analysis:true,public_aggregates:consent.public_aggregates},items}}
async function previewContribution(){
 if(stale||contribBusy||!$('contribConsent').checked||!selected.size)return;
 invalidateContribution();contribBusy=true;renderContribution();
 const k='contributor:'+study+':'+reviewer;let contributor_key=get(k);if(!reviewerPattern.test(contributor_key||'')){contributor_key=randomID();put(k,contributor_key)}
 try{
  const consent={version:1,private_analysis:true,public_aggregates:publicAggregates},selected_ids=eligible.filter(i=>selected.has(i));
  const r=await fetch('/api/contribution',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reviewer,study,epoch,selected_ids,contributor_key,consent})});
  if(!await checkResponse(r)||stale)return;
  const packageData=await safePackage(await r.json(),selected_ids,contributor_key,consent);
  contribData=JSON.stringify(packageData,null,2)+'\n';contribStatus='contribReady'
 }catch{contribStatus='contribError'}finally{contribBusy=false;renderContribution();privacy()}
}
function useKey(action){
 if(quickMode){if(action==='keyLeftPlay'||action==='keyRightPlay')toggle(quickSide);else if(action==='keySave'&&quickRetryPending)save();else if(action==='keyPrev'&&quickSide==='right')quickBack();else{const m=action.match(/^key(Left|Right)(Correct|Incorrect|Skip)$/);if(m)quickAnswer(m[2].toLowerCase())}return}
 if(action==='keyLeftPlay')toggle('left');else if(action==='keyRightPlay')toggle('right');
 else if(action==='keySave')save();else if(action==='keyPrev')moveRel(-1);else if(action==='keyNext')moveRel(1);
 else{const match=action.match(/^key(Left|Right)(Correct|Incorrect|Skip)$/);if(match){const side=match[1].toLowerCase(),value=match[2].toLowerCase(),input=document.querySelector('input[name="'+side+'"][value="'+value+'"]');if(input&&!input.disabled)input.click();else announce('playFirst',true)}}
}
document.addEventListener('keydown',e=>{
 if(captureKey&&e.target.dataset?.action===captureKey){if(e.key==='Escape'){captureKey=null;keyMsg='';renderKeys();return}if(e.key==='Tab')return;e.preventDefault();e.stopPropagation();if(e.repeat)return;
  if(!validKey(e.code)||e.ctrlKey||e.altKey||e.shiftKey||e.metaKey){keyMsg='keyUnsupported';setStatus('keyStatus',keyMsg,true);return}
  if(Object.keys(keymap).some(a=>a!==captureKey&&keymap[a]===e.code)){keyMsg='keyDuplicate';setStatus('keyStatus',keyMsg,true);return}
  const action=captureKey;keymap[action]=e.code;put('keys',JSON.stringify(keymap));captureKey=null;keyMsg='keySet';renderKeys();$('keyMappings').querySelector('[data-action="'+action+'"]').focus();return
 }
 if(!shortcuts||stale||busy||view!=='review'||pos<0||document.activeElement!==$('keyPad')||e.defaultPrevented||e.repeat||e.ctrlKey||e.shiftKey||e.altKey||e.metaKey)return;
 const action=Object.keys(keymap).find(k=>keymap[k]===e.code);if(action){e.preventDefault();useKey(action)}
});
$('lang').addEventListener('change',()=>{lang=$('lang').value;put('language',lang);localize();for(const [i,side] of sides.entries()){const h=$('heading_'+side);if(h)h.textContent=t('take')+' '+(i+1)}});
$('shortcutsEnabled').addEventListener('change',()=>{shortcuts=$('shortcutsEnabled').checked;put('shortcuts',shortcuts?'on':'off');lock();if(shortcuts)$('keyPad').focus({preventScroll:true})});
$('resetKeys').addEventListener('click',()=>{keymap={...defaults};captureKey=null;put('keys',JSON.stringify(keymap));keyMsg='keySet';renderKeys()});
$('note').addEventListener('input',markDirty);$('retry').addEventListener('click',load);$('prev').addEventListener('click',()=>moveRel(-1));$('next').addEventListener('click',()=>moveRel(1));$('save').addEventListener('click',save);
$('filter').addEventListener('change',()=>{if(!setFilter($('filter').value,query))$('filter').value=filter});
$('searchForm').addEventListener('submit',e=>{e.preventDefault();if(!setFilter(filter,$('search').value))$('search').value=query});
$('jumpForm').addEventListener('submit',e=>{e.preventDefault();const n=Number($('jump').value);if(jumpTo(n-1))$('jump').value=''});
$('clearFilters').addEventListener('click',()=>setFilter('all',''));
$('reviewTab').addEventListener('click',()=>showView('review'));
function openResults(){if(stale||busy)return;if(view!=='report'&&!confirm(t('reveal')))return;showView('report');loadReport()}
$('reportTab').addEventListener('click',openResults);$('finishBtn').addEventListener('click',openResults);
$('refreshReport').addEventListener('click',loadReport);
$('contribTab').addEventListener('click',()=>{if(stale||busy)return;if(view!=='contrib'&&!confirm(t('reveal')))return;showView('contrib');loadContribution()});
$('contribConsent').addEventListener('change',changeContrib);$('previewContrib').addEventListener('click',previewContribution);
$('downloadContrib').addEventListener('click',()=>{if(!stale&&contribData)saveBlob(contribData,'speech-check-contribution.json','application/json')});
$('copyID').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(reviewer);setStatus('idStatus','idCopied')}catch{$('reviewerID').select();setStatus('idStatus','idSelect')}});
$('restoreBtn').addEventListener('click',()=>{
 const next=$('restoreID').value.trim().toLowerCase();if(!reviewerPattern.test(next)){setStatus('idStatus','idInvalid',true);return}if(next===reviewer){$('restoreID').value='';return}
 if(busy||contribBusy||reportBusy||!confirm(t('idSwitch')))return;dirty=false;reviewer=next;put('reviewer',reviewer);
 if(stored)location.reload();else{rows=[];pos=-1;report=null;stale=false;filter='all';query='';$('filter').value='all';$('search').value='';$('reviewerID').value=reviewer;$('reload').hidden=true;showView('review');load()}
});
$('export').addEventListener('click',async e=>{e.preventDefault();if(stale||busy||exporting||!confirm(t('reveal')))return;exporting=true;try{const r=await fetch(endpoint('export'),{cache:'no-store'});if(await checkResponse(r))saveBlob(await r.text(),'ratings.jsonl','application/x-ndjson')}catch{announce('exportError',true)}finally{exporting=false}});
$('reload').addEventListener('click',()=>{if(dirty&&!confirm(t('reloadDiscard')))return;dirty=false;busy=false;location.reload()});
window.addEventListener('beforeunload',e=>{if(dirty||busy){e.preventDefault();e.returnValue=''}});

function quickKey(){return 'quick-draft:'+study+':'+reviewer}
function clearQuickPartial(){if(!study)return;try{localStorage.removeItem('csc1:'+quickKey())}catch{stored=false}}
function persistQuickPartial(){
 if(!quickMode||pos<0||!study||!allowed(quickDraft.left)&&!allowed(quickDraft.right))return;
 const row=rows[pos];put(itemKey(),row.id);put(quickKey(),JSON.stringify({study,epoch,id:row.id,revision:row.revision,left:quickDraft.left,right:quickDraft.right,heard_left:!!quickEvidence.left,heard_right:!!quickEvidence.right,side:quickSide}))
}
function initQuick(row){
 quickSide='left';quickDraft={left:null,right:null,note:row.ratings?.note??'',note_left:row.ratings?.note_left??'',note_right:row.ratings?.note_right??''};quickEvidence={left:false,right:false};quickReady=!rated(row.ratings);quickRetryPending=false;quickRestoreMessage='';
 const raw=get(quickKey());if(raw)try{
   const d=JSON.parse(raw);
   if(d.study!==study||d.epoch!==epoch||d.id!==row.id||d.revision!==row.revision||!['left','right'].includes(d.side)||!allowed(d.left)||d.right!==null&&!allowed(d.right)||binary(d.left)&&d.heard_left!==true||binary(d.right)&&d.heard_right!==true)throw Error('Old draft');
   quickDraft.left=d.left;quickDraft.right=d.right;quickEvidence={left:d.heard_left===true,right:d.heard_right===true};quickSide=d.side;quickReady=true;quickRetryPending=rated(quickDraft);quickRestoreMessage='quickRestored';dirty=true
 }catch{clearQuickPartial();quickRestoreMessage='quickDiscarded'}
}
function updateQuickText(){
 $('quickModeBtn').setAttribute('aria-pressed',String(quickMode));$('advancedModeBtn').setAttribute('aria-pressed',String(!quickMode));
 $('quickHolder').querySelector('.quickAnswers').setAttribute('aria-label',t('legend'));$('quickTake').textContent=t('quickRecording')+' '+(quickSide==='left'?1:2)+' / 2';
 let k=quickRetryPending?'quickBoth':quickRestoreMessage|| (quickSide==='right'?'quickSecond':rated(previous())?'quickRepeat':'quickFirst');
 $('quickPartial').textContent=t(k)+(quickSide==='right'&&!stored?' '+t('quickStorage'):'');
}
function quickCanAnswer(value){
 return quickReady&&!busy&&!stale&&!quickRetryPending&&(!binary(value)||(!playState[quickSide]?.error&&(!!playState[quickSide]?.heard||!!quickEvidence[quickSide])))
}
function lockQuick(){
 const valid=quickMode&&pos>=0&&!$('review').hidden;
 $('quickPrior').hidden=!valid||quickReady;$('quickActive').hidden=!valid||!quickReady;
 $('quickReopen').disabled=busy||stale;$('quickBackBtn').hidden=quickSide!=='right';$('quickBackBtn').disabled=busy||stale;
 $('quickRetry').hidden=!quickRetryPending;$('quickRetry').disabled=busy||stale||!validSelection();
 for(const b of document.querySelectorAll('[data-quick-rate]'))b.disabled=!valid||!quickCanAnswer(b.dataset.quickRate)
 $('quickModeBtn').disabled=busy||stale;$('advancedModeBtn').disabled=busy||stale
}
function renderQuickStep(focus=false){
 stop();players={};playState={};$('quickPlayer').replaceChildren();updateQuickText();lockQuick();
 if(!quickReady||pos<0){if(focus)$('quickReopen').focus({preventScroll:true});return}
 const box=makeAudio(quickSide,quickSide==='left'?0:1,rows[pos]);
 box.querySelector('fieldset')?.remove();box.querySelector('.note')?.remove();box.querySelector('h2')?.remove();
 box.removeAttribute('aria-labelledby');box.setAttribute('aria-label',t('quickRecording')+' '+(quickSide==='left'?1:2));
 $('quickPlayer').append(box);updateAudioControls();lock();
 if(focus){if(shortcuts)$('keyPad').focus({preventScroll:true});else $('quickTake').focus({preventScroll:true})}
}
function switchMode(quick){
 if(quick===quickMode||busy||stale)return;
 if(dirty&&!confirm(t('discard')))return;
 clearQuickPartial();dirty=false;quickMode=quick;put('mode',quick?'quick':'advanced');announce('');showView('review');renderRow(true)
}
function quickReopen(){
 if(!quickMode||busy||stale||pos<0)return;quickReady=true;quickRestoreMessage='';quickSide='left';renderQuickStep(true)
}
function quickBack(){
 if(!quickMode||quickSide!=='right'||busy||stale)return;
 quickDraft.right=null;quickRetryPending=false;quickSide='left';quickRestoreMessage='';dirty=true;announce('pending');persistQuickPartial();renderQuickStep(true)
}
function quickAdvanceUnchanged(){
 const prior=pos,xs=selectRows(),ordered=[...xs.filter(i=>i>prior),...xs.filter(i=>i<prior)];
 clearQuickPartial();dirty=false;quickRetryPending=false;pos=ordered.find(i=>!rated(rows[i].ratings))??prior;
 if(pos>=0)put(itemKey(),rows[pos].id);renderRow(true);announce('quickUnchanged')
}
function quickAnswer(value){
 if(!quickMode||pos<0||!allowed(value)||!quickCanAnswer(value))return;
 const side=quickSide;quickEvidence[side]=binary(value)&&(!!playState[side]?.heard||!!quickEvidence[side]);quickDraft[side]=value;quickRestoreMessage='';
 if(side==='left'){quickDraft.right=null;quickSide='right';markDirty();persistQuickPartial();renderQuickStep(true);return}
 markDirty();persistQuickPartial();if(!dirty&&rated(previous())){quickAdvanceUnchanged();return}
 quickRetryPending=true;updateQuickText();lockQuick();save()
}
function updateImpact(){
 const c=counts(),targets=new Set();let contrast=0;
 for(const r of rows){const a=r.ratings;if(!rated(a))continue;if(a.left==='incorrect'||a.right==='incorrect')targets.add(r.targetKey);if(binary(a.left)&&binary(a.right)&&a.left!==a.right)contrast++}
 $('impactStatus').textContent=c.saved+' '+t('impactSaved')+' · '+c.paired+' '+t('impactCompared')+' · '+contrast+' '+t('impactChanged')+' · '+targets.size+' '+t('impactFlagged');
 $('impactNext').textContent=t(targets.size?'impactNext':'impactNoFlags');$('finishBtn').hidden=!c.saved;
}
$('quickModeBtn').addEventListener('click',()=>switchMode(true));$('advancedModeBtn').addEventListener('click',()=>switchMode(false));
$('quickReopen').addEventListener('click',quickReopen);$('quickBackBtn').addEventListener('click',quickBack);
$('quickRetry').addEventListener('click',()=>{if(quickRetryPending)save()});
for(const b of document.querySelectorAll('[data-quick-rate]'))b.addEventListener('click',()=>quickAnswer(b.dataset.quickRate));

const feedbackKey=type=>'feedback-'+type+':'+study+':'+reviewer+':1';
function localStop(){return !!study&&get(feedbackKey('stop'))==='yes'}
function effectiveConsent(){return !!(feedbackState?.configured&&feedbackState.consent?.active===true&&feedbackState.consent?.version===1&&feedbackState.consent.private_analysis===true)}
function feedbackMaySend(){return stored&&!stale&&feedbackVerified&&feedbackIntent&&!localStop()&&effectiveConsent()}
function validFeedbackStatus(d){
 return d&&typeof d.configured==='boolean'&&(!d.configured||typeof d.destination==='string'&&d.destination.trim())&&d.consent&&d.consent.version===1&&typeof d.consent.active==='boolean'&&typeof d.consent.private_analysis==='boolean'&&typeof d.consent.public_aggregates==='boolean'&&d.counts&&['pending','sent','error','cancelled'].every(k=>Number.isSafeInteger(d.counts[k])&&d.counts[k]>=0)
}
function updateFeedbackText(el,value){if(el.textContent!==value)el.textContent=value}
function renderFeedback(){
 const card=$('feedbackCard');card.hidden=!study;
 const configured=feedbackState?.configured===true,active=effectiveConsent(),on=feedbackMaySend(),counts=feedbackState?.counts??{},removal=feedbackState?.removal??{};
 const canChoose=stored&&configured&&feedbackVerified&&!active&&!feedbackStopUnconfirmed&&!stale;
 $('feedbackChoices').hidden=!canChoose||!feedbackPanelOpen;
 $('feedbackShow').hidden=!canChoose||feedbackPanelOpen;$('feedbackAllow').checked=on;
 $('feedbackAllow').disabled=feedbackBusy||!canChoose;$('feedbackPublic').disabled=feedbackBusy||!canChoose;
 $('feedbackPrivate').disabled=feedbackBusy;$('feedbackShow').disabled=feedbackBusy;
 $('feedbackStop').hidden=!(configured&&(active||feedbackStopUnconfirmed));$('feedbackStop').disabled=feedbackBusy||stale;
 $('feedbackRetry').hidden=!(on&&(counts.pending||counts.error));$('feedbackRetry').disabled=feedbackBusy||stale;
 const scopes=Array.isArray(removal.eligible_scopes)?removal.eligible_scopes.length:Number(removal.eligible_scopes??0);
 $('feedbackRemove').hidden=!(configured&&feedbackVerified&&!active&&!feedbackStopUnconfirmed&&!stale&&(scopes>0||removal.error>0||counts.sent>0&&!removal.sent));$('feedbackRemove').disabled=feedbackBusy||!!removal.pending;
 $('feedbackCheck').hidden=feedbackVerified&&!feedbackStopUnconfirmed;$('feedbackCheck').disabled=feedbackBusy||stale;
 updateFeedbackText($('feedbackDestination'),configured?t('feedbackDestination')+': '+feedbackState.destination:'');
 updateFeedbackText($('feedbackBadge'),t(on?'feedbackOn':configured?'feedbackOff':'feedbackLocal'));
 const parts=[];
 if(feedbackStopUnconfirmed||active&&localStop())parts.push(t('feedbackStopPending'));
 else if(feedbackNotice)parts.push(t(feedbackNotice));
 else if(!feedbackVerified)parts.push(t(feedbackState?'feedbackUnavailable':'feedbackChecking'));
 else if(!configured)parts.push(t('feedbackNoEndpoint'));
 else if(!stored)parts.push(t('feedbackNoStorage'));
 else if(!on)parts.push(t('feedbackLocalSaved'));
 if(feedbackLast){
  const k=({off:'feedbackLocalSaved',queued:'feedbackQueued',pending:'feedbackQueued',sent:'feedbackSent',error:'feedbackFailed',cancelled:'feedbackCancelled'})[feedbackLast.status];
  if(k&&!parts.includes(t(k)))parts.push(t(k))
 }
 if(active)parts.push(t(feedbackState.consent.public_aggregates?'feedbackPublicYes':'feedbackPublicNo'));
 if(configured&&(counts.pending||counts.sent||counts.error||counts.cancelled))parts.push([counts.pending+' '+t('feedbackPendingCount'),counts.sent+' '+t('feedbackSentCount'),counts.error+' '+t('feedbackErrorCount'),counts.cancelled+' '+t('feedbackCancelledCount')].join(' · '));
 if(removal.pending)parts.push(t('feedbackRemovePending'));if(removal.sent)parts.push(t('feedbackRemoveSent'));if(removal.error)parts.push(t('feedbackRemoveError'));if(removal.other_destinations)parts.push(t('feedbackOtherDest'));
 updateFeedbackText($('feedbackStatus'),parts.join(' '))
}
function scheduleFeedback(){
 if(feedbackTimer)clearTimeout(feedbackTimer);feedbackTimer=null;
 if(stale||!study||!feedbackState?.configured)return;
 const c=feedbackState.counts??{},m=feedbackState.removal??{};
 if(effectiveConsent()||feedbackIntent||feedbackStopUnconfirmed||c.pending||m.pending)feedbackTimer=setTimeout(()=>refreshFeedback(),2500)
}
async function refreshFeedback(gen=feedbackGen){
 if(stale||!study)return false;const seq=++feedbackRefreshSeq;
 try{
  const r=await fetch(endpoint('feedback/status'),{cache:'no-store'});if(!r.ok)throw Error('Status unavailable');
  const data=await r.json();if(gen!==feedbackGen||seq!==feedbackRefreshSeq)return false;if(!validFeedbackStatus(data))throw Error('Invalid feedback status');
  feedbackState=data;feedbackVerified=true;feedbackIntent=effectiveConsent()&&!localStop();feedbackStopUnconfirmed=effectiveConsent()&&localStop();
  if(feedbackLast){const item=data.latest_by_item?.[feedbackLast.id];if(item?.revision===feedbackLast.revision&&['pending','sent','error','cancelled','queued'].includes(item.status))feedbackLast.status=item.status}
  if(feedbackNotice==='feedbackUnavailable')feedbackNotice='';
  renderFeedback();return true
 }catch{if(gen===feedbackGen&&seq===feedbackRefreshSeq){feedbackVerified=false;feedbackIntent=false;if(!feedbackStopUnconfirmed)feedbackNotice='feedbackUnavailable';renderFeedback()}return false}
 finally{if(gen===feedbackGen&&seq===feedbackRefreshSeq)scheduleFeedback()}
}
function renderAdaptive(){
 const el=$('adaptiveBody');el.replaceChildren();if(!adaptiveReport){if(adaptiveUnavailable)el.append(labeled('p','adaptiveUnavailable','quiet small'));return}
 const counts={candidate_to_retest:0,regression_evidence:0,no_observed_gain:0,pending_evidence:0,quarantine_disagreement:0};
 for(const ctx of adaptiveReport.contexts??[]){for(const candidate of ctx.candidates??[]){if(Object.hasOwn(counts,candidate.status))counts[candidate.status]++}}
 const grid=document.createElement('div');grid.className='summaryGrid';for(const [k,v] of [['adaptiveCandidate',counts.candidate_to_retest],['adaptiveRegression',counts.regression_evidence],['adaptiveNoGain',counts.no_observed_gain],['adaptivePending',counts.pending_evidence],['adaptiveDisagreement',counts.quarantine_disagreement]])grid.append(metric(k,v));
 el.append(labeled('h3','adaptiveTitle','reportSubtitle'),grid,labeled('p','adaptiveHelp','quiet small'))
}
async function loadAdaptive(){
 if(view!=='report'||stale)return;const gen=++adaptiveGen;adaptiveReport=null;adaptiveUnavailable=false;renderAdaptive();
 try{const r=await fetch(endpoint('adaptive'),{cache:'no-store'});if(!r.ok)throw Error('Adaptive report unavailable');const d=await r.json();if(gen!==adaptiveGen)return;if(!Array.isArray(d.contexts))throw Error('Invalid adaptive report');adaptiveReport=d;renderAdaptive()}catch{if(gen===adaptiveGen){adaptiveUnavailable=true;renderAdaptive()}}
}
function initFeedback(){
 feedbackGen++;if(feedbackTimer)clearTimeout(feedbackTimer);feedbackTimer=null;feedbackState=null;feedbackVerified=false;feedbackIntent=false;feedbackBusy=false;feedbackLast=null;feedbackNotice='';feedbackStopUnconfirmed=false;
 feedbackPanelOpen=get(feedbackKey('panel'))!=='closed';$('feedbackPublic').checked=false;renderFeedback();refreshFeedback()
}
async function chooseFeedback(enabled){
 if(feedbackBusy||stale||!feedbackState?.configured)return;
 if(enabled&&(!stored||!feedbackVerified||effectiveConsent()))return;
 const gen=++feedbackGen;feedbackBusy=true;feedbackIntent=false;feedbackVerified=false;put(feedbackKey('stop'),'yes');
 if(!enabled){feedbackStopUnconfirmed=true;feedbackNotice=''}
 renderFeedback();
 try{
  const r=await fetch('/api/feedback/consent',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reviewer,study,epoch,enabled,version:1,private_analysis:enabled,public_aggregates:enabled&&$('feedbackPublic').checked})});
  if(!r.ok)throw Error('Consent not confirmed');
  if(gen!==feedbackGen)return;
  if(enabled){put(feedbackKey('stop'),'no');feedbackNotice='feedbackConsentOn';feedbackPanelOpen=false}
  else{feedbackStopUnconfirmed=false;feedbackNotice='feedbackStopped';feedbackPanelOpen=false;$('feedbackPublic').checked=false}
  put(feedbackKey('panel'),'closed');
  const ok=await refreshFeedback(gen);
  if(!ok||enabled&&!effectiveConsent()||!enabled&&effectiveConsent()){
   feedbackIntent=false;feedbackVerified=false;if(!enabled)feedbackStopUnconfirmed=true;else feedbackNotice='feedbackOptError'
  }
 }catch{if(gen===feedbackGen){feedbackIntent=false;feedbackVerified=false;feedbackNotice='feedbackOptError';if(!enabled)feedbackStopUnconfirmed=true}}
 finally{if(gen===feedbackGen){feedbackBusy=false;renderFeedback();scheduleFeedback()}}
}
async function retryFeedback(){
 if(!feedbackMaySend()||feedbackBusy)return;
 feedbackBusy=true;renderFeedback();try{const r=await fetch('/api/feedback/retry',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reviewer,study,epoch})});if(!r.ok)throw Error('Retry failed');feedbackNotice='feedbackRetrying'}catch{feedbackNotice='feedbackUnavailable'}finally{feedbackBusy=false;refreshFeedback()}
}
async function removeFeedback(){
 if(feedbackBusy||stale||!feedbackVerified||effectiveConsent()||!feedbackState?.configured||!confirm(t('feedbackRemoveConfirm')))return;
 feedbackBusy=true;renderFeedback();try{const r=await fetch('/api/feedback/remove',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reviewer,study,epoch,confirm:true})});if(!r.ok)throw Error('Remove failed');feedbackNotice=''}catch{feedbackNotice='feedbackRemoveError'}finally{feedbackBusy=false;refreshFeedback()}
}
function feedbackAfterSave(row,meta){
 feedbackLast={id:row.id,revision:row.revision,status:['off','queued','error'].includes(meta?.status)?meta.status:'off'};if(feedbackNotice==='feedbackConsentOn'||feedbackNotice==='feedbackRetrying')feedbackNotice='';renderFeedback();if(feedbackState?.configured)refreshFeedback()
}
$('feedbackAllow').addEventListener('change',()=>chooseFeedback($('feedbackAllow').checked));
$('feedbackPrivate').addEventListener('click',()=>{feedbackPanelOpen=false;put(feedbackKey('panel'),'closed');renderFeedback()});
$('feedbackShow').addEventListener('click',()=>{feedbackPanelOpen=true;put(feedbackKey('panel'),'open');renderFeedback()});
$('feedbackStop').addEventListener('click',()=>chooseFeedback(false));$('feedbackRetry').addEventListener('click',retryFeedback);
$('feedbackRemove').addEventListener('click',removeFeedback);$('feedbackCheck').addEventListener('click',()=>refreshFeedback());

localize();load();

