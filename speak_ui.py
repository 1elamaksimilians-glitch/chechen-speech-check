"""Local-only original MMS Chechen speak utility. No downloads or voice conversion.

Explicitly authorize noncommercial use and text rights per generation. This
plays the unmodified baseline, not a validated or learned pronunciation fix.
"""
from __future__ import annotations

import argparse
import hmac
from http.server import BaseHTTPRequestHandler
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import wave
import webbrowser

from feedback_collector import RateLimiter
from mms_tts_adapter import MAX_CHARS, MAX_SECONDS, _check_text, model_snapshot
from server import AppServer
from validation import validate_pcm_file

ROOT = Path(__file__).resolve().parent
MAX_BODY = 8192
MAX_WAV_BYTES = 2_500_000
REQUESTS_PER_MINUTE = 6


class SpeakError(RuntimeError):
    pass


def checked_wav(raw):
    """Bound the returned local result; never send arbitrary generated files."""
    if not isinstance(raw, bytes) or len(raw) > MAX_WAV_BYTES:
        raise SpeakError("Invalid generated WAV size")
    buffer = io.BytesIO(raw)
    validate_pcm_file(buffer)
    with wave.open(buffer, "rb") as wav:
        if (wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 16000
                or not 1 <= wav.getnframes() <= 16000 * MAX_SECONDS):
            raise SpeakError("Expected bounded 16 kHz mono PCM16")
    return raw


class SubprocessSynth:
    """Fixed local adapter invocation; text passed via a private temporary file."""

    def __init__(self, python, model_dir, *, timeout=90, adapter=None, temp_root=None):
        self.python = Path(python).expanduser().resolve(strict=True)
        self.model = Path(model_dir).expanduser().resolve(strict=True)
        self.adapter = (ROOT / "mms_tts_adapter.py" if adapter is None else Path(adapter)).resolve(strict=True)
        self.temp_root = Path(temp_root or tempfile.gettempdir()).resolve(strict=True)
        if not self.python.is_file() or not self.model.is_dir() or not self.adapter.is_file():
            raise ValueError("Expected existing local Python, checkpoint and adapter")
        if type(timeout) is not int or not 5 <= timeout <= 120:
            raise ValueError("Synthesis timeout must be 5..120 seconds")
        if self.temp_root.is_relative_to(ROOT) or self.temp_root.is_relative_to(self.model):
            raise ValueError("Temporary speech files must be outside source and model directories")
        self.timeout = timeout

    def __call__(self, text):
        _check_text(text)
        env = os.environ.copy()
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1",
                   PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="4", MKL_NUM_THREADS="4")
        # Newly allocated and solely owned temporary folder, never a user path.
        with tempfile.TemporaryDirectory(prefix="csc-speak-", dir=self.temp_root) as tmp:
            folder = Path(tmp).resolve()
            if not folder.is_relative_to(self.temp_root):
                raise SpeakError("Temporary directory outside intended root")
            source, out = folder / "prompt.txt", folder / "spoken.wav"
            source.write_text(text, encoding="utf-8", newline="\n")
            args = [str(self.python), "-B", str(self.adapter), "speak",
                    "--model-dir", str(self.model), "--text-file", str(source),
                    "--out", str(out), "--seed", "123", "--confirm-noncommercial-text-rights"]
            try:
                result = subprocess.run(args, shell=False, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        env=env, cwd=folder, timeout=self.timeout, check=False,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired:
                raise SpeakError("generation_timeout") from None
            except OSError:
                raise SpeakError("generation_failed") from None
            if result.returncode or not out.is_file() or out.is_symlink() or out.resolve() != out:
                raise SpeakError("generation_failed")
            with out.open("rb") as f:
                raw = f.read(MAX_WAV_BYTES + 1)
            return checked_wav(raw)


STYLE = """
:root{color-scheme:dark;--bg:#11161e;--card:#1c2630;--line:#364c5c;--text:#eff7fa;--muted:#aabdc7;--green:#73dbc4}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.55 system-ui,Segoe UI,sans-serif}main{max-width:740px;margin:36px auto;padding:16px}h1{font-size:clamp(28px,5vw,42px);line-height:1.13;margin:10px 0}.eyebrow{font-size:12px;color:var(--green);font-weight:750;letter-spacing:.1em}.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;margin-top:18px}.quiet{color:var(--muted);font-size:14px}textarea{width:100%;min-height:180px;background:#10171e;color:var(--text);padding:16px;border:1px solid var(--line);border-radius:12px;font:21px/1.6 system-ui;resize:vertical;outline:none}textarea:focus{border-color:var(--green)}button{font:inherit;font-weight:700;color:var(--text);background:#226959;border:1px solid #67c8b3;border-radius:11px;padding:12px 18px;cursor:pointer}button:disabled{opacity:.42;cursor:not-allowed}.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap;justify-content:space-between}audio{width:100%;height:52px;margin:12px 0}.consent{display:flex;align-items:flex-start;gap:10px;margin:14px 0;font-size:14px}.consent input{margin-top:5px}.notice{min-height:30px;color:#ffda8d}.license{font-size:13px;color:var(--muted);border-top:1px solid var(--line);padding-top:15px;margin-top:22px}a{color:var(--green)}[hidden]{display:none!important}
"""
SCRIPT = """
"use strict";
const NONCE=__NONCE__;
const $=id=>document.getElementById(id);
let working=false,url=null;
const update=()=>{
 const count=[...$("text").value].length;
 $("length").textContent=count+" / 500";
 $("generate").disabled=working||!$("rights").checked||count===0||count>500||!$("text").value.trim();
};
$("text").addEventListener("input",update);
$("rights").addEventListener("change",update);
$("generate").addEventListener("click",async()=>{
 if(working||!$("rights").checked)return;
 working=true;update();$("result").hidden=true;$("status").textContent="Генерирую локально… Это может занять несколько секунд.";
 try{
  const response=await fetch("/api/speak",{method:"POST",headers:{"Content-Type":"application/json","X-CSC-Speak-Nonce":NONCE},
   body:JSON.stringify({text:$("text").value,confirm_noncommercial_text_rights:$("rights").checked}),cache:"no-store"});
  if(!response.ok){
   let code="generation_failed";
   try{code=(await response.json()).status;}catch(e){}
   const messages={busy:"Уже создаётся другая озвучка. Дождись её.",rate_limited:"Слишком много запусков. Подожди минуту.",
    invalid_text:"Введи 1–500 символов в одну строку без управляющих символов.",authorization_required:"Подтверди некоммерческое использование и права на текст.",
    generation_timeout:"Локальная модель не успела завершить озвучку.",generation_failed:"Локальная модель не смогла озвучить этот текст. Проверь установку или попробуй более короткую фразу."};
   throw Error(messages[code]||"Не удалось выполнить локальный запрос.");
  }
  if(response.headers.get("Content-Type")!=="audio/wav")throw Error("Некорректный ответ модели.");
  const blob=await response.blob();
  if(url)URL.revokeObjectURL(url);
  url=URL.createObjectURL(blob);$("audio").src=url;$("result").hidden=false;
  $("status").textContent="Готово. Это оригинальная модель MMS, без проверенных исправлений.";
 }catch(e){$("status").textContent=e.message||"Не удалось создать озвучку.";}
 finally{working=false;update();}
});
$("download").addEventListener("click",()=>{
 if(!url)return;const a=document.createElement("a");a.href=url;a.download="chechen-mms-baseline.wav";document.body.append(a);a.click();a.remove();
});
window.addEventListener("beforeunload",()=>{if(url)URL.revokeObjectURL(url);});
update();
"""


def page(nonce):
    # All assets are inline; no external scripts, fonts, analytics or CDN.
    body = """<main><div class="eyebrow">CHECHEN SPEECH CHECK · LOCAL SPEAK</div>
<h1>Напиши. Прослушай. Скачай.</h1><p class="quiet">Введите чеченский текст и создайте WAV на своём компьютере. Модель не отправляет текст или аудио в интернет.</p>
<section class="card"><label for="text"><strong>Чеченский текст / Chechen text</strong></label>
<textarea id="text" lang="ce" placeholder="Напиши чеченский текст в одну строку…"></textarea>
<div class="row"><span class="quiet">Текст передаётся модели без переписывания.</span><span id="length" class="quiet"></span></div>
<label class="consent"><input type="checkbox" id="rights"><span>Подтверждаю некоммерческое использование локальной модели и права на введённый текст. Это не разрешение публиковать голос/модель.</span></label>
<button id="generate" type="button" disabled>Создать озвучку / Generate</button>
<p id="status" class="notice" role="status" aria-live="polite"></p>
<div id="result" hidden><audio id="audio" controls preload="metadata"></audio><button id="download" type="button">Скачать WAV / Download</button></div></section>
<p class="license">Оригинальный MMS-TTS Chechen (facebook/mms-tts-che; веса модели CC BY-NC 4.0). Качество произношения не валидировано: это базовая озвучка, а не исправленная модель. Сторонние права на текст/использование действуют отдельно. Нет конвертации голоса, автоматического обучения, подписки или отправки отзывов. Не закрывай локальный сервер, пока генерируется WAV.</p>
<noscript>Для локальной озвучки нужен JavaScript.</noscript></main>"""
    return ("""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Chechen Speech Check | Speak</title>"""
            + '<style nonce="' + nonce + '">' + STYLE + '</style></head><body>' + body
            + '<script nonce="' + nonce + '">' + SCRIPT.replace("__NONCE__",json.dumps(nonce)) + '</script></body></html>').encode("utf-8")


class SpeakServer(AppServer):
    def __init__(self, port, synth, *, per_minute=REQUESTS_PER_MINUTE):
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("Invalid loopback port")
        self.synth = synth
        self.nonce = secrets.token_hex(24)
        self.generation = threading.Lock()
        self.rate = RateLimiter(per_minute)
        super().__init__(("127.0.0.1", port), Handler)


def unique_pairs(values):
    out = {}
    for key, value in values:
        if key in out:
            raise ValueError("Duplicate JSON key")
        out[key] = value
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = "ChechenSpeechCheckSpeak"
    sys_version = ""
    protocol_version = "HTTP/1.0"

    def log_message(self, fmt, *args):
        pass

    def _host(self):
        return self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"]

    def _response(self, code, payload, media_type, retry_after=None):
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'nonce-"+self.server.nonce+
                         "'; style-src 'nonce-"+self.server.nonce+
                         "'; connect-src 'self'; media-src blob:; img-src 'none'; "
                         "object-src 'none'; frame-src 'none'; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'none'")
        if retry_after is not None:
            self.send_header("Retry-After",str(retry_after))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _error(self, code, status, retry_after=None):
        return self._response(code,json.dumps({"status":status},separators=(",",":")).encode("ascii"),
                              "application/json",retry_after)

    def do_GET(self):
        if not self._host() or self.path!="/" or self.headers.get("Origin") is not None:
            return self._error(404,"not_found")
        return self._response(200,page(self.server.nonce),"text/html; charset=utf-8")

    def do_HEAD(self):
        return self._error(405,"method_not_allowed")

    do_OPTIONS = do_HEAD

    def do_POST(self):
        expected_origin=f"http://127.0.0.1:{self.server.server_port}"
        nonce=self.headers.get_all("X-CSC-Speak-Nonce")
        if (self.path!="/api/speak" or not self._host()
                or self.headers.get_all("Origin")!=[expected_origin]
                or not nonce or len(nonce)!=1 or not re.fullmatch(r"[0-9a-f]{48}",nonce[0])
                or not hmac.compare_digest(nonce[0],self.server.nonce)):
            return self._error(403,"forbidden")
        if self.headers.get("Transfer-Encoding") is not None:
            return self._error(400,"invalid_request")
        lengths=self.headers.get_all("Content-Length")
        if not lengths or len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,5}",lengths[0]):
            return self._error(400,"invalid_request")
        size=int(lengths[0])
        if size>MAX_BODY:
            return self._error(413,"too_large")
        if self.headers.get_all("Content-Type") not in (["application/json"],["application/json; charset=utf-8"]):
            return self._error(415,"invalid_request")
        try:
            raw=self.rfile.read(size)
            if len(raw)!=size:
                raise ValueError("Incomplete body")
            data=json.loads(raw.decode("utf-8"),object_pairs_hook=unique_pairs)
            if not isinstance(data,dict) or set(data)!={"text","confirm_noncommercial_text_rights"}:
                raise ValueError("Invalid schema")
        except (ValueError,UnicodeError,RecursionError,OSError):
            return self._error(400,"invalid_request")
        if data["confirm_noncommercial_text_rights"] is not True:
            return self._error(400,"authorization_required")
        try:
            _check_text(data["text"])
        except (ValueError,UnicodeError):
            return self._error(400,"invalid_text")
        if not self.server.generation.acquire(blocking=False):
            return self._error(409,"busy",1)
        try:
            delay=self.server.rate.delay()
            if delay:
                return self._error(429,"rate_limited",delay)
            try:
                raw=checked_wav(self.server.synth(data["text"]))
            except SpeakError as err:
                return self._error(504 if str(err)=="generation_timeout" else 503,
                                   "generation_timeout" if str(err)=="generation_timeout" else "generation_failed")
            except (OSError,ValueError,RuntimeError,wave.Error):
                return self._error(503,"generation_failed")
            return self._response(200,raw,"audio/wav")
        finally:
            self.server.generation.release()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir",required=True,help="Existing licensed local official MMS Chechen checkpoint")
    parser.add_argument("--python",default=sys.executable,help="Local Python executable with optional MMS dependencies")
    parser.add_argument("--port",type=int,default=8781)
    parser.add_argument("--timeout",type=int,default=90)
    parser.add_argument("--open",action="store_true",help="Open this local page in default browser")
    args=parser.parse_args(argv)
    try:
        # Validate existing checkpoint at startup; each actual adapter call
        # revalidates the runtime/model and loads the state strictly.
        folder,_=model_snapshot(args.model_dir)
        synth=SubprocessSynth(args.python,folder,timeout=args.timeout)
        with SpeakServer(args.port,synth) as server:
            url=f"http://127.0.0.1:{server.server_port}/"
            print("Local original MMS Speak: "+url,flush=True)
            print("Noncommercial checkpoint. Ctrl+C to stop; no internet or sharing.",flush=True)
            if args.open:
                webbrowser.open(url)
            try:server.serve_forever()
            except KeyboardInterrupt:pass
    except (OSError,ValueError,RuntimeError):
        parser.exit(2,"Could not start local Speak; verify local Python/model, permissions and port.\n")
    return 0


if __name__=="__main__":
    raise SystemExit(main())

