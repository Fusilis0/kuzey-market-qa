"""Command line interface: single question, batch, or interactive chat.

python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"
python ask.py --db ecommerce_dev.db --batch questions.json --out results.json
python ask.py --db ecommerce_dev.db --chat
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .config import ConfigError, Settings, load_settings
from .guard import Database
from .pipeline import AnswerEngine, QAResult


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass


def read_questions(path: str) -> list[dict[str, str]]:
    """Read a questions file: a list of objects with at least ``question`` (``id`` optional)."""
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(data, dict) and isinstance(data.get("questions"), list):
        data = data["questions"]
    if not isinstance(data, list):
        raise ValueError('questions.json bir liste olmalı: [{"id": ..., "question": ...}, ...]')
    questions: list[dict[str, str]] = []
    for i, item in enumerate(data, start=1):
        if isinstance(item, str):
            item = {"question": item}
        if not isinstance(item, dict) or not str(item.get("question") or "").strip():
            raise ValueError(f"{i}. soru geçersiz: 'question' alanı gerekli")
        questions.append({"id": str(item.get("id") or f"Q{i}"), "question": str(item["question"]).strip()})
    return questions


def write_results(path: str, results: list[dict[str, Any]]) -> None:
    out = Path(path)
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def print_result(result: QAResult, *, show_sql: bool = False, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return
    print(result.answer)
    if show_sql and result.sql:
        print(f"SQL: {result.sql}", file=sys.stderr)
    if result.rows is not None and result.status == "ok":
        print(f"({len(result.rows)} satır, {result.latency_ms} ms)", file=sys.stderr)


def run_batch(engine: AnswerEngine, questions: list[dict[str, str]], out_path: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    total = len(questions)
    for i, item in enumerate(questions, start=1):
        result = engine.ask(item["question"], qid=item["id"])
        results.append(result.to_dict())
        print(
            f"[{i}/{total}] {item['id']}: {result.status} ({result.latency_ms} ms, {result.attempts} çağrı)",
            file=sys.stderr,
        )
        # write after every question so a crash or an interrupt still leaves a usable file
        write_results(out_path, results)
    return results


def run_chat(engine: AnswerEngine) -> int:
    print("KuzeyMarketQA sohbet modu. Çıkmak için 'çık' veya Ctrl+C yazın.")
    print(
        "Asistan bir netleştirme sorusu sorarsa, sonraki satıra yanıtınızı yazın — ilk soruyla birleştirilir."
    )
    print("Netleştirmeyi iptal edip yeni soru sormak için: 'iptal'")
    n = 0
    pending: tuple[str, list[dict[str, str]]] | None = None
    while True:
        try:
            if pending is not None:
                line = input("\nNetleştirme yanıtı> ").strip()
            else:
                line = input("\nSoru> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        low = line.lower()
        if low in {"çık", "cik", "exit", "quit", "q"}:
            return 0
        if low in {"iptal", "vazgeç", "vazgec", "cancel"} and pending is not None:
            pending = None
            print("Netleştirme iptal edildi; yeni sorunuzu yazabilirsiniz.")
            continue

        n += 1
        if pending is not None:
            original, pairs = pending
            pairs[-1]["answer"] = line  # fill the answer for the clarification question just asked
            result = engine.ask(original, qid=f"C{n}", clarification=pairs)
            shown_question = original
        else:
            result = engine.ask(line, qid=f"C{n}")
            shown_question = line

        print(result.answer)
        if result.sql:
            print(f"  SQL: {result.sql}")
        if result.assumptions:
            print("  Varsayımlar: " + "; ".join(result.assumptions))

        if result.status == "clarify":
            # remember the original question and the clarification question the assistant just asked
            base = pending[1] if pending is not None else []
            base = [p for p in base if p["answer"]]
            pending = (shown_question, base + [{"question": result.answer, "answer": ""}])
        else:
            pending = None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ask.py",
        description="Kuzey Market veritabanına Türkçe soru sorun (soru -> SQL -> cevap).",
    )
    parser.add_argument("--db", help="SQLite veritabanı yolu (verilmezse KUZEYQA_DB ortam değişkeni)")
    parser.add_argument("--question", "-q", help="Tek soru")
    parser.add_argument("--batch", help="Toplu soru dosyası (JSON liste: id + question)")
    parser.add_argument("--out", help="Toplu çalıştırmada sonuç JSON dosyası (varsayılan: results.json)")
    parser.add_argument("--chat", action="store_true", help="Sohbet tarzı etkileşimli mod")
    parser.add_argument(
        "--model", help="LLM modelini geçici olarak değiştir (ör. deepseek/deepseek-v4.1-flash)"
    )
    parser.add_argument(
        "--provider",
        choices=["openrouter", "evren", "custom"],
        help="Sağlayıcıyı zorla (varsayılan: ortam değişkenlerine göre openrouter > evren > custom)",
    )
    parser.add_argument("--json", action="store_true", help="Tek soruda tam sonuç JSON'unu yazdır")
    parser.add_argument("--show-sql", action="store_true", help="Tek soruda SQL'i stderr'e yazdır")
    return parser


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)

    modes = [bool(args.question), bool(args.batch), bool(args.chat)]
    if sum(modes) == 0:
        parser.print_help()
        return 2
    if sum(modes) > 1:
        print(
            "Hata: --question, --batch ve --chat seçeneklerinden yalnızca birini kullanın.", file=sys.stderr
        )
        return 2

    try:
        settings: Settings = load_settings(db_path=args.db, model=args.model, provider=args.provider)
    except ConfigError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2

    if not settings.db_path:
        print("Hata: veritabanı yolu gerekli: --db <yol> (veya KUZEYQA_DB).", file=sys.stderr)
        return 2
    if not Path(settings.db_path).is_file():
        print(f"Hata: veritabanı bulunamadı: {settings.db_path}", file=sys.stderr)
        return 2

    try:
        db = Database(settings.db_path, settings)
    except Exception as exc:  # noqa: BLE001 - unreadable database file
        print(f"Hata: veritabanı açılamadı: {exc}", file=sys.stderr)
        return 2

    engine = AnswerEngine(settings, db)
    try:
        if args.question:
            result = engine.ask(args.question, qid="Q1")
            print_result(result, show_sql=args.show_sql, as_json=args.json)
            return 0

        if args.batch:
            try:
                questions = read_questions(args.batch)
            except (OSError, ValueError) as exc:
                print(f"Hata: soru dosyası okunamadı: {exc}", file=sys.stderr)
                return 2
            out_path = args.out or "results.json"
            results = run_batch(engine, questions, out_path)
            ok_count = sum(1 for r in results if r["status"] in {"ok", "clarify", "refuse"})
            print(f"Tamamlandı: {ok_count}/{len(results)} soru yanıtlandı → {out_path}", file=sys.stderr)
            return 0

        return run_chat(engine)
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
