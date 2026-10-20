"""The job project's Vercel function: the evening job's endpoint, `scripts/evening_job.py`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

from evening_job import app  # noqa: E402

__all__ = ["app"]
