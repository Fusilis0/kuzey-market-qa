#!/usr/bin/env python3
"""Live test of the clarification follow-up flow.

For each case in ``eval/clarify_questions.json``:
1. ask the ambiguous question          -> expect ``status = clarify`` with null sql/rows;
2. send the user's answer as a follow-up -> the original question and the clarification question
   are combined into ONE prompt, so the model must now answer the original question
   (``status = ok``) and the answer must contain the expected value.

    python eval/run_clarify.py --provider evren
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kuzeyqa.config import load_settings  # noqa: E402
from kuzeyqa.guard import Database, tr_norm  # noqa: E402
from kuzeyqa.pipeline import AnswerEngine  # noqa: E402


def contains(answer: str, needles: list[str]) -> bool:
    folded = tr_norm(answer) or ""
    return all((tr_norm(n) or "") in folded for n in needles)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Netleştirme (clarify) takip akışı canlı testi")
    parser.add_argument("--db", default=str(ROOT / "eval" / "data" / "ecommerce_dev.db"))
    parser.add_argument("--cases", default=str(ROOT / "eval" / "clarify_questions.json"))
    parser.add_argument("--provider", default=None, choices=["openrouter", "evren", "custom"])
    parser.add_argument("--model", default=None)
    parser.add_argument("--out", default=str(ROOT / "eval" / "_out" / "clarify_results.json"))
    args = parser.parse_args(argv)

    settings = load_settings(db_path=args.db, model=args.model, provider=args.provider)
    cases: list[dict[str, Any]] = json.loads(Path(args.cases).read_text(encoding="utf-8-sig"))
    db = Database(args.db, settings)
    engine = AnswerEngine(settings, db)
    rows_out: list[dict[str, Any]] = []
    started = dt.datetime.now()
    try:
        for case in cases:
            first = engine.ask(case["question"], qid=f"{case['id']}-1")
            first_ok = first.status == "clarify" and first.sql is None and first.rows is None
            followup = engine.ask(
                case["question"],
                qid=f"{case['id']}-2",
                clarification=[{"question": first.answer, "answer": case["answer"]}],
            )
            has_value = contains(followup.answer, case["expected_contains"])
            # numeric check when the value appears as a row (int) or as a float row
            num_ok = True
            if followup.rows and isinstance(case.get("expected_value"), (int, float)):
                flat = [v for row in followup.rows for v in row if isinstance(v, (int, float))]
                exp = float(case["expected_value"])
                num_ok = any(abs(float(v) - exp) <= max(0.05, 0.002 * abs(exp)) for v in flat)
            second_ok = followup.status == "ok" and has_value and num_ok
            passed = bool(first_ok and second_ok)
            rec = {
                "id": case["id"],
                "question": case["question"],
                "answer": case["answer"],
                "first_status": first.status,
                "first_answer": first.answer,
                "first_latency_ms": first.latency_ms,
                "followup_status": followup.status,
                "followup_answer": followup.answer,
                "followup_sql": followup.sql,
                "followup_rows": followup.rows,
                "followup_latency_ms": followup.latency_ms,
                "followup_attempts": followup.attempts,
                "passed": passed,
                "why": ""
                if passed
                else "; ".join(
                    x
                    for x in (
                        "" if first_ok else f"ilk tur clarify değil ({first.status})",
                        "" if followup.status == "ok" else f"takip durumu {followup.status}",
                        "" if has_value else f"cevapta yok: {case['expected_contains']}",
                        "" if num_ok else "sayısal değer beklenenle uyuşmuyor",
                    )
                    if x
                ),
            }
            rows_out.append(rec)
            print(
                f"{case['id']}: ilk={first.status} -> takip={followup.status} "
                f"{'✅' if passed else '❌ ' + rec['why']} | {followup.answer[:120]}",
                flush=True,
            )
    finally:
        db.close()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "date": started.strftime("%Y-%m-%d %H:%M"),
        "provider": settings.provider,
        "model": settings.model,
        "wall_s": (dt.datetime.now() - started).total_seconds(),
        "passed": sum(1 for r in rows_out if r["passed"]),
        "total": len(rows_out),
        "cases": rows_out,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nSonuç: {payload['passed']}/{payload['total']} netleştirme akışı geçti → {out}")
    return 0 if payload["passed"] == payload["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
