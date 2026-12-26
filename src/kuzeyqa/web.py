"""Optional web UI (bonus): one page, one question box, the same pipeline as the CLI.

    python -m kuzeyqa.web --db eval/data/ecommerce_dev.db --port 8765

Colours: ARCA9 shared neutrals + Deep Lyons Blue (#1c4286, Sanzo Wada combination 126) as the accent.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .cli import _utf8_stdio
from .config import ConfigError, Settings, load_settings
from .guard import Database
from .pipeline import AnswerEngine

PAGE = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kuzey Market — Veri Asistanı</title>
<style>
  :root {
    --ink: #111314; --ink-soft: #34454c; --paper: #ffffff; --mineral: #a2b0ad;
    --accent: #1c4286; --accent-ink: #ffffff; --surface: #f4f6f7;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Segoe UI", system-ui, sans-serif; background: var(--surface); color: var(--ink); }
  header { background: var(--accent); color: var(--accent-ink); padding: 18px 24px; }
  header h1 { margin: 0; font-size: 20px; font-weight: 600; }
  header p { margin: 4px 0 0; font-size: 13px; opacity: .9; }
  main { max-width: 860px; margin: 0 auto; padding: 20px 16px 80px; }
  form { display: flex; gap: 8px; }
  input[type=text] { flex: 1; padding: 12px 14px; font-size: 15px; border: 1px solid var(--mineral);
    border-radius: 8px; background: var(--paper); color: var(--ink); }
  input[type=text]:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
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
  .meta { margin-top: 8px; font-size: 12px; color: var(--ink-soft); }
  .badge { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px;
    border: 1px solid var(--mineral); color: var(--ink-soft); margin-right: 6px; }
  .badge.ok { background: #e7edf8; border-color: var(--accent); color: var(--accent); }
  .badge.refuse { background: #fbeaea; border-color: #802626; color: #802626; }
  .badge.clarify { background: #fdf6dd; border-color: #a6a159; color: #5c5a2a; }
  .badge.error { background: #fbeaea; border-color: #802626; color: #802626; }
  .err { color: #802626; margin-top: 12px; }
</style>
</head>
<body>
<header>
  <h1>Kuzey Market — Veri Asistanı</h1>
  <p>Türkçe sorun; sistem SQL'e çevirsin, yalnızca okuma yapsın ve sonucu açık bir cümleyle söylesin.</p>
</header>
<main>
  <form id="f">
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
document.getElementById("f").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const input = document.getElementById("q"); const btn = document.getElementById("b");
  const question = input.value.trim(); if (!question) return;
  btn.disabled = true; btn.textContent = "Düşünüyor…";
  const card = el("div", "qa");
  card.appendChild(el("div", "q", question));
  const loading = el("div", "a", "Soru SQL'e çevriliyor…"); card.appendChild(loading);
  document.getElementById("log").prepend(card);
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
    btn.disabled = false; btn.textContent = "Sor"; input.value = ""; input.focus();
  }
});
</script>
</body>
</html>
"""


def make_handler(engine: AnswerEngine, settings: Settings) -> type[BaseHTTPRequestHandler]:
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

        def do_GET(self) -> None:  # noqa: N802
            if self.path in {"/", "/index.html"}:
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/ask":
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > 20_000:
                self._send(400, json.dumps({"error": "Geçersiz istek."}).encode("utf-8"), "application/json")
                return
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                question = str(payload.get("question") or "").strip()
            except (ValueError, AttributeError):
                question = ""
            if not question:
                self._send(400, json.dumps({"error": "Soru boş."}).encode("utf-8"), "application/json")
                return
            with lock:
                result = engine.ask(question[:1000], qid="WEB")
            data = result.to_dict()
            self._send(
                200, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
            )

    return Handler


def run(db_path: str, host: str, port: int, model: str | None = None) -> int:
    try:
        settings = load_settings(db_path=db_path, model=model)
    except ConfigError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2
    if not Path(db_path).is_file():
        print(f"Hata: veritabanı bulunamadı: {db_path}", file=sys.stderr)
        return 2
    db = Database(db_path, settings)
    engine = AnswerEngine(settings, db)
    server = ThreadingHTTPServer((host, port), make_handler(engine, settings))
    print(f"KuzeyMarketQA arayüzü: http://{host}:{port}  (model: {settings.model}) — kapatmak için Ctrl+C")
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
    args = parser.parse_args(argv)
    return run(args.db, args.host, args.port, args.model)


if __name__ == "__main__":
    raise SystemExit(main())
