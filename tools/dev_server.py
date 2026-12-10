"""Runs the server without the window (for tests in a browser). Data in ./devdata unless HOTEL_DESK_HOME is set."""
import os
import sys

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("HOTEL_DESK_HOME", os.path.join(here, "devdata"))
sys.path.insert(0, here)
import core  # noqa: E402
import hotel  # noqa: E402

core.ensure_dirs()
core.init_db()
hotel.app.secret_key = core.secret_key()
print("http://127.0.0.1:8750")
hotel.serve("0.0.0.0", int(os.environ.get("HOTEL_DESK_PORT") or 8750))
