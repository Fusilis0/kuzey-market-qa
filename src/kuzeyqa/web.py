"""Optional web UI (bonus): one page, one question box, the same pipeline as the CLI.

    python -m kuzeyqa.web --db eval/data/ecommerce_dev.db --port 8765

Colours: ARCA9 shared neutrals + Deep Lyons Blue (#1c4286, Sanzo Wada combination 126) as the accent.

The page also lets a tester pick the key source (OpenRouter / EVREN / a custom OpenAI-compatible
endpoint) and paste an API key when no key is configured in the environment. The key is held in this
server process's memory only: it is never written to disk, never logged and never echoed back to the page.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .cli import _utf8_stdio
from .config import (
    EVREN_BASE_URL,
    EVREN_DEFAULT_MODEL,
    OPENROUTER_BASE_URL,
    OPENROUTER_DEFAULT_MODEL,
    ConfigError,
    Settings,
    load_settings,
)
from .guard import Database
from .pipeline import AnswerEngine

PROVIDERS: dict[str, dict[str, str]] = {
    "openrouter": {
        "label": "OpenRouter (teslim varsayılanı)",
        "base_url": OPENROUTER_BASE_URL,
        "default_model": OPENROUTER_DEFAULT_MODEL,
        "hint": "Ücretsiz aday: particle-ai/particle-1:free (doğru ama kredisiz anahtarda 429 alabilir)",
    },
    "evren": {
        "label": "EVREN gateway (geliştirme)",
        "base_url": EVREN_BASE_URL,
        "default_model": EVREN_DEFAULT_MODEL,
        "hint": "EVREN_API_KEY ile çalışır.",
    },
    "custom": {
        "label": "Özel OpenAI-uyumlu uç (ör. Ollama, vLLM)",
        "base_url": "http://127.0.0.1:11434/v1",
        "default_model": "",
        "hint": "Örnek: http://127.0.0.1:11434/v1 ve model adı (ör. qwen3:8b).",
    },
}

PLACEHOLDER = Settings(provider="none", base_url="", api_key="", model="")

PAGE = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kuzey Market — Veri Asistanı</title>
<style>
  :root {
    --ink: #111314; --ink-soft: #34454c; --paper: #ffffff; --mineral: #a2b0ad;
    --accent: #1c4286; --accent-ink: #ffffff; --surface: #f4f6f7; --danger: #802626;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Segoe UI", system-ui, sans-serif; background: var(--surface); color: var(--ink); }
  header { background: var(--accent); color: var(--accent-ink); padding: 18px 24px; display: flex;
    flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; }
  header h1 { margin: 0; font-size: 20px; font-weight: 600; }
  header p { margin: 4px 0 0; font-size: 13px; opacity: .9; }
  .conn { font-size: 12.5px; background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.45);
    border-radius: 8px; padding: 6px 10px; max-width: 420px; }
  .conn b { font-weight: 600; }
  main { max-width: 860px; margin: 0 auto; padding: 20px 16px 80px; }
  form.ask { display: flex; gap: 8px; }
  input[type=text], input[type=password], select { padding: 11px 12px; font-size: 15px; border: 1px solid var(--mineral);
    border-radius: 8px; background: var(--paper); color: var(--ink); width: 100%; }
  input:focus, select:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
  button { padding: 12px 20px; font-size: 15px; border: 0; border-radius: 8px;
    background: var(--accent); color: var(--accent-ink); cursor: pointer; font-weight: 600; }
  button:disabled { opacity: .55; cursor: wait; }
  .examples { margin: 12px 0 0; display: flex; flex-wrap: wrap; gap: 6px; }
  .examples button { background: var(--paper); color: var(--accent); border: 1px solid var(--mineral);
    font-weight: 500; font-size: 13px; padding: 6px 10px; }
  .qa { background: var(--paper); border: 1px solid var(--mineral); border-radius: 10px;
    padding: 14px 16px; margin-top: 16px; }
  .q { font-weight: 600; color: var(--ink); margin-bottom: 8px; }
  .a { font-size: 15px; line-height: 1.5; white-space: pre-wrap; color: var(--ink); }
  .a.assumption { color: var(--ink-soft); }
  details { margin-top: 10px; font-size: 13px; color: var(--ink-soft); }
  summary { cursor: pointer; }
  code, pre { font-family: Consolas, "Cascadia Mono", monospace; font-size: 12.5px; }
  pre { background: var(--surface); padding: 10px; border-radius: 6px; overflow-x: auto; margin: 8px 0 0; }
  .badge { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px;
    border: 1px solid var(--mineral); color: var(--ink-soft); margin-right: 6px; }
  .badge.ok { background: #e7edf8; border-color: var(--accent); color: var(--accent); }
  .badge.refuse, .badge.error { background: #fbeaea; border-color: var(--danger); color: var(--danger); }
  .badge.clarify { background: #fdf6dd; border-color: #a6a159; color: #5c5a2a; }
  .err { color: var(--danger); margin-top: 12px; }
  .panel { background: var(--paper); border: 1px solid var(--mineral); border-radius: 10px; padding: 14px 16px; margin-bottom: 16px; }
  .panel h2 { margin: 0 0 4px; font-size: 15px; }
  .panel .sub { font-size: 12.5px; color: var(--ink-soft); margin: 0 0 12px; }
  .grid { display: grid; grid-template-columns: 170px 1fr; gap: 8px 10px; align-items: center; }
  .grid label { font-size: 13px; color: var(--ink-soft); }
  .row { display: flex; gap: 8px; align-items: center; margin-top: 12px; flex-wrap: wrap; }
  .row .note { font-size: 12px; color: var(--ink-soft); }
  .ok-text { color: var(--accent); font-size: 13px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>Kuzey Market — Veri Asistanı</h1>
    <p>Türkçe sorun; sistem SQL'e çevirsin, yalnızca okuma yapsın ve sonucu açık bir cümleyle söylesin.</p>
  </div>
  <div class="conn" id="conn">Bağlantı kontrol ediliyor…</div>
</header>
<main>
  <details class="panel" id="panel" open>
    <summary>Bağlantı: API anahtarı kaynağı</summary>
    <p class="sub">Ortam değişkeni tanımlıysa sistem onu kullanır. Değilse buradan bir kaynak seçip anahtarı
      yapıştırabilirsiniz. Anahtar yalnızca bu sunucunun belleğinde tutulur; diske yazılmaz, sayfaya geri gönderilmez.</p>
    <div class="grid">
      <label for="provider">Sağlayıcı</label>
      <select id="provider"></select>
      <label for="apikey">API anahtarı</label>
      <input id="apikey" type="password" autocomplete="off" spellcheck="false" placeholder="Anahtarı buraya yapıştırın">
      <label for="baseurl">Uç adresi (base URL)</label>
      <input id="baseurl" type="text" autocomplete="off" spellcheck="false">
      <label for="model">Model</label>
      <input id="model" type="text" autocomplete="off" spellcheck="false">
    </div>
    <div class="row">
      <button type="button" id="save">Kaydet ve kullan</button>
      <button type="button" id="clear" style="background:var(--paper); color:var(--accent); border:1px solid var(--mineral)">Temizle</button>
      <span class="note" id="hint"></span>
    </div>
    <div class="err" id="cerr"></div>
  </details>
  <form class="ask" id="f">
    <input id="q" type="text" autocomplete="off" placeholder="Örn. Mart ayında kaç sipariş verildi?" autofocus>
    <button id="b" type="submit">Sor</button>
  </form>
  <div class="examples" id="ex"></div>
  <div id="log"></div>
</main>
<script>
const EXAMPLES = [
  "Şu anda satışta kaç ürün var?",
  "2025 yılının toplam cirosu ne kadar?",
  "2025 yılında aylara göre ciro nasıl dağıldı?",
  "Elektronik kategorisinin (alt kategoriler dahil) 2025 cirosu ne kadar?",
  "En çok iade edilen kategori hangisi?"
];
const exBox = document.getElementById("ex");
for (const text of EXAMPLES) {
  const b = document.createElement("button");
  b.type = "button"; b.textContent = text;
  b.onclick = () => { document.getElementById("q").value = text; document.getElementById("f").requestSubmit(); };
  exBox.appendChild(b);
}
function el(tag, cls, text) { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; }
const $ = (id) => document.getElementById(id);
let PROVIDERS = {};
let STATUS = {configured: false, provider: "none", model: "", source: "none", options: []};

function renderStatus() {
  const conn = $("conn");
  if (STATUS.configured) {
    conn.textContent = "";
    conn.appendChild(document.createTextNode("Bağlı: "));
    const b = document.createElement("b"); b.textContent = STATUS.provider; conn.appendChild(b);
    conn.appendChild(document.createTextNode(" · model: " + STATUS.model + " · kaynak: " + STATUS.source));
    $("b").disabled = false;
    $("panel").open = false;
  } else {
    conn.textContent = "API anahtarı yok — aşağıdan bir sağlayıcı seçip anahtar girin.";
    $("b").disabled = true;
  }
}
function fillProviders(selected) {
  const sel = $("provider"); sel.textContent = "";
  for (const [id, p] of Object.entries(PROVIDERS)) {
    const o = document.createElement("option"); o.value = id; o.textContent = p.label; sel.appendChild(o);
  }
  sel.value = selected && PROVIDERS[selected] ? selected : Object.keys(PROVIDERS)[0];
  onProviderChange(false);
  if (sel.tagName === "SELECT") { sel.addEventListener("change", () => onProviderChange(true)); }
}
function onProviderChange(fill) {
  const p = PROVIDERS[$("provider").value]; if (!p) return;
  if (fill || !$("baseurl").value) $("baseurl").value = p.base_url;
  if (fill || !$("model").value) $("model").value = p.default_model;
  $("hint").textContent = p.hint || "";
}
async function loadStatus() {
  const r = await fetch("/api/status"); const s = await r.json();
  STATUS = s; PROVIDERS = s.providers || {};
  fillProviders(s.provider !== "none" ? s.provider : s.options[0]);
  if (s.provider !== "custom" && s.provider !== "none") {
    $("baseurl").value = (PROVIDERS[s.provider] || {}).base_url || "";
    $("model").value = s.model || "";
  }
  renderStatus();
}
$("save").addEventListener("click", async () => {
  $("cerr").textContent = "";
  const payload = {provider: $("provider").value, api_key: $("apikey").value.trim(), model: $("model").value.trim(), base_url: $("baseurl").value.trim()};
  if (!payload.api_key) { $("cerr").textContent = "API anahtarı gerekli."; return; }
  const r = await fetch("/api/config", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
  const d = await r.json();
  if (!r.ok) { $("cerr").textContent = d.error || "Kaydedilemedi."; return; }
  $("apikey").value = "";
  await loadStatus();
});
$("clear").addEventListener("click", async () => {
  $("cerr").textContent = "";
  const r = await fetch("/api/config", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({clear: true})});
  if (r.ok) { $("apikey").value = ""; await loadStatus(); }
});
$("f").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const input = $("q"); const btn = $("b");
  const question = input.value.trim(); if (!question) return;
  btn.disabled = true; btn.textContent = "Düşünüyor…";
  const card = el("div", "qa");
  card.appendChild(el("div", "q", question));
  const loading = el("div", "a", "Soru SQL'e çevriliyor…"); card.appendChild(loading);
  $("log").prepend(card);
  try {
    const resp = await fetch("/api/ask", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({question})});
    const data = await resp.json();
    loading.remove();
    if (data.error) { card.appendChild(el("div", "err", data.error)); return; }
    const status = data.status || "ok";
    const badges = el("div"); badges.appendChild(el("span", "badge " + status, status));
    if (data.model) badges.appendChild(el("span", "badge", data.model));
    if (data.latency_ms !== undefined) badges.appendChild(el("span", "badge", data.latency_ms + " ms"));
    card.appendChild(badges);
    card.appendChild(el("div", "a", data.answer));
    const det = document.createElement("details");
    const sum = document.createElement("summary"); sum.textContent = "SQL ve satırlar";
    det.appendChild(sum);
    if (data.sql) { const pre = document.createElement("pre"); pre.textContent = data.sql; det.appendChild(pre); }
    if (data.rows) {
      const pre = document.createElement("pre");
      const lines = [];
      for (const r of data.rows) lines.push(r.map(v => v === null ? "NULL" : String(v)).join(" | "));
      pre.textContent = lines.join("\\n");
      det.appendChild(pre);
    }
    card.appendChild(det);
    if (data.assumptions && data.assumptions.length) card.appendChild(el("div", "a assumption", "Varsayımlar: " + data.assumptions.join("; ")));
  } catch (e) {
    loading.textContent = "Sunucuya ulaşılamadı: " + e;
  } finally {
    btn.disabled = !STATUS.configured; btn.textContent = "Sor"; input.value = ""; input.focus();
  }
});
loadStatus();
</script>
</body>
</html>
"""


class Runtime:
    """Mutable connection state for one web server process (key kept in memory only)."""

    def __init__(self, settings: Settings) -> None:
        self._lock = threading.Lock()
        self.settings = settings
        self.source = "ortam değişkeni" if settings.api_key else "yok"

    def get(self) -> Settings:
        with self._lock:
            return self.settings

    def status(self) -> dict[str, Any]:
        with self._lock:
            s = self.settings
            return {
                "configured": bool(s.api_key),
                "provider": s.provider,
                "model": s.model,
                "source": self.source,
                "options": list(PROVIDERS),
                "providers": PROVIDERS,
            }

    def configure(self, payload: dict[str, Any]) -> tuple[bool, str]:
        if payload.get("clear"):
            with self._lock:
                self.settings = replace(self.settings, provider="none", base_url="", api_key="", model="")
                self.source = "yok"
            return True, "Temizlendi."
        provider = str(payload.get("provider") or "").strip().lower()
        api_key = str(payload.get("api_key") or "").strip()
        if provider not in PROVIDERS:
            return False, "Bilinmeyen sağlayıcı."
        if not api_key:
            return False, "API anahtarı gerekli."
        if len(api_key) > 400 or any(ch in api_key for ch in "\r\n\t "):
            return False, "API anahtarı geçersiz görünüyor."
        info = PROVIDERS[provider]
        base_url = str(payload.get("base_url") or "").strip() or info["base_url"]
        if not base_url.lower().startswith(("http://", "https://")):
            return False, "Uç adresi http:// veya https:// ile başlamalı."
        if "://" in base_url and "@" in base_url.split("://", 1)[1].split("/", 1)[0]:
            return False, "Uç adresi kullanıcı bilgisi içeremez."
        model = str(payload.get("model") or "").strip() or info["default_model"]
        if not model:
            return False, "Bu sağlayıcı için model adı gerekli."
        with self._lock:
            self.settings = replace(
                self.settings,
                provider=provider,
                base_url=base_url.rstrip("/"),
                api_key=api_key,
                model=model[:200],
            )
            self.source = "web formu (bellekte)"
        return True, "Kaydedildi."


def make_handler(engine: AnswerEngine, runtime: Runtime) -> type[BaseHTTPRequestHandler]:
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
            return

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: dict[str, Any]) -> None:
            self._send(
                status,
                json.dumps(data, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

        def _read_json(self, limit: int = 20_000) -> dict[str, Any] | None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > limit:
                return None
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return None
            return payload if isinstance(payload, dict) else None

        def do_GET(self) -> None:  # noqa: N802
            if self.path in {"/", "/index.html"}:
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif self.path == "/api/status":
                self._json(200, runtime.status())
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")

        def do_POST(self) -> None:  # noqa: N802
            if self.path == "/api/config":
                payload = self._read_json(8_000)
                if payload is None:
                    self._json(400, {"error": "Geçersiz istek."})
                    return
                ok, message = runtime.configure(payload)
                self._json(200 if ok else 400, {"ok": ok, "message": message, "error": "" if ok else message})
                return
            if self.path != "/api/ask":
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            payload = self._read_json(20_000)
            question = str((payload or {}).get("question") or "").strip()
            if not question:
                self._json(400, {"error": "Soru boş."})
                return
            if not runtime.get().api_key:
                self._json(
                    400,
                    {
                        "error": "Önce yukarıdaki panelden bir sağlayıcı seçip API anahtarı girin.",
                        "status": "error",
                    },
                )
                return
            engine.settings = runtime.get()
            with lock:
                result = engine.ask(question[:1000], qid="WEB")
            self._json(200, result.to_dict())

    return Handler


def run(db_path: str, host: str, port: int, model: str | None = None, open_browser: bool = False) -> int:
    try:
        settings = load_settings(db_path=db_path, model=model)
    except ConfigError:
        # no key in the environment: the page asks for one in its connection panel
        settings = replace(PLACEHOLDER, db_path=db_path)
    if not Path(db_path).is_file():
        print(f"Hata: veritabanı bulunamadı: {db_path}", file=sys.stderr)
        return 2
    db = Database(db_path, settings)
    engine = AnswerEngine(settings, db)
    runtime = Runtime(settings)
    server = ThreadingHTTPServer((host, port), make_handler(engine, runtime))
    state = "anahtar ortamdan" if settings.api_key else "anahtar yok: sayfadaki panelden girin"
    print(f"KuzeyMarketQA arayüzü: http://{host}:{port}  ({state}) — kapatmak için Ctrl+C")
    if open_browser:
        import webbrowser

        threading.Timer(0.8, lambda: webbrowser.open(f"http://{host}:{port}/")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        db.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    parser = argparse.ArgumentParser(prog="python -m kuzeyqa.web", description="KuzeyMarketQA web arayüzü")
    parser.add_argument("--db", default="eval/data/ecommerce_dev.db", help="SQLite veritabanı yolu")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--model", default=None)
    parser.add_argument("--open", action="store_true", help="tarayıcıyı otomatik aç")
    args = parser.parse_args(argv)
    return run(args.db, args.host, args.port, args.model, open_browser=args.open)


if __name__ == "__main__":
    raise SystemExit(main())
