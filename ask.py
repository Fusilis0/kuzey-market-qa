#!/usr/bin/env python3
"""KuzeyMarketQA - entry point.

python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"
python ask.py --db ecommerce_dev.db --batch questions.json --out results.json
python ask.py --db ecommerce_dev.db --chat
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kuzeyqa.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
