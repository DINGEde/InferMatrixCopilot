#!/usr/bin/env python3
"""Repository entrypoint for read-only vLLM-GR upstream discovery."""

from __future__ import annotations

import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from adapters.vllm_gr.upstream_discovery import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
