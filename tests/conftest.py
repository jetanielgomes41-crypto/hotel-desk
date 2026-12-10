import os
import shutil
import sys
import tempfile

HOME = tempfile.mkdtemp(prefix="hoteldesk_test_")
os.environ["HOTEL_DESK_HOME"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(HOME, ignore_errors=True)
