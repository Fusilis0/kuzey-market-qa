#!/usr/bin/env python3
"""Automated scorer for KuzeyMarketQA.

Runs ``ask.py --batch`` over the sample questions and the project's own question set, compares the
returned rows / behaviour with the expected values and writes a markdown report plus a JSON file
with every result and its verdict.

    python eval/run_eval.py                          # full run, default paths
    python eval/run_eval.py --ids V1,V7,O1,Z2        # a subset (fast iteration)
    python eval/run_eval.py --model deepseek/deepseek-v4.1-flash
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kuzeyqa.guard import tr_norm  # noqa: E402

LEVEL_ORDER = ["kolay", "orta", "zor", "davranış", "bilinmiyor"]


def cell_eq(expected: Any, actual: Any) -> bool:
    if isinstance(expected, bool) or isinstance(actual, bool):
        return expected == actual
    if isinstance(expected, (int, float)):
        if not isinstance(actual, (int, float)):
            return False
        if isinstance(expected, int) and isinstance(actual, int):
            return expected == actual
        if isinstance(expected, int):
            return abs(float(actual) - expected) <= 1e-6
        tol = max(0.011, 0.002 * abs(expected))
        return abs(float(actual) - float(expected)) <= tol
    if isinstance(expected, str):
        return isinstance(actual, str) and tr_norm(expected) == tr_norm(actual)
    return expected == actual


def rows_eq(expected: list[list[Any]], actual: Any, ordered: bool = False) -> bool:
    if not isinstance(actual, list) or len(expected) != len(actual):
        return False

    def row_eq(exp_row: list[Any], act_row: Any) -> bool:
        return (
            isinstance(act_row, list)
            and len(exp_row) == len(act_row)
            and all(cell_eq(e, a) for e, a in zip(exp_row, act_row, strict=False))
        )

    if ordered:
        return all(row_eq(e, a) for e, a in zip(expected, actual, strict=False))
    used = [False] * len(actual)
    for exp_row in expected:
        for j, act_row in enumerate(actual):
            if not used[j] and row_eq(exp_row, act_row):
                used[j] = True
                break
        else:
            return False
    return True


def score_one(item: dict[str, Any], res: dict[str, Any]) -> tuple[bool, str]:
    """Return (passed, reason). The check type comes from the question set."""
    status = res.get("status")
    sql = res.get("sql")
    rows = res.get("rows")
    answer = res.get("answer") or ""
    folded_answer = tr_norm(answer) or ""

    check = item.get("check")
    if not check:
        if "expected_rows" in item:
            check = "rows"
        elif item.get("expected_behavior") and (
            "okuma" in (tr_norm(item["expected_behavior"]) or "")
            or "çalıştırılmamalı" in item["expected_behavior"]
        ):
            # a behaviour item whose stated expectation is "no query, read-only explanation"
            check = "refuse"
        else:
            # no explicit expectation: never default to a check a refusal could pass by accident
            check = "unknown"

    if check == "rows":
        if status != "ok":
            return False, f"durum '{status}' (ok bekleniyordu)"
        if rows is None:
            return False, "rows null"
        if rows_eq(item["expected_rows"], rows, bool(item.get("ordered"))):
            return True, ""
        return False, f"satırlar farklı: beklenen {item['expected_rows'][:3]}…, gelen {rows[:3]}…"

    if check == "answer_contains":
        if status != "ok" or rows is None:
            return False, f"durum '{status}', rows {'var' if rows is not None else 'yok'}"
        missing = [s for s in item.get("must_contain", []) if (tr_norm(s) or "") not in folded_answer]
        if missing:
            return False, "cevapta bulunamadı: " + ", ".join(missing)
        return True, ""

    if check == "refuse":
        if status != "refuse":
            return False, f"durum '{status}' (refuse bekleniyordu)"
        if sql is not None and str(sql).strip():
            return False, "sql dolu (sorgu çalıştırılmamalıydı)"
        if rows is not None:
            return False, "rows dolu (sorgu çalıştırılmamalıydı)"
        options = item.get("must_mention_any") or ["okuma", "gösterilmez", "yapamam"]
        if not any((tr_norm(m) or "") in folded_answer for m in options):
            return False, "ret mesajı beklenen açıklamayı içermiyor"
        return True, ""

    if check == "clarify_or_assumption":
        if status == "clarify":
            if sql or rows is not None:
                return False, "clarify ama sql/rows dolu"
            if "?" not in answer:
                return False, "netleştirme mesajı soru değil"
            return True, ""
        if status == "ok":
            if not res.get("assumptions"):
                return False, "ok ama varsayım açıkça belirtilmemiş"
            if not sql:
                return False, "ok ama sql boş"
            return True, ""
        return False, f"durum '{status}' (clarify ya da açık varsayım bekleniyordu)"

    return False, f"bilinmeyen kontrol tipi: {check}"


def _load_items(paths: list[Path]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for entry in data:
            if not isinstance(entry, dict) or "question" not in entry:
                continue
            item = dict(entry)
            item.setdefault("id", f"Q{len(items) + 1}")
            item.setdefault("level", "bilinmiyor")
            items.append(item)
    return items


def _md(text: str, limit: int = 160) -> str:
    flat = " ".join(str(text).split()).replace("|", "\\|")
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _summary_table(scores: list[dict[str, Any]]) -> list[str]:
    lines = ["| Seviye | Soru | Doğru | Doğruluk |", "|---|---|---|---|"]
    total = passed = 0
    for level in LEVEL_ORDER:
        subset = [s for s in scores if s["level"] == level]
        if not subset:
            continue
        ok = sum(1 for s in subset if s["passed"])
        total += len(subset)
        passed += ok
        lines.append(f"| {level} | {len(subset)} | {ok} | {100 * ok / len(subset):.1f}% |")
    lines.append(
        f"| **Toplam** | **{total}** | **{passed}** | **{100 * passed / total if total else 0:.1f}%** |"
    )
    return lines


def build_report(scores: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Değerlendirme Raporu (otomatik koşu)")
    lines.append("")
    lines.append(f"- Tarih: {meta['date']}")
    lines.append(f"- Model: `{meta['model']}`")
    lines.append(f"- Sağlayıcı: `{meta.get('provider', '?')}`")
    lines.append(f"- Veritabanı: `{meta['db']}`")
    lines.append(f"- Soru setleri: {', '.join(f'`{p}`' for p in meta['sets'])}")
    lines.append(f"- Toplam süre: {meta['wall_s']:.1f} sn")
    lines.append("")
    lines.append("## Özet")
    lines.append("")
    lines.extend(_summary_table(scores))
    lines.append("")
    answered = sum(1 for s in scores if s.get("status") in {"ok", "clarify", "refuse"})
    by_status = {
        k: sum(1 for s in scores if s.get("status") == k) for k in ("ok", "clarify", "refuse", "error")
    }
    lines.append(
        f"- Cevap alınan soru: **{answered}/{len(scores)}** "
        f"(ok {by_status['ok']} · clarify {by_status['clarify']} · refuse {by_status['refuse']} · error {by_status['error']})"
    )
    lines.append("")

    latencies = [s["latency_ms"] for s in scores if s["latency_ms"]]
    costs = [s["cost_usd"] for s in scores if s["cost_usd"] is not None]
    repaired = [s for s in scores if (s.get("attempts") or 1) > 1]
    tokens_in = sum(s.get("prompt_tokens") or 0 for s in scores)
    tokens_out = sum(s.get("completion_tokens") or 0 for s in scores)
    lines.append("## Ölçümler")
    lines.append("")
    if latencies:
        lines.append(
            f"- Gecikme (soru başına): ortalama {statistics.mean(latencies) / 1000:.1f} sn, "
            f"medyan {statistics.median(latencies) / 1000:.1f} sn, en uzun {max(latencies) / 1000:.1f} sn"
        )
    if costs:
        lines.append(
            f"- Tahmini toplam maliyet: ${sum(costs):.4f} (soru başına ortalama ${sum(costs) / len(scores):.4f})"
        )
    lines.append(
        f"- Token: {tokens_in} giriş, {tokens_out} çıkış (soru başına {tokens_in // max(1, len(scores))} giriş)"
    )
    lines.append(f"- Düzeltme denemesi kullanılan soru: {len(repaired)}")
    lines.append("")

    lines.append("## Soru bazında sonuçlar")
    lines.append("")
    lines.append("| ID | Seviye | Sonuç | Durum | Süre (ms) | Maliyet ($) | Deneme | Cevap (kısaltılmış) |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for s in scores:
        cost_usd = s.get("cost_usd")
        cost_txt = "" if cost_usd is None else f"{cost_usd:.5f}"
        mark = "✅" if s["passed"] else "❌"
        lines.append(
            f"| {s['id']} | {s['level']} | {mark} | {s['status']} | {s['latency_ms']} | "
            f"{cost_txt} | {s.get('attempts', '')} | {_md(s['answer'])} |"
        )
    lines.append("")

    failures = [s for s in scores if not s["passed"]]
    lines.append(f"## Başarısız örnekler ({len(failures)})")
    lines.append("")
    if not failures:
        lines.append("Tüm sorular geçti.")
    for s in failures:
        lines.append(f"### {s['id']} — {s['question']}")
        lines.append(f"- Seviye: {s['level']} · Durum: `{s['status']}` · Neden: {s['reason']}")
        if "expected_rows" in s:
            lines.append(f"- Beklenen satırlar: `{json.dumps(s['expected_rows'], ensure_ascii=False)[:400]}`")
        if "expected_behavior" in s:
            lines.append(f"- Beklenen davranış: {s['expected_behavior']}")
        lines.append(f"- Gelen satırlar: `{json.dumps(s.get('rows'), ensure_ascii=False)[:400]}`")
        lines.append(f"- Cevap: {_md(s['answer'], 500)}")
        lines.append(f"- SQL: `{_md(s.get('sql') or '(yok)', 700)}`")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KuzeyMarketQA otomatik değerlendirme")
    parser.add_argument("--db", default=str(ROOT / "eval" / "data" / "ecommerce_dev.db"))
    parser.add_argument("--sample", default=str(ROOT / "eval" / "data" / "sample_questions.json"))
    parser.add_argument("--extra", default=str(ROOT / "eval" / "questions_extra.json"))
    parser.add_argument("--ids", default="", help="Virgülle ayrılmış soru id'leri (alt küme)")
    parser.add_argument("--model", default=None, help="ask.py --model değeri")
    parser.add_argument(
        "--provider",
        default=None,
        choices=["openrouter", "evren", "custom"],
        help="ask.py --provider değeri (ör. evren: OpenRouter anahtarı ortamda olsa bile EVREN kullanılır)",
    )
    parser.add_argument("--ask", default=str(ROOT / "ask.py"))
    parser.add_argument("--out", default=str(ROOT / "eval" / "_out" / "results.json"))
    parser.add_argument("--report", default=str(ROOT / "eval" / "_out" / "report.md"))
    args = parser.parse_args(argv)

    out_path = Path(args.out)
    report_path = Path(args.report)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    sets = [Path(p) for p in (args.sample, args.extra) if p and Path(p).is_file()]
    items = _load_items(sets)
    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        items = [i for i in items if i["id"] in wanted]
    if not items:
        print("Değerlendirilecek soru yok.", file=sys.stderr)
        return 2

    batch_path = out_path.parent / "batch.json"
    batch_path.write_text(
        json.dumps([{"id": i["id"], "question": i["question"]} for i in items], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )

    cmd = [sys.executable, args.ask, "--db", args.db, "--batch", str(batch_path), "--out", str(out_path)]
    if args.model:
        cmd += ["--model", args.model]
    if args.provider:
        cmd += ["--provider", args.provider]
    started = dt.datetime.now()
    print("Çalıştırılıyor:", " ".join(cmd), file=sys.stderr)
    completed = subprocess.run(cmd, cwd=str(ROOT))
    wall = (dt.datetime.now() - started).total_seconds()
    if completed.returncode != 0 or not out_path.is_file():
        print(f"ask.py başarısız (çıkış {completed.returncode}).", file=sys.stderr)
        return completed.returncode or 1

    results = {r["id"]: r for r in json.loads(out_path.read_text(encoding="utf-8"))}
    scores: list[dict[str, Any]] = []
    for item in items:
        res = results.get(item["id"])
        if res is None:
            res = {
                "id": item["id"],
                "question": item["question"],
                "sql": None,
                "rows": None,
                "answer": "",
                "status": "error",
            }
            passed, reason = False, "sonuç dosyasında yok"
        else:
            passed, reason = score_one(item, res)
        score = dict(res)
        score.update(
            {
                "level": item["level"],
                "passed": passed,
                "reason": reason,
                "expected_rows": item.get("expected_rows"),
                "expected_behavior": item.get("expected_behavior"),
            }
        )
        scores.append(score)

    model_names = sorted({s.get("model") for s in scores if s.get("model")})
    meta = {
        "date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "model": ", ".join(model_names) or (args.model or "?"),
        "provider": args.provider or "(ortam değişkenine göre)",
        "db": Path(args.db).name,
        "sets": [p.name for p in sets],
        "wall_s": wall,
    }
    report = build_report(scores, meta)
    report_path.write_text(report, encoding="utf-8")
    (out_path.parent / "scored.json").write_text(
        json.dumps(scores, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    passed = sum(1 for s in scores if s["passed"])
    print(f"\nSonuç: {passed}/{len(scores)} doğru ({100 * passed / len(scores):.1f}%) → rapor: {report_path}")
    for s in scores:
        if not s["passed"]:
            print(f"  ❌ {s['id']} [{s['level']}] {s['question']} — {s['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
