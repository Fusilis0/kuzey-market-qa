#!/usr/bin/env python3
"""KuzeyMarketQA web UI launcher (no install needed; same as ``python -m kuzeyqa.web``).

python web.py --db eval/data/ecommerce_dev.db        # http://127.0.0.1:8765
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kuzeyqa.web import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
