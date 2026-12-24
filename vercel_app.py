"""Entry point of the public demo's API (see vercel.json). `src` goes first, so the taxonomy next to it is found."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from radar.online import create_online_app  # noqa: E402

app = create_online_app()
