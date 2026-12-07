"""Smoke test: runs the whole app on saved sample data, no internet needed.
Run from the app folder:  python -m pytest tests  (or python tests/test_app.py)"""
import os, subprocess, sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
FIX = APP / "tests" / "fixtures"


def run():
    if not FIX.exists():
        subprocess.run([sys.executable, str(APP / "tests" / "make_fixtures.py")], check=True)
    os.environ["ESDR_FIXTURES"] = str(FIX)
    os.chdir(APP)
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=60).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_app_renders():
    at = run()
    text = " ".join(m.value for m in at.markdown)
    assert "The English Soccer Daily Report" in text
    assert "Prepared expressly for Sir Thomas White" in text
    assert "Manchester United" in text


if __name__ == "__main__":
    at = run()
    print("OK, markdown blocks:", len(at.markdown), "tabs:", len(at.tabs))
