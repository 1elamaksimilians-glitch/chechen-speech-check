'use strict';
const labels={
ru:{language:'Язык',privateLabel:'Локальная / приватная проверка',heading:'Исправление расшифровок речи',intro:'Прослушай один отрывок, сравни готовые варианты распознавания и явно укажи точный человеческий текст. Это не сравнение произношения A/B и не запуск моделей.',setupTitle:'1. Открыть локальные данные',setupHelp:'Выбери JSON, подготовленный командой asr_review.py prepare. Для проверки аудио выбери папку именно рядом с этим JSON или отдельные нужные WAV с уникальными именами. Содержимое посторонних файлов не читается.',manifestLabel:'Подготовленный review.json',consent:'У меня есть разрешение на частную проверку этих записей. Результаты содержат расшифровки и остаются приватными; это не разрешение на обучение или публикацию.',dirLabel:'Выбрать папку с WAV (рекомендуется для подпапок)',filesLabel:'Или выбрать нужные WAV по уникальным именам',resume:'Продолжить из ранее сохранённого answers.json',manifestLoaded:'Манифест открыт; укажи разрешение и локальные аудио.',manifestError:'Неверный формат подготовленного review.json. Подготовь его командой asr_review.py prepare.',needConsent:'Сначала подтверди разрешение на частную проверку.',matched:'совпавших путей WAV',rights:'Заявленные разрешения проверяются отдельно. Отметки формы не дают права на обучение, распространение аудио или публикацию модели.',reviewTitle:'2. Проверить расшифровку',pendingOnly:'Только непроверенные',jumpLabel:'Номер отрывка',jumpBtn:'Перейти',export:'Скачать прогресс · answers.json',exportHelp:'Сохранение ниже держит ответ только в памяти этой страницы. Скачай answers.json перед закрытием. Файл содержит частный человеческий текст; не отправляй без отдельного разрешения.',noRows:'В выбранном списке нет отрывков.',candidateHelp:'Модели и их версии указаны в манифесте. Предпочтение и уверенность модели не доказывают правильность; выбери вариант только после проверки записи.',fromScratch:'Написать самостоятельно / убрать выбранную модель',humanText:'Полная расшифровка (человеческий текст, дословно)',humanHelp:'Если выбранная расшифровка полностью верна, явно отметь «Подтверждено». Если изменил текст или записал с нуля, отметь «Исправлено». Нельзя автоматически считать исходный ASR правильным. При подтверждении сохраняется точный исходный текст выбранного варианта, включая переводы строк.',statusLabel:'Решение',pending:'Ожидает проверки',confirmed:'Подтверждено',corrected:'Исправлено',unclear:'Неясно / не разобрал',disfluent:'Оговорка / несвязная речь',skip:'Пропустить',prev:'Назад',next:'Вперёд',save:'Записать решение и продолжить',reset:'Сбросить сохранённое решение в «Ожидает проверки»',privacy:'Никаких запросов к серверу, API или интернету. Браузер сверяет SHA-256 выбранного WAV перед воспроизведением; команда ingest повторно проверяет весь манифест и аудио. Ни одно решение не становится автоматически обучающим примером.',clip:'Отрывок',reviewed:'решений записано',domainBook:'книга',domainConversation:'разговор',domainUnknown:'неизвестный тип',missingAudio:'Выбери точный WAV для этого отрывка. Если имена повторяются, используй выбор папки.',checking:'Проверяем SHA-256 аудио…',verified:'SHA-256 совпал. Прослушай отрывок.',digestMismatch:'Аудио не соответствует SHA-256 манифеста. Выбери правильный файл. Можно пропустить.',cryptoMissing:'Браузер не предоставляет Web Crypto. Открой локальную страницу в современном Chrome или Edge.',audioError:'Не удалось воспроизвести WAV. Можно пропустить.',heard:'SHA-256 совпал, воспроизведение началось. Это не доказывает, что человек понял речь.',choose:'Использовать как черновик',preferred:'предпочтение манифеста, не проверено',confidence:'Уверенность ASR (не проверена)',revision:'версия',blank:'[пустой вариант]',chosen:'Выбран черновик модели',noneChosen:'Модель не выбрана. Можно написать расшифровку самостоятельно.',needDecision:'Явно выбери решение. Черновик не считается оценкой.',needListen:'Сначала прослушай проверенный WAV, либо выбери «Пропустить».',needText:'Нужен непустой полный человеческий текст.',mustMatch:'Для «Подтверждено» текст должен точно совпадать с явно выбранным вариантом. После редакции выбери «Исправлено».',noTranscript:'Для пропуска, неясной или несвязной речи текст и выбранная модель не экспортируются.',saved:'Решение записано в память. Скачай прогресс перед закрытием.',draft:'Черновик не записан.',discard:'Сбросить незаписанный черновик?',replaceStudy:'Заменить набор и сбросить текущие ответы в памяти? Сначала скачай прогресс, если нужен.',resetAsk:'Удалить сохранённое решение для этого отрывка?',clearAsk:'Очистить текущий текст и убрать выбранную модель?',exportDraft:'Черновик ещё не записан. Скачать только ранее записанные решения?',exported:'Файл answers.json подготовлен к скачиванию. Он приватный.',exportTooBig:'Размер answers.json превышает 8 МБ. Используй меньший набор.',importError:'Не удалось восстановить ответы. Файл должен относиться к тому же study и иметь допустимые явные решения.',importAsk:'Заменить текущие ответы в памяти этим файлом?',imported:'Ответы загружены из выбранного файла. Это прежние решения, а не новая проверка.',invalidJump:'Укажи существующий номер отрывка.'},
en:{language:'Language',privateLabel:'Local / private review',heading:'Correct speech transcripts',intro:'Listen to one clip, compare precomputed recognition alternatives, and explicitly enter a human transcript. This is not a pronunciation A/B test and does not run models.',setupTitle:'1. Open local data',setupHelp:'Choose JSON prepared by asr_review.py prepare. For audio select the exact folder containing that JSON or the needed WAVs with unique filenames. Unrelated file contents are not read.',manifestLabel:'Prepared review.json',consent:'I have permission to review these recordings privately. Results contain transcripts and stay private; this is not permission to train or publish.',dirLabel:'Select the WAV folder (recommended for subfolders)',filesLabel:'Or select needed WAVs by unique filenames',resume:'Resume from a previously saved answers.json',manifestLoaded:'Manifest opened; declare permission and select local audio.',manifestError:'Invalid prepared review.json. Prepare it with asr_review.py prepare.',needConsent:'First confirm permission for private review.',matched:'matched WAV paths',rights:'Declared rights must be checked separately. Review decisions do not authorize training, audio distribution or publication of a model.',reviewTitle:'2. Review transcript',pendingOnly:'Only pending',jumpLabel:'Clip number',jumpBtn:'Go',export:'Download progress · answers.json',exportHelp:'Saving below keeps a decision only in this page’s memory. Download answers.json before closing. It contains private human text; do not share without separate permission.',noRows:'No clips in the selected list.',candidateHelp:'Model names and revisions come from the manifest. Preference and confidence do not prove accuracy. Choose a suggestion only after checking the recording.',fromScratch:'Write independently / clear selected model',humanText:'Full transcript (verbatim human text)',humanHelp:'If the selected transcript is exactly right, explicitly mark Confirmed. If you edit it or write from scratch, mark Corrected. Raw ASR is never automatically accepted. Confirmed exports the exact original selected text, including line endings.',statusLabel:'Decision',pending:'Pending',confirmed:'Confirmed',corrected:'Corrected',unclear:'Unclear / cannot understand',disfluent:'Disfluent speech',skip:'Skip',prev:'Previous',next:'Next',save:'Record decision and continue',reset:'Reset saved decision to Pending',privacy:'No requests to a server, API or the internet. The browser checks the selected WAV SHA-256 before playback; ingest independently verifies the entire manifest and audio. No decision automatically becomes a training example.',clip:'Clip',reviewed:'decisions recorded',domainBook:'book',domainConversation:'conversation',domainUnknown:'unknown domain',missingAudio:'Select the exact WAV for this clip. If names repeat, use the folder picker.',checking:'Checking audio SHA-256…',verified:'SHA-256 matches. Listen to the clip.',digestMismatch:'Audio SHA-256 does not match the manifest. Select the correct file. You may skip.',cryptoMissing:'Web Crypto is unavailable in this browser. Open the local page in a modern Chrome or Edge.',audioError:'Cannot play WAV. You may skip.',heard:'SHA-256 matches and playback started. This does not prove that the reviewer understood speech.',choose:'Use as draft',preferred:'manifest preference, not verified',confidence:'ASR confidence (not validated)',revision:'revision',blank:'[empty suggestion]',chosen:'Draft selected from model',noneChosen:'No model selected. You may write an independent transcript.',needDecision:'Explicitly choose your decision. A draft is not an assessment.',needListen:'Listen to the verified WAV first, or choose Skip.',needText:'Enter a nonempty full human transcript.',mustMatch:'Confirmed requires an exact match to the explicitly selected suggestion. Choose Corrected after editing.',noTranscript:'Skip, unclear and disfluent decisions export neither transcript nor selected model.',saved:'Decision recorded in memory. Download progress before closing.',draft:'Unsaved draft.',discard:'Discard the unsaved draft?',replaceStudy:'Replace the study and clear the answers in memory? Download progress first if needed.',resetAsk:'Remove the saved decision for this clip?',clearAsk:'Clear the current text and model selection?',exportDraft:'The draft has not been recorded. Download only previously recorded decisions?',exported:'answers.json prepared for download. It is private.',exportTooBig:'answers.json exceeds 8 MB. Use a smaller batch.',importError:'Cannot restore answers. The file must have the same study and valid explicit decisions.',importAsk:'Replace answers currently in memory with this file?',imported:'Answers loaded from the chosen file. These are previous decisions, not a new verification.',invalidJump:'Enter an existing clip number.'}
};
const $=id=>document.getElementById(id),t=k=>labels[lang][k]??k;
const LIMIT=8*1024*1024,MAX_WAV=128*1024*1024,HEX=/^[a-f0-9]{64}$/,STATES=['pending','confirmed','corrected','unclear','disfluent','skip'],OTHER=['pending','unclear','disfluent','skip'];
let lang='ru';
const exact=(v,k)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===k.length&&k.every(x=>Object.hasOwn(v,x));
function safeID(v){return typeof v==='string'&&Array.from(v).length>=1&&Array.from(v).length<=120&&!!v.trim()&&![...v].some(c=>c!==' '&&/[\p{C}\p{Z}]/u.test(c))}
function goodText(v,blank=false){return typeof v==='string'&&[...v].length<=16000&&(blank||!!v.trim())&&![...v].some(c=>/[\p{Cc}\p{Cs}]/u.test(c)&&!['\n','\r','\t'].includes(c))}
function safePath(v){return typeof v==='string'&&/\.wav$/i.test(v)&&!/[\\:\u0000-\u001f]/.test(v)&&v.split('/').every(p=>!!p&&p!=='.'&&p!=='..')}
function rand(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')}
function text(tag,value,cls){const node=document.createElement(tag);node.textContent=value;if(cls)node.className=cls;return node}
function message(id,key,error=false,extra=''){const el=$(id);el.textContent=(key?t(key):'')+extra;el.classList.toggle('error',error)}
let study=null,byId=new Map(),answers=new Map(),mapped=new Map(),reviewer=rand(),pos=-1,selected=null,draftDirty=false,savedDirty=false,pendingOnly=false,blobURL=null,audioGeneration=0,verified=false,heard=false,started=false,seeking=false,baseline=0,audioMessage='',setupMessage='',setupExtra='',reviewMessage='',resumeMessage='',manifestGeneration=0;
function fallback(row){return{id:row.id,status:'pending',selected_model:null,human_text:null}}
function current(){return study?.items[pos]}
function decision(row){return answers.get(row.id)??fallback(row)}
function permitted(){return !!study&&$('consent').checked}
function verifyReview(v){
 if(!exact(v,['schema_version','kind','study','items'])||v.schema_version!==1||v.kind!=='asr-transcript-review'||typeof v.study!=='string'||!HEX.test(v.study)||!Array.isArray(v.items)||!v.items.length||v.items.length>10000)throw Error('review shape');
 const ids=new Set(),paths=new Map();
 for(const r of v.items){
  if(!exact(r,['id','audio','audio_sha256','source_group','start_ms','end_ms','domain','preferred_model','suggestions','rights'])||!safeID(r.id)||ids.has(r.id)||!safeID(r.source_group)||!safePath(r.audio)||!HEX.test(r.audio_sha256)||!Number.isSafeInteger(r.start_ms)||!Number.isSafeInteger(r.end_ms)||r.start_ms<0||r.end_ms-r.start_ms<250||r.end_ms-r.start_ms>30000||!['conversation','book','unknown'].includes(r.domain)||!Array.isArray(r.suggestions)||!r.suggestions.length||r.suggestions.length>16||!exact(r.rights,['private_review','training_use','redistribute_audio','publish_derived_model'])||r.rights.private_review!==true||Object.values(r.rights).some(b=>typeof b!=='boolean'))throw Error('item');
  if(paths.has(r.audio)&&paths.get(r.audio)!==r.audio_sha256)throw Error('path digest');paths.set(r.audio,r.audio_sha256);ids.add(r.id);
  const models=new Set();for(const a of r.suggestions){if(!exact(a,['model','revision','text','confidence'])||!safeID(a.model)||models.has(a.model)||!safeID(a.revision)||!goodText(a.text,true)||(a.confidence!==null&&(typeof a.confidence!=='number'||!Number.isFinite(a.confidence)||a.confidence<0||a.confidence>1)))throw Error('suggestion');models.add(a.model)}
  if(r.preferred_model!==null&&!models.has(r.preferred_model))throw Error('preferred')
 }
 return v
}
async function jsonFile(f){if(!f||f.size>LIMIT)throw Error('file size');const raw=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer());return JSON.parse(raw)}
function list(){return study?study.items.map((r,i)=>i).filter(i=>!pendingOnly||decision(study.items[i]).status==='pending'):[]}
function counters(){const c=Object.fromEntries(STATES.map(s=>[s,0]));if(study)for(const r of study.items)c[decision(r).status]++;return c}
function clearMedia(){audioGeneration++;const a=$('clip');a.pause();a.removeAttribute('src');a.load();if(blobURL)URL.revokeObjectURL(blobURL);blobURL=null;verified=false;heard=false;started=false;seeking=false;baseline=0;audioMessage=''}
function showAudio(key,error=false){audioMessage=key;message('audioStatus',key,error)}
function playTime(){const a=$('clip');if(verified&&started&&!heard&&!seeking&&a.readyState>=2&&a.currentTime>baseline+.01){heard=true;showAudio('heard');lock()}}
async function loadClip(){
 clearMedia();const r=current(),gen=audioGeneration;
 if(!r)return;if(!permitted()){showAudio('needConsent');lock();return}
 const file=mapped.get(r.audio);if(!file){showAudio('missingAudio',true);lock();return}
 if(!crypto.subtle){showAudio('cryptoMissing',true);lock();return}
 showAudio('checking');lock();
 try{
  if(file.size<44||file.size>MAX_WAV)throw Error('size');
  const bytes=await file.arrayBuffer();const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
  if(gen!==audioGeneration||!permitted())return;if(sha!==r.audio_sha256){showAudio('digestMismatch',true);return}
  blobURL=URL.createObjectURL(new Blob([bytes],{type:'audio/wav'}));verified=true;$('clip').src=blobURL;showAudio('verified')
 }catch{if(gen===audioGeneration)showAudio('audioError',true)}finally{if(gen===audioGeneration)lock()}
}
const displayText=v=>v.replace(/\r\n?/g,'\n');
function validStatus(){
 const r=current(),s=$('status').value,v=$('humanText').value;if(!r||!permitted())return 'needConsent';
 if(s==='pending')return 'needDecision';if(s==='skip')return '';
 if(!verified||!heard)return 'needListen';
 if(s==='confirmed'||s==='corrected'){
  if(!goodText(v))return 'needText';
  if(s==='confirmed'&&(!selected||!r.suggestions.some(a=>a.model===selected&&displayText(a.text)===v)))return 'mustMatch'
 }
 return ''
}
function lock(){
 const allow=permitted(),r=current(),items=list(),at=items.indexOf(pos),reason=r?validStatus():'needDecision';
 $('audioDir').disabled=$('audioFiles').disabled=!allow;$('answersFile').disabled=!allow;
 $('pendingOnly').disabled=$('jump').disabled=$('jumpBtn').disabled=!allow;
 $('export').disabled=!allow;$('prev').disabled=!allow||at<=0;$('next').disabled=!allow||at<0||at>=items.length-1;
 $('save').disabled=!allow||!r||!!reason||(!draftDirty&&decision(r).status!=='pending');
 $('reset').disabled=!allow||!r||decision(r).status==='pending';$('fromScratch').disabled=!allow||!r;
 $('humanText').disabled=$('status').disabled=!allow||!r;
 for(const b of $('suggestions').querySelectorAll('button'))b.disabled=!allow;
 const hint=r&&OTHER.includes($('status').value)&&$('status').value!=='pending'?'noTranscript':reason;
 message('decisionHint',hint,false)
}
function updateProgress(){
 if(!study)return;const c=counters(),n=study.items.length;
 $('position').textContent=pos<0?'':t('clip')+' '+(pos+1)+' / '+n;
 $('count').textContent=(n-c.pending)+' / '+n+' '+t('reviewed');$('progress').max=n;$('progress').value=n-c.pending;
 $('breakdown').textContent=STATES.map(s=>t(s)+': '+c[s]).join(' · ');
 $('jump').max=n;$('reviewTitle').setAttribute('aria-label',t('reviewTitle'))
}
function renderSuggestions(){
 const r=current();$('suggestions').replaceChildren();if(!r)return;
 for(const a of r.suggestions){
  const card=document.createElement('section');card.className='sample';const title=text('h2',a.model+(a.model===selected?' ✓':''));
  const detail=text('p',t('revision')+': '+a.revision+(a.model===r.preferred_model?' · '+t('preferred'):'')+(a.confidence!==null?' · '+t('confidence')+': '+String(a.confidence):''),'quiet small');
  const content=text('p',a.text||t('blank'),'sentence');content.lang='ce';
  const button=text('button',t('choose'));button.type='button';button.setAttribute('aria-pressed',String(a.model===selected));button.addEventListener('click',()=>{if(!permitted())return;if($('humanText').value&&$('humanText').value!==displayText(a.text)&&!confirm(t('clearAsk')))return;selected=a.model;$('humanText').value=a.text;$('status').value='pending';draftDirty=true;reviewMessage='draft';message('reviewStatus',reviewMessage);renderSuggestions();lock()});
  button.disabled=!permitted();card.append(title,detail,content,button);$('suggestions').append(card)
 }
 $('selectionStatus').textContent=selected?t('chosen')+': '+selected:t('noneChosen')
}
function renderCurrent(focus=false){
 const r=current();$('rowView').hidden=!r;$('noRows').hidden=!!r;updateProgress();
 if(!r){clearMedia();lock();return}
 const a=decision(r);selected=a.selected_model;$('humanText').value=a.human_text??'';$('status').value=a.status;draftDirty=false;reviewMessage='';message('reviewStatus','');
 $('clipMeta').textContent=r.id+' · '+t(({book:'domainBook',conversation:'domainConversation',unknown:'domainUnknown'})[r.domain])+' · '+r.start_ms+'–'+r.end_ms+' ms';
 $('rightsLine').textContent=t('rights');renderSuggestions();loadClip();lock();if(focus)$('clipMeta').focus({preventScroll:true})
}
function move(i,focus=true){if(i===pos||i<0||!study||i>=study.items.length)return;if(draftDirty&&!confirm(t('discard')))return;pos=i;renderCurrent(focus)}
function moveRel(dir){const xs=list(),i=xs.indexOf(pos);if(i+dir>=0&&i+dir<xs.length)move(xs[i+dir])}
function save(){
 const r=current();if(!r||validStatus()||(!draftDirty&&decision(r).status!=='pending'))return;
 const s=$('status').value,a=OTHER.includes(s)?{id:r.id,status:s,selected_model:null,human_text:null}:{id:r.id,status:s,selected_model:selected,human_text:s==='confirmed'?r.suggestions.find(x=>x.model===selected).text:$('humanText').value};
 answers.set(r.id,a);savedDirty=true;draftDirty=false;
 const xs=list(),after=xs.find(i=>i>pos),before=xs.find(i=>i<pos),pendingNext=[...xs.filter(i=>i>pos),...xs.filter(i=>i<pos)].find(i=>decision(study.items[i]).status==='pending');
 pos=pendingNext??(pendingOnly?-1:(after??before??pos));renderCurrent(true);reviewMessage='saved';message('reviewStatus','saved')
}
function draft(){draftDirty=true;reviewMessage='draft';message('reviewStatus','draft');lock()}
function reset(){const r=current();if(!r||!confirm(t('resetAsk')))return;answers.delete(r.id);savedDirty=true;renderCurrent();message('reviewStatus','saved')}
async function openManifest(file){
 if(!file)return;if((savedDirty||draftDirty)&&!confirm(t('replaceStudy'))){$('manifestFile').value='';return}
 const gen=++manifestGeneration;
 try{
  const v=verifyReview(await jsonFile(file));if(gen!==manifestGeneration)return;
  clearMedia();study=v;byId=new Map(v.items.map(r=>[r.id,r]));answers=new Map();mapped=new Map();reviewer=rand();pos=0;selected=null;draftDirty=savedDirty=false;pendingOnly=false;$('pendingOnly').checked=false;
  $('audioDir').value=$('audioFiles').value=$('answersFile').value='';$('consent').disabled=false;$('consent').checked=false;$('reviewCard').hidden=false;$('resumeBox').hidden=false;
  setupMessage='manifestLoaded';setupExtra='';message('setupStatus',setupMessage);resumeMessage='';message('resumeStatus','');renderCurrent()
 }catch{if(gen===manifestGeneration){setupMessage='manifestError';setupExtra='';message('setupStatus',setupMessage,true)}}
}
function selectAudio(files,dir){
 if(!permitted())return;
 const wanted=new Set(study.items.map(r=>r.audio));const bases=new Map();
 if(!dir)for(const path of wanted){const name=path.split('/').pop();bases.set(name,bases.has(name)?null:path)}
 const found=new Map(),ambiguous=new Set();
 for(const f of files){let key;if(dir){const p=f.webkitRelativePath||'';key=p.split('/').slice(1).join('/');if(!wanted.has(key))continue}else{key=bases.get(f.name);if(!key)continue}
  if(found.has(key))ambiguous.add(key);else found.set(key,f)
 }
 for(const p of ambiguous)found.delete(p);mapped=found;
 setupMessage='matched';setupExtra=': '+mapped.size+' / '+wanted.size;message('setupStatus',setupMessage,false,setupExtra);loadClip()
}
function answerObject(){
 return{schema_version:1,kind:'asr-transcript-answers',study:study.study,reviewer,items:study.items.map(r=>decision(r))}
}
function exportAnswers(){
 if(!permitted()||!study)return;if(draftDirty&&!confirm(t('exportDraft')))return;
 const data=JSON.stringify(answerObject(),null,2)+'\n';if(new TextEncoder().encode(data).length>LIMIT){message('reviewStatus','exportTooBig',true);return}
 const url=URL.createObjectURL(new Blob([data],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='asr-answers.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);savedDirty=false;reviewMessage='exported';message('reviewStatus','exported')
}
function validateAnswers(v){
 if(!exact(v,['schema_version','kind','study','reviewer','items'])||v.schema_version!==1||v.kind!=='asr-transcript-answers'||v.study!==study.study||!safeID(v.reviewer)||!Array.isArray(v.items)||!v.items.length||v.items.length>study.items.length)throw Error('answers');
 const next=new Map();for(const a of v.items){
  if(!exact(a,['id','status','selected_model','human_text'])||!byId.has(a.id)||next.has(a.id)||!STATES.includes(a.status))throw Error('answer');const row=byId.get(a.id);
  if(a.selected_model!==null&&!row.suggestions.some(s=>s.model===a.selected_model))throw Error('model');
  if(OTHER.includes(a.status)){if(a.selected_model!==null||a.human_text!==null)throw Error('pending')}
  else{if(!goodText(a.human_text)||a.status==='confirmed'&&(!a.selected_model||!row.suggestions.some(s=>s.model===a.selected_model&&s.text===a.human_text)))throw Error('transcript')}
  next.set(a.id,{id:a.id,status:a.status,selected_model:a.selected_model,human_text:a.human_text})
 }return next
}
async function importAnswers(file){
 if(!permitted()||!file)return;if((savedDirty||draftDirty||answers.size)&&!confirm(t('importAsk'))){$('answersFile').value='';return}
 const binding=study.study;
 try{const v=await jsonFile(file);if(!permitted()||study.study!==binding)return;const parsed=validateAnswers(v);answers=parsed;reviewer=v.reviewer;draftDirty=savedDirty=false;pendingOnly=false;$('pendingOnly').checked=false;pos=study.items.findIndex(r=>decision(r).status==='pending');if(pos<0)pos=0;renderCurrent();resumeMessage='imported';message('resumeStatus',resumeMessage)}catch{resumeMessage='importError';message('resumeStatus',resumeMessage,true)}
}
function localize(){
 document.documentElement.lang=lang;$('lang').value=lang;document.querySelectorAll('[data-l]').forEach(x=>{x.textContent=t(x.dataset.l)});
 $('progress').setAttribute('aria-label',t('reviewed'));updateProgress();renderSuggestions();message('setupStatus',setupMessage,setupMessage==='manifestError',setupExtra);message('resumeStatus',resumeMessage,resumeMessage==='importError');message('reviewStatus',reviewMessage);
 const r=current();if(r){$('clipMeta').textContent=r.id+' · '+t(({book:'domainBook',conversation:'domainConversation',unknown:'domainUnknown'})[r.domain])+' · '+r.start_ms+'–'+r.end_ms+' ms';$('rightsLine').textContent=t('rights')}
 message('audioStatus',audioMessage,['missingAudio','digestMismatch','cryptoMissing','audioError'].includes(audioMessage));lock()
}
$('lang').addEventListener('change',()=>{lang=$('lang').value;localize()});
$('manifestFile').addEventListener('change',()=>openManifest($('manifestFile').files[0]));$('answersFile').addEventListener('change',()=>importAnswers($('answersFile').files[0]));
$('consent').addEventListener('change',()=>{if(!permitted()){clearMedia();showAudio('needConsent')}else loadClip();lock()});
$('audioDir').addEventListener('change',()=>selectAudio($('audioDir').files,true));$('audioFiles').addEventListener('change',()=>selectAudio($('audioFiles').files,false));
$('clip').addEventListener('playing',()=>{if(verified&&blobURL&&$('clip').src===blobURL){started=true;baseline=$('clip').currentTime}});
$('clip').addEventListener('seeking',()=>{seeking=true});$('clip').addEventListener('seeked',()=>{seeking=false;baseline=$('clip').currentTime});
for(const event of ['timeupdate','pause','ended'])$('clip').addEventListener(event,playTime);
$('clip').addEventListener('error',()=>{if(blobURL){verified=heard=false;showAudio('audioError',true);lock()}});
$('humanText').addEventListener('input',draft);$('status').addEventListener('change',draft);
$('fromScratch').addEventListener('click',()=>{if($('humanText').value&&!confirm(t('clearAsk')))return;selected=null;$('humanText').value='';$('status').value='pending';renderSuggestions();draft();$('humanText').focus()});
$('prev').addEventListener('click',()=>moveRel(-1));$('next').addEventListener('click',()=>moveRel(1));$('save').addEventListener('click',save);$('reset').addEventListener('click',reset);
$('pendingOnly').addEventListener('change',()=>{if(draftDirty&&!confirm(t('discard'))){$('pendingOnly').checked=pendingOnly;return}draftDirty=false;pendingOnly=$('pendingOnly').checked;const xs=list();if(!xs.includes(pos))pos=xs[0]??-1;renderCurrent()});
$('jumpBtn').addEventListener('click',()=>{const i=Number($('jump').value)-1;if(!Number.isInteger(i)||i<0||!study||i>=study.items.length){message('reviewStatus','invalidJump',true);return}if(draftDirty&&!confirm(t('discard')))return;pendingOnly=false;$('pendingOnly').checked=false;pos=i;renderCurrent(true);$('jump').value=''});
$('export').addEventListener('click',exportAnswers);
window.addEventListener('beforeunload',e=>{if(savedDirty||draftDirty){e.preventDefault();e.returnValue=''}});
localize();
