"""The production API the browser suite's production build asks: `create_production_app` over the
reference tests' fake Supabase, in this process, holding the four synthetic evening sets
`make_evening_test_sets.py` writes, on loopback.

The account, its password and `closed@example.invalid`, whose sign-up Auth refuses as
`signup_disabled`, are fakes; any other address signs up.

Usage: .venv/bin/python scripts/serve_production_test_api.py <port>
"""

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Final

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "reference"))

from test_evening_store import _FakeStorage  # noqa: E402
from test_evenings_api import SET_NAMES, _load_script  # noqa: E402
from test_production_api import ENVIRON, USER_TOKEN, _Accounts, _store, _Supabase  # noqa: E402

from swing.api.production import create_production_app  # noqa: E402

CLOSED: Final = "closed@example.invalid"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("port", type=int)
    port = parser.parse_args(argv).port
    storage = _FakeStorage(USER_TOKEN)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "owner-evening"
        _load_script().write_sets(root)
        for name in SET_NAMES:
            members = {path.name: path.read_bytes() for path in (root / name).iterdir()}
            _store(storage, name, members)
    accounts = _Accounts(refused={CLOSED: (422, "signup_disabled")})
    app = create_production_app(ENVIRON, transport=_Supabase(accounts, storage))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
